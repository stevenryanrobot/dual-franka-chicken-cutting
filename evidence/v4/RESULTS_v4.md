# RESULTS v4 — 第 2 轮正式实验结果（第 2 轮测试种子，tag `v4-prereg-r2` = 8a8323f）

数据：`evidence/v4/formal/`（392 个 trial，全部来自提交 8a8323f，`test_round` = 2），汇总快照 `evidence/v4/aggregate/`（`scripts/v4_aggregate.py`，04:47，已随 e893dd5 提交；04:48 重跑结果除时间戳外逐字相同）。消融 G 另见 `evidence/v4/formal/G/SUMMARY.md`。预注册 `evidence/v4/PREREGISTRATION_r2.md`，偏离 `evidence/v4/DEVIATIONS_r2.md`（R2-D1：DP 作业因 GPU 显存不足退出后重启，被中断的 trial 没有结果、从头重跑）。成功一律按 result.json 顶层 `success` 计；管家 04:55 独立重算，数字一致。

- round-2 data: `/home/steven/Documents/chicken_cutting/dual_franka_cutting/evidence/v4/formal` — completed trials **392**; in progress / unreadable: 0; non-GPT preregistered trials done: **392/392**.
- excluded before any method ran (scene cannot be built; PREREGISTRATION_r2, D3 precedent, all methods): S1/normal/70112.
- success: k/n [Wilson 95 %]; n = completed trials, E = preregistered cell size; n < E → "in progress"; nothing is extrapolated.
- AG / ablation C of round 2 with no trial: "pending (API credit)" (OpenAI credit was 0 when round 2 started; no mock / other model substitutes).
- "AG round 1 (gpt-6-astra, superseded skills)": round-1 (v3-prereg-r1) AG trials with a GPT decision (API_ERROR excluded), run with the round-1 skill code; shown separately, never pooled with round 2. Round-1 I3 used the round-1 I3 criterion.
- medians [IQR]; peak knife force = right-wrist force norm at 100 Hz (step-convergence peak check failed in v2: no conclusions from small peak differences); mean knife force = mean force norm during knife–tissue contact.

## 0. 完成情况（每格 N）

| cell | completed / expected |
|---|---|
| G/A | 40/40 |
| G/B | 40/40 |
| G/C | 0/40 — pending (API credit) |
| S1/AG | 0/29 — pending (API credit) |
| S1/DPimage | 29/29 |
| S1/DPimage_pert | 29/29 |
| S1/DPstate | 29/29 |
| S1/SM | 29/29 |
| S2/AG | 0/40 — pending (API credit) |
| S2/DPimage | 40/40 |
| S2/DPimage_pert | 40/40 |
| S2/DPstate | 40/40 |
| S2/SM | 40/40 |
| S3/AG | 0/30 — pending (API credit) |
| S3/DPimage | 9/9 |
| S3/DPimage_pert | 9/9 |
| S3/DPstate | 9/9 |
| S3/SM | 9/9 |

Code commits of round-2 trials: `8a8323f`×392

- 非 GPT 的预注册 trial 全部完成（392/392）。**AG 与消融 C 组第 2 轮 0 个 trial**：第 2 轮开始时 OpenAI 额度为 0（03:18 探测仍 429 `credit_balance_exhausted`），按预注册不用其他模型或模拟替代，标 "pending (API credit)"。
- S1 种子 70112 场景无法构建（预注册 §3.2，所有方法都排除），S1 每个方法 N = 29。

## 1. S1 正常场景

| cell | SM | DPstate | DPimage | AG | DPimage_pert (add-on variant) | AG round 1 (gpt-6-astra, superseded skills) |
|---|---|---|---|---|---|---|
| normal | 29/29 [88, 100] | 22/29 [58, 88] | 28/29 [83, 99] | pending (API credit) | 28/29 [83, 99] | no valid trial (API_ERROR 9) |
| **all** | 29/29 [88, 100] | 22/29 [58, 88] | 28/29 [83, 99] | pending (API credit) | 28/29 [83, 99] | no valid trial (API_ERROR 9) |

| method | n/E | success [95 %] | failure reasons | cut error mm | peak knife N | mean knife contact N | hold mean / std N | sim time s | recoveries | extra cut strokes (trials) | extra strips | own verify vs oracle TP/FN/FP/TN (agreement) | post-hoc probe TP/FN/FP/TN (agreement) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SM | 29/29 | 29/29 [88, 100] | – | 2.8 [2.3–3.3] | 2.61 [2.52–2.65] | 1.43 [1.32–1.52] | 1.00 / 0.022 | 32.8 [31.5–34.0] | 0 | 1 (1) | 0 | 29/0/0/1 (100%) | 29/0/0/0 (100%) |
| DPstate | 29/29 | 22/29 [58, 88] | END_FLAG×7 | 5.4 [3.3–6.5] | 3.09 [2.90–3.63] | 1.36 [1.24–1.45] | 0.90 / 0.066 | 30.6 [29.5–34.2] | 0 | 0 (0) | 0 | – | 22/7/0/0 (76%) |
| DPimage | 29/29 | 28/29 [83, 99] | END_FLAG×1 | 3.2 [2.0–3.4] | 3.23 [2.99–3.69] | 1.37 [1.26–1.51] | 1.23 / 0.124 | 30.7 [29.1–33.6] | 0 | 0 (0) | 0 | – | 21/7/0/1 (76%) |
| AG | 0/29 | pending (API credit) | | | | | | | | | | | |
| DPimage_pert (add-on variant) | 29/29 | 28/29 [83, 99] | END_FLAG×1 | 3.2 [2.4–3.4] | 3.18 [2.51–3.38] | 1.33 [1.19–1.46] | 0.97 / 0.093 | 32.3 [29.1–38.8] | 0 | 0 (0) | 0 | – | 20/8/0/1 (72%) |

## 2. S2 扰动 / 分布外（8 类 × 5）

| cell | SM | DPstate | DPimage | AG | DPimage_pert (add-on variant) | AG round 1 (gpt-6-astra, superseded skills) |
|---|---|---|---|---|---|---|
| bump_after_cut | 3/5 [23, 88] | 3/5 [23, 88] | 4/5 [38, 96] | pending (API credit) | 4/5 [38, 96] | 0/1 [0, 79] (valid only; 1 API_ERROR excluded) |
| lateral_offset | 5/5 [57, 100] | 0/5 [0, 43] | 0/5 [0, 43] | pending (API credit) | 3/5 [23, 88] | 2/2 [34, 100] (valid only; 1 API_ERROR excluded) |
| lens_occlusion | 5/5 [57, 100] | 4/5 [38, 96] | 4/5 [38, 96] | pending (API credit) | 4/5 [38, 96] | 2/2 [34, 100] (valid only; 1 API_ERROR excluded) |
| push_occlusion_sync | 5/5 [57, 100] | 1/5 [4, 62] | 2/5 [12, 77] | pending (API credit) | 2/5 [12, 77] | 1/1 [21, 100] (valid only; 1 API_ERROR excluded) |
| shape_ood | 4/5 [38, 96] | 0/5 [0, 43] | 0/5 [0, 43] | pending (API credit) | 2/5 [12, 77] | 0/2 [0, 66] |
| slip_push_strong | 5/5 [57, 100] | 1/5 [4, 62] | 3/5 [23, 88] | pending (API credit) | 2/5 [12, 77] | 2/2 [34, 100] (valid only; 1 API_ERROR excluded) |
| slip_push_weak | 5/5 [57, 100] | 2/5 [12, 77] | 3/5 [23, 88] | pending (API credit) | 3/5 [23, 88] | 1/2 [9, 91] (valid only; 1 API_ERROR excluded) |
| stiffness_ood | 5/5 [57, 100] | 1/5 [4, 62] | 2/5 [12, 77] | pending (API credit) | 1/5 [4, 62] | 1/1 [21, 100] (valid only; 1 API_ERROR excluded) |
| **all** | 37/40 [80, 97] | 12/40 [18, 45] | 18/40 [31, 60] | pending (API credit) | 21/40 [37, 67] | 9/13 [42, 87] (valid only; 7 API_ERROR excluded) |

| method | n/E | success [95 %] | failure reasons | cut error mm | peak knife N | mean knife contact N | hold mean / std N | sim time s | recoveries | extra cut strokes (trials) | extra strips | own verify vs oracle TP/FN/FP/TN (agreement) | post-hoc probe TP/FN/FP/TN (agreement) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SM | 40/40 | 37/40 [80, 97] | RELEASED_UNVERIFIED×2, EPISODE_TIMEOUT×1 | 3.1 [2.3–3.6] | 2.62 [2.52–2.67] | 1.41 [1.29–1.66] | 1.00 / 0.036 | 54.1 [41.8–66.8] | 20 | 32 (27) | 0 | 37/8/0/6 (84%) | 35/1/0/1 (+3 und.) (97%) |
| DPstate | 40/40 | 12/40 [18, 45] | END_FLAG×26, TIMEOUT×2 | 5.9 [3.2–12.5] | 3.03 [2.53–3.38] | 1.41 [1.25–1.65] | 0.82 / 0.141 | 31.9 [26.4–41.1] | 0 | 0 (0) | 1 | – | 8/12/0/18 (+2 und.) (68%) |
| DPimage | 40/40 | 18/40 [31, 60] | END_FLAG×16, TIMEOUT×6 | 3.7 [2.8–11.9] | 3.25 [2.41–4.52] | 1.37 [1.12–1.67] | 0.71 / 0.141 | 39.7 [29.7–101.0] | 0 | 0 (0) | 3 | – | 15/12/0/12 (+1 und.) (69%) |
| AG | 0/40 | pending (API credit) | | | | | | | | | | | |
| DPimage_pert (add-on variant) | 40/40 | 21/40 [37, 67] | END_FLAG×18, TIMEOUT×1 | 3.2 [2.0–4.2] | 3.68 [2.66–4.37] | 1.34 [1.12–1.69] | 0.85 / 0.144 | 42.8 [29.1–54.5] | 0 | 0 (0) | 4 | – | 13/12/0/14 (+1 und.) (69%) |

## 3. S3 新指令能力覆盖（不与成功率混算）

| instruction | SM | DPstate | DPimage | AG | DPimage_pert (add-on variant) | AG round 1 (gpt-6-astra, superseded skills) |
|---|---|---|---|---|---|---|
| I1_three_pieces | 0/3 [0, 56] | 0/3 [0, 56] | 0/3 [0, 56] | pending (API credit) | 0/3 [0, 56] | 3/7 [16, 75] (valid only; 3 API_ERROR excluded) |
| I2_cut_at_third | 0/3 [0, 56] | 1/3 [6, 79] | 0/3 [0, 56] | pending (API credit) | 0/3 [0, 56] | 5/7 [36, 92] (valid only; 3 API_ERROR excluded) |
| I3_trim_tip_then_halve | 0/3 [0, 56] | 0/3 [0, 56] | 0/3 [0, 56] | pending (API credit) | 0/3 [0, 56] | 3/6 [19, 81] (valid only; 4 API_ERROR excluded) |

| S3 method | cut error mm (all cuts) | failure reasons | extra cut strokes (trials) | extra strips |
|---|---|---|---|---|
| SM | 15.8 [14.0–20.6] | EVAL_FAILED_AFTER_METHOD_COMPLETE×9 | 0 (0) | 0 |
| DPstate | 17.4 [11.9–22.0] | END_FLAG×8 | 0 (0) | 0 |
| DPimage | 15.8 [11.3–17.5] | END_FLAG×9 | 0 (0) | 1 |
| DPimage_pert (add-on variant) | 15.8 [13.1–16.7] | END_FLAG×9 | 0 (0) | 0 |

- **DP-state 在 I2 72212 有 1 次成功**：DP 不读指令（策略输入里没有指令），这次切口离 I2 的目标（1/3 处）7.3 mm，落在 8 mm 容差内（块质量 0.54 / 0.46），其余两个 I2 种子误差 23.8 / 32.2 mm。这是切口碰巧落在容差内，不是指令能力；照实计入 1/9，不改判据、不剔除。
- 第 2 轮 I3 是新定义（0.75 / 0.375，预注册附录 R2-A）；第 1 轮 AG 的 I3 列按第 1 轮定义，两者不可直接比较。

## 4. 消融 G（每格 N = 10；C 组 pending）

| scene | A | B | C | C round 1 (gpt-6-astra, superseded skills; valid only) |
|---|---|---|---|---|
| G_nominal | 10/10 [72, 100] | 10/10 [72, 100] | pending (API credit) | 1/2 [9, 91] (valid only; 2 API_ERROR excluded) |
| G_resist_low | 10/10 [72, 100] | 10/10 [72, 100] | pending (API credit) | 2/2 [34, 100] (valid only; 2 API_ERROR excluded) |
| G_resist_high | 3/10 [11, 60] | 9/10 [60, 98] | pending (API credit) | 1/1 [21, 100] (valid only; 3 API_ERROR excluded) |
| G_offset | 10/10 [72, 100] | 10/10 [72, 100] | pending (API credit) | 1/1 [21, 100] (valid only; 3 API_ERROR excluded) |
| **all** | 33/40 [68, 91] | 39/40 [87, 100] | pending (API credit) | 5/6 [44, 97] (valid only; 10 API_ERROR excluded) |

| group | scene | n/E | success | overload ABORT (KNIFE/HOLD_OVERLOAD) | other failures | peak knife N median / max | mean knife contact N | sim time s |
|---|---|---|---|---|---|---|---|---|
| A | ALL | 40/40 | 33/40 [68, 91] | 7 | – | 3.74 / 12.12 | 0.90 [0.70–2.04] | 37.1 [36.4–37.6] |
| A | G_nominal | 10/10 | 10/10 [72, 100] | 0 | – | 3.58 / 8.31 | 0.86 [0.82–1.02] | 37.5 [36.6–37.8] |
| A | G_resist_low | 10/10 | 10/10 [72, 100] | 0 | – | 2.05 / 2.67 | 0.50 [0.44–0.58] | 37.1 [36.8–37.5] |
| A | G_resist_high | 10/10 | 3/10 [11, 60] | 7 | – | 12.04 / 12.12 | 2.50 [2.35–2.74] | 26.8 [26.6–33.9] |
| A | G_offset | 10/10 | 10/10 [72, 100] | 0 | – | 3.88 / 10.75 | 0.92 [0.87–1.33] | 37.3 [37.1–37.9] |
| B | ALL | 40/40 | 39/40 [87, 100] | 0 | UNSUPPORTED_SEAM_ORIENTATION×1 | 2.51 / 3.41 | 1.41 [1.16–1.69] | 32.5 [30.0–39.0] |
| B | G_nominal | 10/10 | 10/10 [72, 100] | 0 | – | 2.55 / 2.67 | 1.38 [1.32–1.43] | 31.7 [31.1–32.6] |
| B | G_resist_low | 10/10 | 10/10 [72, 100] | 0 | – | 2.33 / 2.59 | 1.02 [0.88–1.06] | 29.0 [28.8–29.6] |
| B | G_resist_high | 10/10 | 9/10 [60, 98] | 0 | UNSUPPORTED_SEAM_ORIENTATION×1 | 2.63 / 3.41 | 1.81 [1.75–1.85] | 43.8 [40.9–65.1] |
| B | G_offset | 10/10 | 10/10 [72, 100] | 0 | – | 2.53 / 2.72 | 1.50 [1.37–1.62] | 33.9 [32.6–36.2] |

## 5. 两两比较（Fisher 精确检验，仅作描述）

| suite | a | b | a k/n | b k/n | p |
|---|---|---|---|---|---|
| S1 | SM | DPstate | 29/29 | 22/29 | 0.0104 |
| S1 | SM | DPimage | 29/29 | 28/29 | 1 |
| S2 | SM | DPstate | 37/40 | 12/40 | 7.97e-09 |
| S2 | SM | DPimage | 37/40 | 18/40 | 6.56e-06 |
| G/ALL | A | B | 33/40 | 39/40 | 0.0568 |
| G/G_nominal | A | B | 10/10 | 10/10 | 1 |
| G/G_resist_low | A | B | 10/10 | 10/10 | 1 |
| G/G_resist_high | A | B | 3/10 | 9/10 | 0.0198 |
| G/G_offset | A | B | 10/10 | 10/10 | 1 |

## 6. DP 推理

| cell | trials | latency ms mean (median [IQR]) | p95 ms (max) | achievable Hz (median) | ended by |
|---|---|---|---|---|---|
| S1/DPimage/ALL | 29 | 60.4 [59.6–63.2] | 96.0 | 16.5 | {'end_flag': 29} |
| S1/DPimage_pert/ALL | 29 | 61.5 [59.9–62.6] | 113.4 | 16.3 | {'end_flag': 29} |
| S1/DPstate/ALL | 29 | 58.8 [57.9–60.7] | 102.7 | 17.0 | {'end_flag': 29} |
| S2/DPimage/ALL | 40 | 34.6 [33.2–47.2] | 95.3 | 28.9 | {'timeout': 9, 'end_flag': 31} |
| S2/DPimage_pert/ALL | 40 | 40.2 [33.3–49.4] | 106.0 | 24.9 | {'end_flag': 39, 'timeout': 1} |
| S2/DPstate/ALL | 40 | 41.6 [32.7–46.4] | 63.8 | 24.0 | {'end_flag': 38, 'timeout': 2} |
| S3/DPimage/ALL | 9 | 31.9 [31.6–33.0] | 44.1 | 31.3 | {'end_flag': 9} |
| S3/DPimage_pert/ALL | 9 | 31.2 [31.0–31.4] | 39.7 | 32.1 | {'end_flag': 9} |
| S3/DPstate/ALL | 9 | 32.3 [31.8–32.9] | 43.7 | 31.0 | {'end_flag': 9} |

- 延迟是共享 GPU 上的墙钟时间（同一张 RTX 4090 上有另一个用户的训练，R2-D1），S1 中位约 60 ms，比第 1 轮（约 30 ms）慢一倍；不能当作方法本身的推理速度，也不与第 1 轮比较。

## 7. 与第 1 轮的对照（不同种子，仅描述）

第 1 轮结果整体保留（SM/AG/G 被取代，见 `evidence/v3/formal/ROUND1_SUPERSEDED.md`）。两轮种子不同、每类 N = 5，下面的差异不作统计宣称。

| 方法 | S1 r1 → r2 | S2 r1 → r2 | S3 r1 → r2 |
|---|---|---|---|
| SM | 26/29 → 29/29 | 26/40 → 37/40 | 0/9 → 0/9 |
| DP-state（同一 checkpoint） | 20/29 → 22/29 | 16/40 → 12/40 | 0/9 → 1/9 |
| DP-image（r2 重新选定 V2c） | 26/29 → 28/29 | 15/40 → 18/40 | 0/9 → 0/9 |
| 消融 A / B，G_resist_high | 6/10 / 8/10 → 3/10 / 9/10 | | |

SM 的 S2 分类（r1 → r2）：bump_after_cut 1/5 → 3/5，lateral_offset 4/5 → 5/5，lens_occlusion 5/5 → 5/5，push_occlusion_sync 5/5 → 5/5，shape_ood 2/5 → 4/5，slip_push_strong 4/5 → 5/5，slip_push_weak 3/5 → 5/5，stiffness_ood 2/5 → 5/5。

## 8. 结论（只写数据支持的）

1. **第 2 轮技能层（SM）在 S1、S2 上都很高**：S1 29/29、S2 37/40（8 类中 6 类 5/5）。S2 的 3 次失败：bump_after_cut 2 次 RELEASED_UNVERIFIED，shape_ood 1 次 EPISODE_TIMEOUT；bump_after_cut 正是冻结回归里唯一退步、写进"未修复"清单的类。SM 自己的 verify 与 oracle 比：S1 0 次假阳性、0 次假阴性；S2 0 次假阳性（没有一次把未切断判成切断）、8 次假阴性（导致多切，S2 共 32 次额外切割分布在 27 个 trial）。与第 1 轮（26/29、26/40）相比更高，但种子不同、N 小，只作描述。
2. **新指令（S3）上，非 agentic 方法仍然做不到**：SM 0/9（每刀都切在中间，误差中位 15.8 mm），DP-image 0/9，附加 DPimage_pert 0/9，DP-state 1/9（上面说明的碰巧落在容差内）。**AG 第 2 轮 S3 没有数据**，所以第 2 轮无法回答"agentic 方法在新指令上是否更好"；只有第 1 轮（旧技能、gpt-6-astra）AG 有效 trial 11/20（单独一栏）。
3. **DP 在分布内接近 SM，在 S2 明显更差**：S1 DP-image 28/29、DP-state 22/29（SM 29/29）；S2 DP-state 12/40、DP-image 18/40、附加 DPimage_pert 21/40（SM 37/40）。DP 在 lateral_offset、shape_ood 上 DP-state / DP-image 都是 0/5，DPimage_pert（用扰动示范微调）分别 3/5、2/5——方向一致但每类 N = 5，不作宣称。DP 的失败多数是 END_FLAG（策略自己发出结束信号，但评估不合格），其余为 TIMEOUT。
4. **力反馈（消融 G）**：高阻力场景固定进刀 A 3/10（7 次 KNIFE_OVERLOAD 中止），导纳 B 9/10（0 次过载，1 次 UNSUPPORTED_SEAM_ORIENTATION）；该场景平均接触力 A 2.50 N vs B 1.81 N。其他三个场景两者都是 10/10。全部 40 个：A 33/40、B 39/40（Fisher p = 0.057，仅描述）。与第 1 轮方向一致（A 6/10、B 8/10）。
5. **同一个 DP-state checkpoint 在两轮之间 S2 从 16/40 变成 12/40**（方法与代码未变，只换种子），说明在每类 N = 5 的规模下种子带来的波动有几个 trial 那么大；这也是第 7 节的轮间差异只作描述的理由。

## 9. 局限

- **AG 第 2 轮没有任何 trial**（额度为 0），所以论文的核心比较（agentic vs 技能/DP，尤其 S3）在第 2 轮缺失；第 1 轮 AG 只有部分有效 trial（S1 0 个），且用的是被取代的技能。额度恢复后的补跑按预注册 §6（上限 3000 次调用，标签 `formal_r2/…`），不改其他方法的结果。
- 组织参数是合成的，未用真实鸡肉标定；结论只适用于本仿真。
- N 小（S2 每类 5、S3 每条指令 3、G 每场景 10），区间很宽；Fisher p 值无多重比较校正，只作描述。
- 方法在开发种子上针对第 1 轮失败做了优化（预注册 §2）；第 2 轮测试种子事先未被任何方法运行，但"第 1 轮失败 → 修改 → 第 2 轮更好"仍可能部分来自对这些失败类型的针对性调整，论文须说明迭代轮数。
- 判定依赖 oracle 断裂图真值；评估器版事后探测与 oracle 的一致率：SM 97–100 %，DP 68–76 %（主要是假阴性），不用于判成功。
- 峰值力在 v2 步长收敛检查中未通过，小的峰值差异不作结论（消融 G 用过载中止次数与平均接触力）。
- DP 推理延迟受共享 GPU 影响（第 6 节），不代表方法速度。
