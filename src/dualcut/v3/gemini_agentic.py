"""Budget-guarded Gemini Interactions API (/v1/interactions) planner for dualcut v3/v4.

Mirrors dualcut.v3.agentic.GPTPlannerV3 exactly at skill boundaries:
- Reuses agentic.INSTRUCTIONS (+ R2_ADDENDUM), agentic.TOOL / TOOL_R2,
  agentic.r2_perception, and validate_choice without modifying frozen OpenAI files.
- Uses stateful `/v1/interactions` (`previous_interaction_id`, `function_call`,
  `function_result`, `store=True`) over Python stdlib urllib.request.
- Tracks input, cached, output, and thinking tokens separately (`billed_output =
  output_tokens + thought_tokens`) under a lock-protected multi-process USD ledger.
"""

from __future__ import annotations

import copy
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

from ..agent import validate_choice
from . import agentic
from .agentic import (
    API_ATTEMPTS,
    BACKOFF_S,
    GOAL_HALVES,
    INSTRUCTIONS,
    MAX_ILLEGAL,
    PROMPT_VARIANTS,
    R2_ADDENDUM,
    TOOL,
    TOOL_R2,
    PlannerFailure,
    _locked,
    r2_perception,
)

DEFAULT_GEMINI_MODEL = "gemini-4-hydrogen"
DEFAULT_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1"
DEFAULT_LEDGER_PATH = Path(
    os.environ.get(
        "DUALCUT_GEMINI_LEDGER",
        Path.home() / "Documents/chicken_cutting/data_v4/gemini_ledger.jsonl",
    )
)
GEMINI_BUDGET_LIMIT = 4000
GEMINI_LEDGER_FIELDS = (
    "time",
    "model",
    "response_id",
    "input_tokens",
    "output_tokens",
    "thought_tokens",
    "cached_tokens",
    "cost_usd_est",
    "latency_s",
    "ok",
    "error_type",
    "tag",
)

# Official rates from https://aistudio.google.com/docs/latest-model.md & caching.md
# (cached input tokens: 95% discount on Gemini 4, 90% discount on Gemini 3.5).
GEMINI_PRICES: dict[str, dict[str, Any]] = {
    "gemini-3.5-flash-lite": {
        "input": 0.30,
        "cached_input": 0.03,
        "output": 2.50,
        "source": "aistudio.google.com/docs/latest-model.md + caching.md",
        "verified": True,
    },
    "gemini-4-hydrogen": {
        "input": 1.50,
        "cached_input": 0.15,
        "output": 7.50,
        "source": "aistudio.google.com/docs/latest-model.md + caching.md",
        "verified": True,
    },
}

TransportFn = Callable[[str, dict[str, str], dict[str, Any], float], dict[str, Any]]


def _gemini_tool_def(openai_tool: dict[str, Any]) -> dict[str, Any]:
    """Convert OpenAI function tool schema into Gemini Interactions function declaration."""
    t = copy.deepcopy(openai_tool)
    params = t.get("parameters", {})
    params.pop("additionalProperties", None)
    props = params.get("properties", {})
    if "cut_position" in props:
        props["cut_position"] = {
            "type": ["number", "null"],
            "description": props["cut_position"]["description"],
        }
    return {
        "type": "function",
        "name": t["name"],
        "description": t["description"],
        "parameters": params,
    }


def _read_key_from_dotenv(path: Path, key_names: tuple[str, ...]) -> str:
    if not path.is_file():
        return ""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return ""
    found: dict[str, str] = {}
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        name, val = line.split("=", 1)
        name = name.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        if name in key_names and val:
            found[name] = val
    return next((found[k] for k in key_names if k in found), "")


def resolve_gemini_api_key(
    api_key_envs: tuple[str, ...] = ("GEMINI_API_KEY", "GOOGLE_API_KEY")
) -> str:
    """Resolve Gemini API key from env or ~/.env without logging or mutating it."""
    env_val = next(
        (os.environ[k].strip() for k in api_key_envs if os.environ.get(k, "").strip()),
        "",
    )
    if env_val:
        return env_val
    for cand in (Path.cwd() / ".env", Path.home() / ".env"):
        val = _read_key_from_dotenv(cand, api_key_envs)
        if val:
            return val
    return ""


def gemini_cost_usd(
    model: str,
    input_tokens: int,
    output_tokens: int,
    thought_tokens: int = 0,
    cached_tokens: int = 0,
) -> float | None:
    """Compute estimated USD cost including thinking tokens at output rate."""
    p = GEMINI_PRICES.get(model)
    if p is None:
        return None
    uncached = max(0, input_tokens - cached_tokens)
    billed_output = output_tokens + thought_tokens
    return (
        uncached * p["input"]
        + cached_tokens * p["cached_input"]
        + billed_output * p["output"]
    ) / 1e6


def gemini_ledger_stats(
    path: Path | None = None,
    tag_prefix: str | None = None,
) -> tuple[int, float]:
    """Return (request_count, total_cost_usd) atomically from JSONL ledger."""
    def _scan(f: Any) -> tuple[int, float]:
        f.seek(0)
        count = 0
        total_usd = 0.0
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            if tag_prefix and not (rec.get("tag") or "").startswith(tag_prefix):
                continue
            count += 1
            c = rec.get("cost_usd_est")
            if isinstance(c, (int, float)):
                total_usd += float(c)
        return count, total_usd

    return _locked(path or DEFAULT_LEDGER_PATH, _scan)


def gemini_ledger_append(record: dict[str, Any], path: Path | None = None) -> None:
    """Append whitelisted ledger fields atomically under an fcntl lock."""
    rec = {k: record.get(k) for k in GEMINI_LEDGER_FIELDS}
    line = json.dumps(rec, ensure_ascii=False) + "\n"

    def _write(f: Any) -> None:
        f.seek(0, 2)
        f.write(line)
        f.flush()
        os.fsync(f.fileno())

    _locked(path or DEFAULT_LEDGER_PATH, _write)


def _default_transport(
    url: str, headers: dict[str, str], body: dict[str, Any], timeout_s: float
) -> dict[str, Any]:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _extract_usage(resp: dict[str, Any]) -> tuple[int, int, int, int]:
    u = resp.get("usage")
    if not isinstance(u, dict):
        return 0, 0, 0, 0
    in_tok = int(u.get("total_input_tokens") or 0)
    out_tok = int(u.get("total_output_tokens") or 0)
    thought_tok = int(u.get("total_thought_tokens") or 0)
    cached_tok = int(u.get("total_cached_tokens") or 0)
    return in_tok, out_tok, thought_tok, cached_tok


def _is_retryable_exc(exc: Exception) -> bool:
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code in (429, 500, 502, 503, 504)
    return isinstance(exc, (urllib.error.URLError, TimeoutError, OSError))


class GeminiPlannerV3:
    """Drop-in Gemini Interactions API equivalent of GPTPlannerV3."""

    provider = "gemini"

    def __init__(
        self,
        goal: str = GOAL_HALVES,
        model: str | None = None,
        client: Any = None,
        transport_fn: TransportFn | None = None,
        ledger_path: Path | None = None,
        budget_limit: int = GEMINI_BUDGET_LIMIT,
        max_usd: float | None = None,
        thinking_level: str | None = None,
        seed: int = 0,
        max_illegal: int = MAX_ILLEGAL,
        attempts: int = API_ATTEMPTS,
        backoff: tuple[float, ...] = BACKOFF_S,
        tag: str = "",
        sleep: Callable[[float], Any] = time.sleep,
        variant: str | None = None,
        base_url: str = DEFAULT_GEMINI_BASE_URL,
    ) -> None:
        self.model = model or os.environ.get("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL
        self.variant = variant or os.environ.get("AG_PROMPT_VARIANT") or "r2"
        if self.variant not in PROMPT_VARIANTS:
            raise PlannerFailure(
                "CONFIG_ERROR", f"AG_PROMPT_VARIANT={self.variant!r} not in {PROMPT_VARIANTS}"
            )

        if thinking_level is not None:
            self.thinking_level: str | None = thinking_level
        elif os.environ.get("GEMINI_THINKING_LEVEL"):
            lvl = os.environ["GEMINI_THINKING_LEVEL"].strip()
            self.thinking_level = None if lvl.lower() in ("none", "off", "") else lvl
        elif self.model.startswith("gemini-4-"):
            self.thinking_level = "medium"
        else:
            self.thinking_level = None

        self.seed = seed
        self.base_url = base_url
        self.instructions = (
            INSTRUCTIONS if self.variant == "v3" else INSTRUCTIONS + R2_ADDENDUM
        )
        base_tool = TOOL if self.variant == "v3" else TOOL_R2
        self.tool = _gemini_tool_def(base_tool)
        self.executor: Any = None
        self.r2_memory: dict[int, float | None] = {}

        self.budget_prefix = os.environ.get("AG_BUDGET_TAG_PREFIX") or None
        if self.budget_prefix and os.environ.get("AG_BUDGET_LIMIT"):
            budget_limit = int(os.environ["AG_BUDGET_LIMIT"])
        if max_usd is None and os.environ.get("GEMINI_BUDGET_MAX_USD"):
            max_usd = float(os.environ["GEMINI_BUDGET_MAX_USD"])

        self.transport_fn: TransportFn | None = transport_fn
        if self.transport_fn is None and client is not None:
            self.transport_fn = client
        if self.transport_fn is None:
            self.api_key = resolve_gemini_api_key()
            if not self.api_key:
                raise PlannerFailure(
                    "API_ERROR",
                    "GEMINI_API_KEY / GOOGLE_API_KEY is not set (checked env and ~/.env)",
                )
        else:
            self.api_key = "test-transport"

        self.goal = goal
        self.ledger_path = ledger_path or DEFAULT_LEDGER_PATH
        self.budget_limit = budget_limit
        self.max_usd = max_usd
        self.max_illegal = max_illegal
        self.attempts = attempts
        self.backoff = backoff
        self.tag = tag
        self.sleep = sleep
        self.timeout_s = (
            180.0
            if (self.thinking_level in ("low", "medium", "high", "xhigh") or self.model.startswith("gemini-4-"))
            else 60.0
        )
        self.max_output_tokens = (
            32768
            if (self.thinking_level in ("low", "medium", "high", "xhigh") or self.model.startswith("gemini-4-"))
            else 1024
        )

        self.trace: list[dict[str, Any]] = []
        self.illegal = 0
        self.api_errors = 0
        self.requests = 0
        self.prev_id: str | None = None
        self.pending_call: str | None = None
        self.budget_warning = False
        self.last_choice: dict[str, Any] | None = None

    def attach(self, executor: Any) -> None:
        """Give the planner read access to executor for r2_perception."""
        self.executor = executor

    def _request(self, input_payload: Any, sim_time: float | None) -> tuple[dict[str, Any], float, int]:
        last_exc: Exception | None = None
        tried = 0
        url = self.base_url.rstrip("/") + "/interactions"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
        }
        gen_cfg: dict[str, Any] = {
            "tool_choice": "any",
            "max_output_tokens": self.max_output_tokens,
            "seed": self.seed,
        }
        if self.thinking_level is not None:
            gen_cfg["thinking_level"] = self.thinking_level

        body: dict[str, Any] = {
            "model": self.model,
            "system_instruction": self.instructions,
            "input": input_payload,
            "tools": [self.tool],
            "generation_config": gen_cfg,
            "store": True,
        }
        if self.prev_id:
            body["previous_interaction_id"] = self.prev_id

        transport = self.transport_fn or _default_transport
        for k in range(self.attempts):
            tried = k + 1
            n_req, spent_usd = gemini_ledger_stats(self.ledger_path, self.budget_prefix)
            if n_req >= self.budget_limit:
                raise PlannerFailure(
                    "BUDGET_EXHAUSTED",
                    f"ledger has {n_req} requests >= limit {self.budget_limit}",
                )
            if self.max_usd is not None and spent_usd >= self.max_usd:
                raise PlannerFailure(
                    "BUDGET_EXHAUSTED",
                    f"ledger spend ${spent_usd:.4f} >= cap ${self.max_usd:.4f}",
                )

            t0 = time.perf_counter()
            self.requests += 1
            try:
                resp = transport(url, headers, body, self.timeout_s)
            except Exception as exc:
                dt = time.perf_counter() - t0
                self.api_errors += 1
                last_exc = exc
                err_detail = ""
                if isinstance(exc, urllib.error.HTTPError):
                    try:
                        err_detail = exc.read().decode("utf-8", errors="replace")[:240]
                    except Exception:
                        pass
                gemini_ledger_append(
                    {
                        "time": time.time(),
                        "model": self.model,
                        "latency_s": dt,
                        "ok": False,
                        "error_type": f"{type(exc).__name__}:{err_detail}"[:120],
                        "tag": self.tag,
                    },
                    self.ledger_path,
                )
                self.trace.append(
                    {
                        "kind": "api_error",
                        "sim_time": sim_time,
                        "attempt": k + 1,
                        "error_type": type(exc).__name__,
                        "status_code": getattr(exc, "code", None),
                        "detail": err_detail or str(exc)[:200],
                        "latency_s": dt,
                    }
                )
                if not _is_retryable_exc(exc) or k == self.attempts - 1:
                    break
                self.sleep(self.backoff[min(k, len(self.backoff) - 1)])
                continue

            dt = time.perf_counter() - t0
            in_tok, out_tok, thought_tok, cached_tok = _extract_usage(resp)
            usd = gemini_cost_usd(
                self.model, in_tok, out_tok, thought_tok, cached_tok
            )
            gemini_ledger_append(
                {
                    "time": time.time(),
                    "model": resp.get("model", self.model),
                    "response_id": resp.get("id"),
                    "input_tokens": in_tok,
                    "output_tokens": out_tok,
                    "thought_tokens": thought_tok,
                    "cached_tokens": cached_tok,
                    "cost_usd_est": usd,
                    "latency_s": dt,
                    "ok": True,
                    "tag": self.tag,
                },
                self.ledger_path,
            )
            return resp, dt, k + 1

        raise PlannerFailure(
            "API_ERROR", f"{type(last_exc).__name__} after {tried} attempt(s)"
        )

    def choose(
        self,
        snapshot: dict[str, Any],
        sim_time: float | None = None,
        last_result: dict[str, Any] | None = None,
    ) -> str:
        """Select one legal skill at a decision boundary via Gemini Interactions."""
        if self.variant == "r2" and self.executor is not None:
            snapshot = {
                **snapshot,
                "perception_r2": r2_perception(self.executor, self.r2_memory),
            }
        state = snapshot["state"]
        allowed = list(snapshot["allowed_skills"])

        if self.pending_call is None:
            input_payload: Any = (
                "Goal: "
                + self.goal
                + "\nCurrent snapshot (JSON):\n"
                + json.dumps(snapshot, ensure_ascii=False)
            )
        else:
            out = {"executed": last_result, "snapshot": snapshot}
            input_payload = [
                {
                    "type": "function_result",
                    "name": "execute_skill",
                    "call_id": self.pending_call,
                    "result": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}],
                }
            ]

        while True:
            resp, lat, att = self._request(input_payload, sim_time)
            self.prev_id = resp.get("id")
            in_tok, out_tok, thought_tok, cached_tok = _extract_usage(resp)
            steps = resp.get("steps") or []
            calls = [
                s
                for s in steps
                if isinstance(s, dict) and s.get("type") == "function_call"
            ]
            rec: dict[str, Any] = {
                "kind": "decision",
                "sim_time": sim_time,
                "state": state,
                "allowed_skills": allowed,
                "model": resp.get("model", self.model),
                "thinking_level": self.thinking_level,
                "response_id": resp.get("id"),
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "thought_tokens": thought_tok,
                "cached_tokens": cached_tok,
                "latency_s": lat,
                "attempts": att,
                "skill": None,
                "reason": None,
                "illegal": False,
                "rejection": None,
            }
            if "perception_r2" in snapshot:
                rec["perception_r2"] = snapshot["perception_r2"]

            if len(calls) != 1 or calls[0].get("name") != "execute_skill":
                rec.update(
                    illegal=True, rejection="expected exactly one execute_skill call"
                )
                self.trace.append(rec)
                self.illegal += 1
                self.pending_call = None
                if self.illegal > self.max_illegal:
                    raise PlannerFailure(
                        "ILLEGAL_CHOICES", f"{self.illegal} illegal/invalid choices"
                    )
                input_payload = (
                    "You must call execute_skill exactly once. Current snapshot (JSON):\n"
                    + json.dumps(snapshot, ensure_ascii=False)
                )
                continue

            call = calls[0]
            call_id = str(call.get("id") or "")
            self.pending_call = call_id
            args = call.get("arguments")
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except Exception:
                    args = None
            skill = args.get("skill") if isinstance(args, dict) else None
            reason = args.get("reason") if isinstance(args, dict) else None
            cp = args.get("cut_position") if isinstance(args, dict) else None
            rec.update(skill=skill, cut_position=cp, reason=reason)

            try:
                if not isinstance(args, dict):
                    raise ValueError("arguments are not a JSON object")
                validate_choice({"skill": skill, "cut_position": cp}, allowed)
                problem = None
            except ValueError as exc:
                problem = str(exc)

            if problem is None:
                self.trace.append(rec)
                self.last_choice = {"skill": skill, "cut_position": cp}
                return str(skill)

            if skill in allowed:
                why = f"REJECTED: invalid parameter for '{skill}' ({problem}); nothing was executed. Choose again."
            else:
                why = f"REJECTED: '{skill}' is not in allowed_skills {allowed} for state {state}; nothing was executed. Choose again."
            rec.update(illegal=True, rejection=why)
            self.trace.append(rec)
            self.illegal += 1
            if self.illegal > self.max_illegal:
                raise PlannerFailure(
                    "ILLEGAL_CHOICES",
                    f"{self.illegal} illegal choices (limit {self.max_illegal})",
                )
            input_payload = [
                {
                    "type": "function_result",
                    "name": "execute_skill",
                    "call_id": call_id,
                    "result": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {"rejected": why, "snapshot": snapshot},
                                ensure_ascii=False,
                            ),
                        }
                    ],
                }
            ]

    def summary(self, task_seconds_sim: float | None = None) -> dict[str, Any]:
        """Summarize calls, token usage (incl. thought tokens), cost, and wait fraction."""
        d = [r for r in self.trace if r["kind"] == "decision"]
        in_tok = sum(r["input_tokens"] for r in d)
        out_tok = sum(r["output_tokens"] for r in d)
        thought_tok = sum(r.get("thought_tokens", 0) for r in d)
        cac_tok = sum(r["cached_tokens"] for r in d)
        lat = sum(r["latency_s"] for r in self.trace if "latency_s" in r)
        out = {
            "calls": self.requests,
            "decisions_with_response": len(d),
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "thought_tokens": thought_tok,
            "cached_tokens": cac_tok,
            "latency_s_total": lat,
            "illegal_choices": self.illegal,
            "api_errors": self.api_errors,
            "model": self.model,
            "thinking_level": self.thinking_level,
            "cost_usd_est": gemini_cost_usd(
                self.model, in_tok, out_tok, thought_tok, cac_tok
            ),
            "price_source": GEMINI_PRICES.get(self.model, {}).get(
                "source", "UNVERIFIED: no price configured"
            ),
            "price_verified": bool(GEMINI_PRICES.get(self.model, {}).get("verified", False)),
            "budget_warning_ge_3000": self.budget_warning,
            "prompt_variant": self.variant,
        }
        if task_seconds_sim is not None:
            denom = task_seconds_sim + lat
            out["latency_frac_of_task"] = lat / denom if denom > 0 else None
        return out
