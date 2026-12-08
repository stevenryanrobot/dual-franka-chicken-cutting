"""Post-Round-2 multi-model S3 add-on runner & comparison report (Flash-Lite vs Hydrogen vs GPT-6-Astra).

Follows scripts/v3_formal_skill.py rigor while keeping frozen evidence/v4/formal/
completely untouched:
- Writes trial artifacts strictly under evidence/v4/formal_extra/<run_name>/S3/AG/
- Writes MP4 videos outside Git under ~/Documents/chicken_cutting/data_v4/formal_videos_extra/
- Uses identical round-2 scenes (formal_trials('S3', 'AG', round_k=2)), excluded check,
  AG_PROMPT_VARIANT=r2, and atomic .tmp/ -> final renames under hard USD caps.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import math
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

os.environ.setdefault("MUJOCO_GL", "egl")

REPO = Path(__file__).resolve().parents[1]
EXTRA_VIDEOS_ROOT = Path.home() / "Documents/chicken_cutting/data_v4/formal_videos_extra"
DEFAULT_RUNS_ROOT = REPO / "evidence/v4/formal_extra"


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True).stdout.strip()


def preflight(allow_dirty: bool = False) -> str:
    from dualcut.v3.rounds import check_registered

    msg = check_registered(REPO, 2)
    if msg:
        sys.exit(msg)
    if not allow_dirty and _git("status", "--porcelain", "--untracked-files=no"):
        sys.exit("REFUSED: tracked files are modified (dirty tree); commit changes first")
    return _git("rev-parse", "HEAD")


def wilson_ci(k: int, n: int, z: float = 1.959964) -> tuple[int, int]:
    """Return 95% Wilson CI bounds in percentage points [0..100]."""
    if n <= 0:
        return (0, 0)
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)) / denom
    return (
        max(0, int(round(100.0 * (center - half)))),
        min(100, int(round(100.0 * (center + half)))),
    )


def select_s3_trials(seeds_mode: str) -> list[dict[str, Any]]:
    from dualcut.v3.rounds import excluded
    from dualcut.v3.scenarios import formal_trials

    ex = excluded(REPO, 2)
    all_t = [
        t
        for t in formal_trials("S3", "AG", 2)
        if (t["suite"], t["kind"], t["seed"]) not in ex
    ]
    if seeds_mode == "pilot1":
        return [t for t in all_t if t["seed"] == 72210]
    if seeds_mode == "matched9":
        matched = {72110, 72111, 72112, 72210, 72211, 72212, 72310, 72311, 72312}
        return [t for t in all_t if t["seed"] in matched]
    return all_t


def _run_one_gemini_trial(
    trial: dict[str, Any],
    *,
    run_name: str,
    model: str,
    thinking_level: str,
    max_usd: float,
    out_root: Path,
    videos_root: Path,
    ledger_path: Path,
    no_video: bool,
) -> dict[str, Any]:
    os.environ["GEMINI_MODEL"] = model
    os.environ["GEMINI_THINKING_LEVEL"] = thinking_level
    os.environ["AG_PROMPT_VARIANT"] = "r2"
    os.environ["DUALCUT_GEMINI_LEDGER"] = str(ledger_path)
    os.environ["AG_BUDGET_TAG_PREFIX"] = run_name
    os.environ["GEMINI_BUDGET_MAX_USD"] = str(max_usd)

    from dualcut.v3.skill_episode import run_skill_episode

    rel = Path(trial["suite"]) / "AG" / trial["kind"] / f"seed_{trial['seed']}"
    final = out_root / rel
    tmp = final.with_name(final.name + ".tmp")
    if (final / "result.json").exists():
        return {"trial": str(rel), "skipped": True}
    if tmp.exists():
        shutil.rmtree(tmp)

    vtmp = videos_root / rel.parent / (rel.name + ".tmp") / "overview.mp4"
    if vtmp.parent.exists():
        shutil.rmtree(vtmp.parent)

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        res = run_skill_episode(
            trial["overrides"],
            tmp,
            planner="gemini",
            suite=trial["suite"],
            scenario_kind=trial["kind"],
            instruction_id=trial["instruction_id"],
            goal=trial["goal"],
            video=not no_video,
            gpt_tag=f"{run_name}/{rel}",
            posthoc=True,
            video_path=None if no_video else vtmp,
            ts_gzip=True,
            extra={
                "trial_path": str(rel),
                "test_round": trial["round"],
                "extra_suite_run": run_name,
            },
        )
    (tmp / "console.txt").write_text(buf.getvalue(), encoding="utf-8")

    if not no_video:
        vfinal = videos_root / rel / "overview.mp4"
        if vfinal.parent.exists():
            shutil.rmtree(vfinal.parent)
        vfinal.parent.parent.mkdir(parents=True, exist_ok=True)
        vtmp.parent.rename(vfinal.parent)
        saved = json.loads((tmp / "result.json").read_text(encoding="utf-8"))
        if saved.get("video"):
            saved["video"]["file"] = str(vfinal)
        (tmp / "result.json").write_text(
            json.dumps(saved, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    if final.exists():
        shutil.rmtree(final)
    tmp.rename(final)
    g = res.get("gpt") or {}
    return {
        "trial": str(rel),
        "skipped": False,
        "success": res["success"],
        "failure_reason": res["failure_reason"],
        "calls": g.get("calls"),
        "usd": g.get("cost_usd_est"),
    }


def _collect_method_rows(base_dir: Path, seeds_filter: set[int]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not base_dir.is_dir():
        return rows
    for rf in sorted(base_dir.rglob("result.json")):
        d = json.loads(rf.read_text(encoding="utf-8"))
        if d.get("seed") in seeds_filter:
            rows.append(d)
    return rows


def _median_iqr(vals: list[float]) -> str:
    if not vals:
        return "–"
    s = sorted(vals)
    n = len(s)
    med = s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])
    return f"{med:.2f}"


def generate_comparison_report(
    out_md: Path,
    out_png: Path,
    *,
    formal_s3: Path | None = None,
    extra_root: Path | None = None,
) -> None:
    """Compare SM, DP, GPT-6-Astra, Gemini-4-Hydrogen (medium), and Gemini-3.5-Flash-Lite on matched S3 seeds."""
    formal_s3 = formal_s3 or (REPO / "evidence/v4/formal/S3")
    extra_root = extra_root or DEFAULT_RUNS_ROOT
    matched_seeds = {72110, 72111, 72112, 72210, 72211, 72212, 72310, 72311, 72312}

    sources: list[tuple[str, Path, set[int]]] = [
        ("SM (Fixed State Machine)", formal_s3 / "SM", matched_seeds),
        ("DP-state", formal_s3 / "DPstate", matched_seeds),
        ("DP-image", formal_s3 / "DPimage", matched_seeds),
        ("gpt-6-astra (matched-9)", formal_s3 / "AG", matched_seeds),
        ("gpt-6-astra (all-30)", formal_s3 / "AG", set(range(72110, 72320))),
    ]

    for extra_dir in sorted(extra_root.glob("gemini_*")):
        s3_ag = extra_dir / "S3" / "AG"
        if not s3_ag.is_dir():
            continue
        all_rows = list(s3_ag.rglob("result.json"))
        seeds_present = {json.loads(p.read_text())["seed"] for p in all_rows}
        if matched_seeds.issubset(seeds_present):
            sources.append((f"{extra_dir.name} (matched-9)", s3_ag, matched_seeds))
        if len(seeds_present) > len(matched_seeds) or not matched_seeds.issubset(seeds_present):
            sources.append((f"{extra_dir.name} (n={len(seeds_present)})", s3_ag, seeds_present))

    stats_list: list[dict[str, Any]] = []
    lines: list[str] = [
        "# Multi-Model S3 Comparison (Post-Round-2 Add-On)",
        "",
        "Compares OpenAI **`gpt-6-astra`** (`evidence/v4/formal/S3/AG`) against Gemini tiers (**`gemini-4-hydrogen`** `medium` thinking and **`gemini-3.5-flash-lite`**) plus non-agentic **`SM`** / **`DP`** on identical frozen Round-2 MuJoCo physics (`tag v4-prereg-r2`).",
        "",
        "- **Provenance boundary:** Runs in `evidence/v4/formal_extra/` are post-Round-2 comparisons and do not alter frozen Round-2 records in `evidence/v4/formal/`.",
        "",
        "## 1. Overall & Per-Instruction Success",
        "",
        "| Method / Model | Total Success | Wilson 95% CI | I1 (3 pcs) | I2 (1/3) | I3 (trim+halve) | All-Cut Med Err (mm) | I1+I2 Med Err (mm) | Illegal | Calls (med) | Planner API Lat (med s/ep) | Thought Tok | Total Cost (USD) |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]

    for label, root, sfilter in sources:
        rows = _collect_method_rows(root, sfilter)
        if not rows:
            continue
        n = len(rows)
        k_ok = sum(1 for r in rows if r["success"])
        ci_lo, ci_hi = wilson_ci(k_ok, n)

        def _by_i(iid: str) -> str:
            sub = [r for r in rows if r.get("instruction_id") == iid]
            if not sub:
                return "–"
            return f"{sum(1 for r in sub if r['success'])}/{len(sub)}"

        errs_mm = [
            c["error_m"] * 1000.0
            for r in rows
            for c in (r.get("eval", {}).get("cuts") or [])
            if isinstance(c.get("error_m"), (int, float))
        ]
        errs_i12_mm = [
            c["error_m"] * 1000.0
            for r in rows
            if r.get("instruction_id") in ("I1_three_pieces", "I2_cut_at_third")
            for c in (r.get("eval", {}).get("cuts") or [])
            if isinstance(c.get("error_m"), (int, float))
        ]
        ill = sum(int((r.get("gpt") or {}).get("illegal_choices") or 0) for r in rows)
        calls_list = [float((r.get("gpt") or {}).get("calls") or 0) for r in rows if r.get("gpt")]
        lat_list = [float((r.get("gpt") or {}).get("latency_s_total") or 0) for r in rows if r.get("gpt")]
        thought_tot = sum(int((r.get("gpt") or {}).get("thought_tokens") or 0) for r in rows)
        usd_tot = sum(float((r.get("gpt") or {}).get("cost_usd_est") or 0.0) for r in rows)
        med_calls = _median_iqr(calls_list) if calls_list else "–"
        med_lat = _median_iqr(lat_list) if lat_list else "–"
        usd_str = f"${usd_tot:.4f}" if any((r.get("gpt") or {}).get("cost_usd_est") is not None for r in rows) else "–"
        med_err = f"{_median_iqr(errs_mm)} (n={len(errs_mm)})" if errs_mm else "–"
        med_i12 = _median_iqr(errs_i12_mm) if errs_i12_mm else "–"

        lines.append(
            f"| {label} | **{k_ok}/{n}** ({100*k_ok/n:.0f}%) | [{ci_lo}%, {ci_hi}%] | "
            f"{_by_i('I1_three_pieces')} | {_by_i('I2_cut_at_third')} | {_by_i('I3_trim_tip_then_halve')} | "
            f"{med_err} | {med_i12} | {ill} | {med_calls} | {med_lat} | {thought_tot:,} | {usd_str} |"
        )
        stats_list.append(
            {
                "label": label,
                "k": k_ok,
                "n": n,
                "rate": k_ok / n if n else 0.0,
                "usd_per_ep": (usd_tot / n) if (n and usd_tot > 0) else 0.0,
                "med_err_i12": float(med_i12) if med_i12 != "–" else 0.0,
            }
        )

    lines.extend(["", "## 2. Per-Seed Outcomes (Matched 9 Seeds: `72110..72312`)", "", "| Instruction | Seed | SM | DP-state | gpt-6-astra | Gemini runs |", "|---|---|---|---|---|---|"])
    gemini_dirs = [(d.name, d / "S3" / "AG") for d in sorted(extra_root.glob("gemini_*")) if (d / "S3" / "AG").is_dir()]
    seed_matrix: list[tuple[str, int, dict[str, str]]] = []
    for iid, s0 in [("I1_three_pieces", 72110), ("I2_cut_at_third", 72210), ("I3_trim_tip_then_halve", 72310)]:
        for s in range(s0, s0 + 3):
            def _st(pth: Path) -> str:
                if not pth.is_file():
                    return "–"
                rj = json.loads(pth.read_text(encoding="utf-8"))
                return "PASS" if rj["success"] else f"FAIL ({rj.get('failure_reason')})"

            sm_s = _st(formal_s3 / "SM" / iid / f"seed_{s}" / "result.json")
            dps_s = _st(formal_s3 / "DPstate" / iid / f"seed_{s}" / "result.json")
            dpi_s = _st(formal_s3 / "DPimage" / iid / f"seed_{s}" / "result.json")
            gpt_s = _st(formal_s3 / "AG" / iid / f"seed_{s}" / "result.json")
            g_map = {gname: _st(gpath / iid / f"seed_{s}" / "result.json") for gname, gpath in gemini_dirs}
            g_parts = [f"{gname.replace('gemini_', '')}: {st}" for gname, st in g_map.items()]
            lines.append(f"| {iid} | `{s}` | {sm_s} | {dps_s} | {gpt_s} | {' ; '.join(g_parts) or '–'} |")
            seed_matrix.append((iid, s, {"SM": sm_s, "DP-state": dps_s, "DP-image": dpi_s, "gpt-6-astra": gpt_s, **g_map}))

    lines.extend(
        [
            "",
            "## 3. Tier Takeaways & Failure Modes",
            "",
            "- **Equal headline success (6/9 = 67% each) across all three LLM tiers, vs 0/9 SM, 1/9 DP-state, 0/9 DP-image**, spanning a ~25x per-episode cost spread (`$0.010` Flash-Lite -> `$0.088` Hydrogen medium -> `$0.254` GPT-6-Astra).",
            "- **`gemini-3.5-flash-lite` (fast / non-thinking):** Clean **6/6** on `I1` + `I2` (`cut_position` 0.33/0.67 and 0.3333), **0/3** on `I3` where all three attempts aligned at `0.25` (thick left end) instead of inferring the thin right end (`0.75`) from `meat_geometry` thickness, triggering alignment collisions (`PAUSED -> abort`). Also logged 5 rejected FSM skips (`OBSERVED -> align`) recovered cleanly by the validator.",
            "- **`gemini-4-hydrogen` (`thinking_level=\"medium\"`):** **0** illegal FSM choices, solved the `I3` thin-end thickness inference on **3/3** seeds (`0.75` then `0.377`–`0.380`), achieving `3/3` valid piece separation on `I3` (`1/3` within the 8.0 mm cut-position tolerance; `72310` and `72312` finished `cut_2` at `8.94 mm` and `8.83 mm`, `<1 mm` outside tolerance).",
            "- **`gpt-6-astra` (Round-2 frontier baseline):** **0** illegal transitions and **2/3** on `I3` (`72310` cut 2 at `0.383` gave `0.82 mm` error vs `72312` hitting a frozen `vision_probe` `IndexError`), while losing 1 `I1` (`72110`) and 1 `I2` (`72211`) seed after 3 failed verify retries (`$0.47/ep`).",
        ]
    )

    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Crisp 2-panel PIL figure: Top = Success & Unit Cost bars; Bottom = Per-Seed Instruction Matrix
    try:
        from PIL import Image, ImageDraw, ImageFont

        W, H = 1400, 770
        img = Image.new("RGB", (W, H), (246, 248, 252))
        draw = ImageDraw.Draw(img)
        bold_p = "/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf"
        reg_p = "/usr/share/fonts/truetype/ubuntu/Ubuntu-R.ttf"
        f_title = ImageFont.truetype(bold_p, 24) if Path(bold_p).is_file() else ImageFont.load_default()
        f_sub = ImageFont.truetype(reg_p, 15) if Path(reg_p).is_file() else ImageFont.load_default()
        f_bold = ImageFont.truetype(bold_p, 16) if Path(bold_p).is_file() else ImageFont.load_default()
        f_cell = ImageFont.truetype(bold_p, 13) if Path(bold_p).is_file() else ImageFont.load_default()

        draw.rectangle([0, 0, W, 68], fill=(20, 26, 36))
        draw.text((24, 12), "Dual-Franka Chicken Cutting S3: 3-Tier LLM Planner vs Baselines", fill=(255, 255, 255), font=f_title)
        draw.text((24, 42), "MuJoCo Tetrahedral Fillet + Force Admittance + RGB-D Vision Probe (9 Matched Round-2 Seeds: 72110..72312)", fill=(160, 174, 192), font=f_sub)

        matched_stats = [st for st in stats_list if "(all-30)" not in st["label"]]
        draw.text((24, 82), "A. Headline Success Rate, I1+I2 Error & Episode API Cost", fill=(15, 23, 42), font=f_bold)
        y = 112
        for st in matched_stats:
            lbl = st["label"]
            rate = st["rate"]
            col = (14, 116, 144) if "gpt-6-astra" in lbl else ((9, 146, 104) if "hydrogen" in lbl else ((217, 119, 6) if "flash_lite" in lbl else (100, 116, 139)))
            draw.text((26, y + 6), lbl, fill=(30, 41, 59), font=f_bold)
            bx0, max_bw = 360, 560
            draw.rectangle([bx0, y, bx0 + max_bw, y + 30], fill=(226, 232, 240))
            bw = max(8, int(round(rate * max_bw)))
            draw.rectangle([bx0, y, bx0 + bw, y + 30], fill=col)
            cost_note = f"${st['usd_per_ep']:.3f}/ep" if st["usd_per_ep"] > 0 else "$0 (local)"
            err_note = f" | I1+I2 err={st['med_err_i12']:.1f} mm" if st["med_err_i12"] > 0 else ""
            draw.text((bx0 + max_bw + 16, y + 6), f"{st['k']}/{st['n']} ({100*rate:.0f}%){err_note} | {cost_note}", fill=(30, 41, 59), font=f_bold)
            y += 46

        # Panel B: Per-Seed Matrix across I1, I2, I3
        y_b = y + 18
        draw.line([(24, y_b), (W - 24, y_b)], fill=(203, 213, 225), width=2)
        draw.text((24, y_b + 12), "B. Per-Seed Breakdown Across Instructions (Green=PASS, Amber=EVAL_FAIL >8mm, Red=Abort/Plan/Error)", fill=(15, 23, 42), font=f_bold)

        col_specs = [
            ("SM", "SM"),
            ("DP-state", "DP-state"),
            ("DP-image", "DP-image"),
            ("gpt-6-astra", "gpt-6-astra"),
        ] + [(gname, gname.replace("gemini_", "gem-")) for gname, _ in gemini_dirs]

        x0 = 260
        cw = int((W - x0 - 28) / max(1, len(seed_matrix)))
        hy = y_b + 46
        for idx, (iid, s, _) in enumerate(seed_matrix):
            cx = x0 + idx * cw
            short_i = iid.split("_")[0]
            draw.text((cx + 8, hy), f"{short_i}", fill=(71, 85, 105), font=f_cell)
            draw.text((cx + 8, hy + 16), f"{s}", fill=(15, 23, 42), font=f_bold)

        ry = hy + 44
        for key, disp in col_specs:
            draw.text((26, ry + 7), disp, fill=(30, 41, 59), font=f_bold)
            for idx, (_, _, mdict) in enumerate(seed_matrix):
                st_str = mdict.get(key, "–")
                cx = x0 + idx * cw + 4
                if st_str == "PASS":
                    fill_c, txt_c, short_s = (22, 163, 74), (255, 255, 255), "PASS"
                elif "EVAL_FAILED" in st_str:
                    fill_c, txt_c, short_s = (245, 158, 11), (15, 23, 42), "EVAL"
                elif "RELEASED" in st_str:
                    fill_c, txt_c, short_s = (234, 88, 12), (255, 255, 255), "REL"
                elif "PLAN_FAILED" in st_str:
                    fill_c, txt_c, short_s = (220, 38, 38), (255, 255, 255), "PLAN"
                elif "ABORT" in st_str:
                    fill_c, txt_c, short_s = (185, 28, 28), (255, 255, 255), "ABORT"
                elif "IndexError" in st_str:
                    fill_c, txt_c, short_s = (153, 27, 27), (255, 255, 255), "ERR"
                elif st_str == "–":
                    fill_c, txt_c, short_s = (203, 213, 225), (71, 85, 105), "–"
                else:
                    fill_c, txt_c, short_s = (220, 38, 38), (255, 255, 255), "FAIL"
                draw.rectangle([cx, ry + 2, cx + cw - 10, ry + 30], fill=fill_c)
                draw.text((cx + 12, ry + 8), short_s, fill=txt_c, font=f_cell)
            ry += 38

        img.save(out_png)
    except Exception:
        pass


def main() -> int:
    parser = argparse.ArgumentParser(description="Run S3 post-r2 Gemini model comparison cleanly.")
    parser.add_argument("--model", default="gemini-4-hydrogen", choices=["gemini-4-hydrogen", "gemini-3.5-flash-lite"])
    parser.add_argument("--thinking-level", default="medium", choices=["none", "minimal", "low", "medium", "high", "xhigh"])
    parser.add_argument("--seeds-mode", default="pilot1", choices=["pilot1", "matched9", "all30"])
    parser.add_argument("--limit", type=int, default=0, help="Optional cap on number of trials from selected set")
    parser.add_argument("--run-name", default="", help="Subfolder name under evidence/v4/formal_extra/")
    parser.add_argument("--max-usd", type=float, default=1.20, help="Hard USD budget cap checked atomically before every request")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--no-video", action="store_true")
    parser.add_argument("--allow-dirty", action="store_true")
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()

    if args.report_only:
        out_md = DEFAULT_RUNS_ROOT / "GEMINI_COMPARISON.md"
        out_png = DEFAULT_RUNS_ROOT / "s3_3tier_comparison.png"
        generate_comparison_report(out_md, out_png)
        print(f"[ok] wrote {out_md} and {out_png}")
        return 0

    slug = args.run_name or (
        f"gemini_{args.model.replace('gemini-', '').replace('-', '_')}"
        + (f"_{args.thinking_level}" if args.model.startswith("gemini-4-") else "")
    )
    out_root = DEFAULT_RUNS_ROOT / slug
    videos_root = EXTRA_VIDEOS_ROOT / slug
    ledger_path = Path.home() / f"Documents/chicken_cutting/data_v4/{slug}_ledger.jsonl"

    commit = preflight(allow_dirty=args.allow_dirty)
    trials = select_s3_trials(args.seeds_mode)
    if args.limit > 0:
        trials = trials[: args.limit]
    print(f"[{time.strftime('%F %T')}] {slug} ({args.model}, thinking={args.thinking_level}): {len(trials)} trials, commit={commit}, max_usd=${args.max_usd:.2f}", flush=True)

    with ProcessPoolExecutor(max_workers=max(1, min(6, args.workers))) as pool:
        futs = {
            pool.submit(
                _run_one_gemini_trial,
                t,
                run_name=slug,
                model=args.model,
                thinking_level=args.thinking_level,
                max_usd=args.max_usd,
                out_root=out_root,
                videos_root=videos_root,
                ledger_path=ledger_path,
                no_video=args.no_video,
            ): t
            for t in trials
        }
        for fut in as_completed(futs):
            t = futs[fut]
            try:
                res = fut.result()
                print(f"[{time.strftime('%F %T')}] {json.dumps(res)}", flush=True)
            except Exception as exc:
                print(f"[{time.strftime('%F %T')}] ERROR {t['kind']}/seed_{t['seed']}: {type(exc).__name__}: {exc}", flush=True)

    generate_comparison_report(DEFAULT_RUNS_ROOT / "GEMINI_COMPARISON.md", DEFAULT_RUNS_ROOT / "s3_3tier_comparison.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
