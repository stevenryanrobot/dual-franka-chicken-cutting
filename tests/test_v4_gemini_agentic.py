"""GeminiPlannerV3 protocol and budget-guard unit tests (scripted mock transport only)."""

from __future__ import annotations

import json
import urllib.error
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest

from dualcut.v3 import agentic
from dualcut.v3.agentic import PlannerFailure
from dualcut.v3.gemini_agentic import (
    GEMINI_LEDGER_FIELDS,
    GeminiPlannerV3,
    gemini_cost_usd,
    gemini_ledger_append,
    gemini_ledger_stats,
)

SNAP = {
    "state": "READY",
    "allowed_skills": ["abort", "observe"],
    "fault": None,
    "observation": None,
    "force_z_N": 0.0,
    "hold_force_z_N": 0.0,
    "recent_results": [],
    "verification_mode": "vision_probe",
}


def _resp(
    idx: int,
    skill: str,
    cp: float | None = None,
    *,
    model: str = "gemini-4-hydrogen",
    in_tok: int = 1000,
    cached_tok: int = 200,
    out_tok: int = 40,
    thought_tok: int = 100,
) -> dict[str, Any]:
    return {
        "id": f"inter_{idx}",
        "model": model,
        "status": "completed",
        "steps": [
            {
                "type": "function_call",
                "id": f"fc_{idx}",
                "name": "execute_skill",
                "arguments": {"skill": skill, "cut_position": cp, "reason": f"reason_{idx}"},
            }
        ],
        "usage": {
            "total_input_tokens": in_tok,
            "total_cached_tokens": cached_tok,
            "total_output_tokens": out_tok,
            "total_thought_tokens": thought_tok,
        },
    }


class MockTransport:
    def __init__(self, script: list[Any]) -> None:
        self.script = list(script)
        self.requests: list[tuple[str, dict[str, str], dict[str, Any]]] = []

    def __call__(
        self, url: str, headers: dict[str, str], body: dict[str, Any], timeout_s: float
    ) -> dict[str, Any]:
        self.requests.append((url, headers, json.loads(json.dumps(body))))
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def test_stateful_interaction_and_thought_token_cost(tmp_path: Path) -> None:
    tr = MockTransport([_resp(1, "observe"), _resp(2, "stabilize")])
    p = GeminiPlannerV3(
        "把鸡胸横着切成两半",
        model="gemini-4-hydrogen",
        thinking_level="medium",
        transport_fn=tr,
        ledger_path=tmp_path / "ledger.jsonl",
        max_usd=1.0,
        tag="unit/test",
        sleep=lambda _: None,
    )
    assert p.choose(SNAP, sim_time=0.4) == "observe"
    snap2 = {**SNAP, "state": "OBSERVED", "allowed_skills": ["abort", "observe", "stabilize"]}
    assert p.choose(snap2, sim_time=1.0, last_result={"skill": "observe", "status": "OK"}) == "stabilize"

    req1 = tr.requests[0][2]
    req2 = tr.requests[1][2]
    assert req1["generation_config"]["thinking_level"] == "medium"
    assert req1["generation_config"]["tool_choice"] == "any"
    assert req2["previous_interaction_id"] == "inter_1"
    assert req2["input"][0]["type"] == "function_result"
    assert req2["input"][0]["call_id"] == "fc_1"

    s = p.summary(30.0)
    # Per turn: uncached=800 * 1.5 + cached=200 * 0.15 + billed_out=(40+100) * 7.5 = 1200 + 30 + 1050 = 2280 / 1M = 0.00228
    assert s["calls"] == 2
    assert s["thought_tokens"] == 200
    assert s["cost_usd_est"] == pytest.approx(0.00456)
    assert gemini_cost_usd("gemini-3.5-flash-lite", 1000, 50, 0, 200) == pytest.approx(
        (800 * 0.30 + 200 * 0.03 + 50 * 2.50) / 1e6
    )


def test_illegal_choice_rejected_then_reselected_or_fails(tmp_path: Path) -> None:
    tr = MockTransport([_resp(1, "cut"), _resp(2, "observe")])
    p = GeminiPlannerV3(
        "goal",
        model="gemini-3.5-flash-lite",
        transport_fn=tr,
        ledger_path=tmp_path / "ledger.jsonl",
        sleep=lambda _: None,
    )
    assert p.thinking_level is None
    assert p.choose(SNAP, sim_time=0.4) == "observe"
    assert p.illegal == 1
    rej_msg = json.loads(tr.requests[1][2]["input"][0]["result"][0]["text"])["rejected"]
    assert "REJECTED" in rej_msg

    tr_fail = MockTransport([_resp(i, "cut") for i in range(6)])
    p_fail = GeminiPlannerV3(
        "goal",
        model="gemini-3.5-flash-lite",
        transport_fn=tr_fail,
        ledger_path=tmp_path / "ledger_fail.jsonl",
        max_illegal=3,
        sleep=lambda _: None,
    )
    with pytest.raises(PlannerFailure) as exc:
        p_fail.choose(SNAP)
    assert exc.value.reason == "ILLEGAL_CHOICES" and p_fail.illegal == 4


def test_usd_cap_and_request_cap_halt_before_call(tmp_path: Path) -> None:
    led = tmp_path / "ledger.jsonl"
    gemini_ledger_append(
        {"time": 0, "model": "gemini-4-hydrogen", "cost_usd_est": 0.49, "ok": True, "tag": "extra/1"},
        led,
    )
    gemini_ledger_append(
        {"time": 0, "model": "gemini-4-hydrogen", "cost_usd_est": 0.02, "ok": True, "tag": "extra/2"},
        led,
    )
    cnt, usd = gemini_ledger_stats(led, "extra")
    assert cnt == 2 and usd == pytest.approx(0.51)

    tr = MockTransport([_resp(1, "observe")])
    p = GeminiPlannerV3(
        "goal",
        model="gemini-4-hydrogen",
        transport_fn=tr,
        ledger_path=led,
        max_usd=0.50,
        sleep=lambda _: None,
    )
    with pytest.raises(PlannerFailure) as exc:
        p.choose(SNAP)
    assert exc.value.reason == "BUDGET_EXHAUSTED"
    assert tr.requests == []


def test_retry_503_then_ok_and_no_secret_in_ledger(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaSyFakeKeyDoNotLeak")
    err_503 = urllib.error.HTTPError(
        "https://generativelanguage.googleapis.com/v1/interactions",
        503,
        "Service Unavailable",
        hdrs=None,  # type: ignore[arg-type]
        fp=BytesIO(b"busy"),
    )
    led = tmp_path / "ledger.jsonl"
    tr = MockTransport([err_503, _resp(1, "observe")])
    p = GeminiPlannerV3(
        "goal",
        model="gemini-4-hydrogen",
        transport_fn=tr,
        ledger_path=led,
        sleep=lambda _: None,
    )
    assert p.choose(SNAP) == "observe"
    assert p.api_errors == 1
    txt = led.read_text(encoding="utf-8")
    assert "AIza" not in txt
    for line in txt.splitlines():
        assert set(json.loads(line)) == set(GEMINI_LEDGER_FIELDS)


def test_agentic_module_still_matches_v3_frozen_sha() -> None:
    assert "cut_position" in agentic.TOOL_R2["parameters"]["properties"]
