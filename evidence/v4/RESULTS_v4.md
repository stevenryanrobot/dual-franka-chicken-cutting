# RESULTS v4 — 第 2 轮正式实验结果（第 2 轮测试种子，tag `v4-prereg-r2` = 8a8323f）— v3（含 AG 第 2 轮）

数据：`evidence/v4/formal/`（509 个 trial，全部来自提交 8a8323f，`test_round` = 2：非 GPT 392 个 + AG 99 个 + 消融 C 18 个），汇总 `evidence/v4/aggregate/`（`scripts/v4_aggregate.py`，2026-12-07 10:47 重跑，AG 第 2 轮全部结束之后）。消融 G 另见 `evidence/v4/formal/G/SUMMARY.md`。预注册 `evidence/v4/PREREGISTRATION_r2.md`，偏离 `evidence/v4/DEVIATIONS_r2.md`（R2-D1：DP 作业因 GPU 显存不足重启；R2-D2：AG 第 2 轮省钱规则——20 美元上限、消融 C 每场景前 5 个种子、每 suite 2 个试点，在任何第 2 轮 GPT 调用之前定下；R2-D3：AG 第 2 轮执行记录）。成功一律按 result.json 顶层 `success` 计。v2 版本（AG pending）保留在 `superseded_results_v2/`。

- 成功：k/n [Wilson 95 %]；n = 实际运行完成的 trial；"not run (budget)" 的 trial 不算失败、不进 n。
- "AG round 1 (gpt-6-astra, superseded skills)"：第 1 轮（v3-prereg-r1）有 GPT 决策的 AG trial（API_ERROR 除外），用第 1 轮技能代码；单独一栏，**不与第 2 轮合并**。第 1 轮 I3 用第 1 轮定义。
- 中位数 [IQR]；峰值刀力 = 右腕力范数 100 Hz（步长收敛的峰值项未通过：小的峰值差异不作结论）；平均刀力 = 刀–组织接触期间的平均力。
- S1 种子 70112 场景无法构建（预注册 §3.2，所有方法都排除），S1 每方法 N = 29。

## 0. 完成情况（每格 N）

| cell | completed / expected |
|---|---|
| G/A | 40/40 |
| G/B | 40/40 |
| G/C | 18/18 (+2 not run (budget); group C planned 5 seeds/scene, R2-D2) |
| S1/AG | 29/29 |
| S1/DPimage | 29/29 |
| S1/DPimage_pert | 29/29 |
| S1/DPstate | 29/29 |
| S1/SM | 29/29 |
| S2/AG | 40/40 |
| S2/DPimage | 40/40 |
| S2/DPimage_pert | 40/40 |
| S2/DPstate | 40/40 |
| S2/SM | 40/40 |
| S3/AG | 30/30 |
| S3/DPimage | 9/9 |
| S3/DPimage_pert | 9/9 |
| S3/DPstate | 9/9 |
| S3/SM | 9/9 |

Code commits of round-2 trials: `8a8323f`×509

- 非 GPT 的预注册 trial 全部完成（392/392）。
- **AG 第 2 轮**（gpt-6-astra，代码 = tag 干净 worktree，调度器 `v4_ag/budget_run.py`，规则 R2-D2）：S3 30/30、S2 40/40、S1 29/29 全部运行；**消融 C** 按 R2-D2 每场景前 5 个种子共 20 个计划，**18 个运行、2 个 not run (budget)**（G_resist_high 73214、G_offset 73314；`evidence/v4/formal/AG_R2_NOT_RUN_BUDGET.md`）。
- 第 2 轮 API_ERROR trial：**0**；额度中断（429 insufficient_quota）：**0 次**（`formal_api_error_quota/` 不存在，没有移走或重跑的 trial）；账本中第 2 轮请求 1159 条，失败请求 0 条；非法选择 0。
- agent 侧冻结检查（A5，开发种子 48590–48592，真 GPT）：2/3 成功、0 非法、0 API 错误 → 按预注册规则采用 `r2` 提示词变体（`evidence/v4/AG_FREEZE.md`）。
- 第 2 轮 GPT 花费（账本 token × gpt-6-astra 价格：输入 $10 / 缓存输入 $1 / 输出 $50 每百万 token，不含缓存写入）：**估算 $18.67，1159 次请求**（冻结检查 46 次 $0.98；正式 S3 382 次 $7.16、S2 396 次 $6.12、S1 209 次 $2.77、C 126 次 $1.64）。

## 1. S1 正常场景

| cell | SM | DPstate | DPimage | AG | DPimage_pert (add-on variant) | AG round 1 (gpt-6-astra, superseded skills) |
|---|---|---|---|---|---|---|
| normal | 29/29 [88, 100] | 22/29 [58, 88] | 28/29 [83, 99] | 29/29 [88, 100] | 28/29 [83, 99] | no valid trial (API_ERROR 9) |
| **all** | 29/29 [88, 100] | 22/29 [58, 88] | 28/29 [83, 99] | 29/29 [88, 100] | 28/29 [83, 99] | no valid trial (API_ERROR 9) |



| method | n/E | success [95 %] | failure reasons | cut error mm | peak knife N | mean knife contact N | hold mean / std N | sim time s | recoveries | extra cut strokes (trials) | extra strips | own verify vs oracle TP/FN/FP/TN (agreement) | post-hoc probe TP/FN/FP/TN (agreement) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SM | 29/29 | 29/29 [88, 100] | – | 2.8 [2.3–3.3] | 2.61 [2.52–2.65] | 1.43 [1.32–1.52] | 1.00 / 0.022 | 32.8 [31.5–34.0] | 0 | 1 (1) | 0 | 29/0/0/1 (100%) | 29/0/0/0 (100%) |
| DPstate | 29/29 | 22/29 [58, 88] | END_FLAG×7 | 5.4 [3.3–6.5] | 3.09 [2.90–3.63] | 1.36 [1.24–1.45] | 0.90 / 0.066 | 30.6 [29.5–34.2] | 0 | 0 (0) | 0 | – | 22/7/0/0 (76%) |
| DPimage | 29/29 | 28/29 [83, 99] | END_FLAG×1 | 3.2 [2.0–3.4] | 3.23 [2.99–3.69] | 1.37 [1.26–1.51] | 1.23 / 0.124 | 30.7 [29.1–33.6] | 0 | 0 (0) | 0 | – | 21/7/0/1 (76%) |
| AG | 29/29 | 29/29 [88, 100] | – | 2.8 [2.3–3.3] | 2.61 [2.52–2.65] | 1.43 [1.32–1.52] | 1.00 / 0.022 | 32.8 [31.5–34.0] | 0 | 1 (1) | 0 | 29/0/0/1 (100%) | 29/0/0/0 (100%) |
| DPimage_pert (add-on variant) | 29/29 | 28/29 [83, 99] | END_FLAG×1 | 3.2 [2.4–3.4] | 3.18 [2.51–3.38] | 1.33 [1.19–1.46] | 0.97 / 0.093 | 32.3 [29.1–38.8] | 0 | 0 (0) | 0 | – | 20/8/0/1 (72%) |

- **AG 在全部 29 个种子上选择的技能序列与 SM 完全相同**，仿真确定性，所以每个指标都与 SM 一模一样（29/29）。AG 多出的只是 GPT 等待时间（见第 6 节）。

## 2. S2 扰动 / 分布外（8 类 × 5）

| cell | SM | DPstate | DPimage | AG | DPimage_pert (add-on variant) | AG round 1 (gpt-6-astra, superseded skills) |
|---|---|---|---|---|---|---|
| bump_after_cut | 3/5 [23, 88] | 3/5 [23, 88] | 4/5 [38, 96] | 3/5 [23, 88] | 4/5 [38, 96] | 0/1 [0, 79] (valid only; 1 API_ERROR excluded) |
| lateral_offset | 5/5 [57, 100] | 0/5 [0, 43] | 0/5 [0, 43] | 5/5 [57, 100] | 3/5 [23, 88] | 2/2 [34, 100] (valid only; 1 API_ERROR excluded) |
| lens_occlusion | 5/5 [57, 100] | 4/5 [38, 96] | 4/5 [38, 96] | 5/5 [57, 100] | 4/5 [38, 96] | 2/2 [34, 100] (valid only; 1 API_ERROR excluded) |
| push_occlusion_sync | 5/5 [57, 100] | 1/5 [4, 62] | 2/5 [12, 77] | 5/5 [57, 100] | 2/5 [12, 77] | 1/1 [21, 100] (valid only; 1 API_ERROR excluded) |
| shape_ood | 4/5 [38, 96] | 0/5 [0, 43] | 0/5 [0, 43] | 4/5 [38, 96] | 2/5 [12, 77] | 0/2 [0, 66] |
| slip_push_strong | 5/5 [57, 100] | 1/5 [4, 62] | 3/5 [23, 88] | 5/5 [57, 100] | 2/5 [12, 77] | 2/2 [34, 100] (valid only; 1 API_ERROR excluded) |
| slip_push_weak | 5/5 [57, 100] | 2/5 [12, 77] | 3/5 [23, 88] | 5/5 [57, 100] | 3/5 [23, 88] | 1/2 [9, 91] (valid only; 1 API_ERROR excluded) |
| stiffness_ood | 5/5 [57, 100] | 1/5 [4, 62] | 2/5 [12, 77] | 5/5 [57, 100] | 1/5 [4, 62] | 1/1 [21, 100] (valid only; 1 API_ERROR excluded) |
| **all** | 37/40 [80, 97] | 12/40 [18, 45] | 18/40 [31, 60] | 37/40 [80, 97] | 21/40 [37, 67] | 9/13 [42, 87] (valid only; 7 API_ERROR excluded) |



| method | n/E | success [95 %] | failure reasons | cut error mm | peak knife N | mean knife contact N | hold mean / std N | sim time s | recoveries | extra cut strokes (trials) | extra strips | own verify vs oracle TP/FN/FP/TN (agreement) | post-hoc probe TP/FN/FP/TN (agreement) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SM | 40/40 | 37/40 [80, 97] | RELEASED_UNVERIFIED×2, EPISODE_TIMEOUT×1 | 3.1 [2.3–3.6] | 2.62 [2.52–2.67] | 1.41 [1.29–1.66] | 1.00 / 0.036 | 54.1 [41.8–66.8] | 20 | 32 (27) | 0 | 37/8/0/6 (84%) | 35/1/0/1 (+3 und.) (97%) |
| DPstate | 40/40 | 12/40 [18, 45] | END_FLAG×26, TIMEOUT×2 | 5.9 [3.2–12.5] | 3.03 [2.53–3.38] | 1.41 [1.25–1.65] | 0.82 / 0.141 | 31.9 [26.4–41.1] | 0 | 0 (0) | 1 | – | 8/12/0/18 (+2 und.) (68%) |
| DPimage | 40/40 | 18/40 [31, 60] | END_FLAG×16, TIMEOUT×6 | 3.7 [2.8–11.9] | 3.25 [2.41–4.52] | 1.37 [1.12–1.67] | 0.71 / 0.141 | 39.7 [29.7–101.0] | 0 | 0 (0) | 3 | – | 15/12/0/12 (+1 und.) (69%) |
| AG | 40/40 | 37/40 [80, 97] | RECOVER_FAILED×1, METHOD_ABORTED×1, EPISODE_TIMEOUT×1 | 3.1 [2.3–3.6] | 2.62 [2.52–2.67] | 1.41 [1.30–1.66] | 1.00 / 0.036 | 53.9 [41.0–61.9] | 21 | 29 (25) | 0 | 37/7/0/6 (86%) | 35/1/0/1 (+3 und.) (97%) |
| DPimage_pert (add-on variant) | 40/40 | 21/40 [37, 67] | END_FLAG×18, TIMEOUT×1 | 3.2 [2.0–4.2] | 3.68 [2.66–4.37] | 1.34 [1.12–1.69] | 0.85 / 0.144 | 42.8 [29.1–54.5] | 0 | 0 (0) | 4 | – | 13/12/0/14 (+1 und.) (69%) |

- **AG 37/40，与 SM 相同，且失败在同样 3 个种子上**：shape_ood 71413（两者都 EPISODE_TIMEOUT）、bump_after_cut 71710（AG RECOVER_FAILED / SM RELEASED_UNVERIFIED）、71713（AG METHOD_ABORTED / SM RELEASED_UNVERIFIED）。40 个种子中 37 个 AG 的技能序列与 SM 完全相同；不同的 3 个是上面 2 个 bump_after_cut 失败和 1 个 slip_push_weak（71013，两者都成功）。在 bump_after_cut 上 AG 没有把 SM 的"未验证就松开"变成成功，只是换了一种失败方式（中止/恢复失败）——比"未验证就松开"更安全，但不是成功。
- 第 1 轮 AG（旧技能）S2 有效 trial 9/13，单独一栏，不合并。

## 3. S3 新指令能力覆盖（不与成功率混算）

| instruction | SM | DPstate | DPimage | AG | DPimage_pert (add-on variant) | AG round 1 (gpt-6-astra, superseded skills) |
|---|---|---|---|---|---|---|
| I1_three_pieces | 0/3 [0, 56] | 0/3 [0, 56] | 0/3 [0, 56] | 7/10 [40, 89] | 0/3 [0, 56] | 3/7 [16, 75] (valid only; 3 API_ERROR excluded) |
| I2_cut_at_third | 0/3 [0, 56] | 1/3 [6, 79] | 0/3 [0, 56] | 9/10 [60, 98] | 0/3 [0, 56] | 5/7 [36, 92] (valid only; 3 API_ERROR excluded) |
| I3_trim_tip_then_halve | 0/3 [0, 56] | 0/3 [0, 56] | 0/3 [0, 56] | 6/10 [31, 83] | 0/3 [0, 56] | 3/6 [19, 81] (valid only; 4 API_ERROR excluded) |

| S3 method | cut error mm (all cuts) | failure reasons | extra cut strokes (trials) | extra strips |
|---|---|---|---|---|
| SM | 15.8 [14.0–20.6] | EVAL_FAILED_AFTER_METHOD_COMPLETE×9 | 0 (0) | 0 |
| DPstate | 17.4 [11.9–22.0] | END_FLAG×8 | 0 (0) | 0 |
| DPimage | 15.8 [11.3–17.5] | END_FLAG×9 | 0 (0) | 1 |
| AG | 2.2 [1.1–6.6] | EVAL_FAILED_AFTER_METHOD_COMPLETE×5, METHOD_ABORTED×2, IndexError×1 | 9 (7) | 3 |
| DPimage_pert (add-on variant) | 15.8 [13.1–16.7] | END_FLAG×9 | 0 (0) | 0 |

- **AG 第 2 轮 S3：22/30**（I1 7/10、I2 9/10、I3 6/10；Wilson 95 % 合计 [56, 86] %）。同样只看 SM/DP 跑过的每条指令前 3 个种子（72x10–72x12）：**AG 6/9（I1 2/3、I2 2/3、I3 2/3），SM 0/9、DP-image 0/9、DPimage_pert 0/9、DP-state 1/9**。
- AG 的 8 次失败：5 次 EVAL_FAILED_AFTER_METHOD_COMPLETE——方法自认为完成，块数也对或差一块，但**第二刀位置超出 8 mm 容差**（I1 72114 第二刀 12.7 mm、72119 15.4 mm；I3 72314 10.9 mm、72315 9.2 mm、72319 8.5 mm；第一刀都在容差内）；2 次 METHOD_ABORTED（I1 72110 第一刀后中止、2 块；I2 72211 切口误差 10.0 mm 并产生 3 条额外肉条）；1 次 **IndexError**（I3 72312：第一刀后 `verify` 中的 `vision_probe` 对空点集求分位数抛异常——冻结技能代码的一个缺陷，未修，记为失败；oracle 也判为未切断（1 块），所以不论是否抛异常都是失败）。
- 开发种子上的脚本回放（A5，同一 GPT 决策重放，无 GPT）曾给出冻结技能 28/31；正式 S3 22/30。两者种子不同、前者包含 S2，不能直接比较；主要剩余失败是第二刀位置（上面 5 次）。
- **DP-state 在 I2 72212 有 1 次成功**：DP 不读指令（策略输入里没有指令），这次切口离 I2 的目标（1/3 处）7.3 mm，落在 8 mm 容差内（块质量 0.54 / 0.46），其余两个 I2 种子误差 23.8 / 32.2 mm。这是切口碰巧落在容差内，不是指令能力；照实计入 1/9，不改判据、不剔除。
- 第 2 轮 I3 是新定义（0.75 / 0.375，预注册附录 R2-A）；第 1 轮 AG 的 I3 列按第 1 轮定义，两者不可直接比较。

## 4. 消融 G（A、B 每格 N = 10；C 按 R2-D2 每场景前 5 个种子，2 个 not run (budget)）

| scene | A | B | C | C round 1 (gpt-6-astra, superseded skills; valid only) |
|---|---|---|---|---|
| G_nominal | 10/10 [72, 100] | 10/10 [72, 100] | 5/5 [57, 100] | 1/2 [9, 91] (valid only; 2 API_ERROR excluded) |
| G_resist_low | 10/10 [72, 100] | 10/10 [72, 100] | 5/5 [57, 100] | 2/2 [34, 100] (valid only; 2 API_ERROR excluded) |
| G_resist_high | 3/10 [11, 60] | 9/10 [60, 98] | 4/4 [51, 100] (+1 not run (budget)) | 1/1 [21, 100] (valid only; 3 API_ERROR excluded) |
| G_offset | 10/10 [72, 100] | 10/10 [72, 100] | 4/4 [51, 100] (+1 not run (budget)) | 1/1 [21, 100] (valid only; 3 API_ERROR excluded) |
| **all** | 33/40 [68, 91] | 39/40 [87, 100] | 18/18 [82, 100] (+2 not run (budget)) | 5/6 [44, 97] (valid only; 10 API_ERROR excluded) |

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
| C | ALL | 18/18 | 18/18 [82, 100] | 0 | – | 2.56 / 2.72 | 1.36 [1.16–1.56] | 31.7 [30.3–34.6] |
| C | G_nominal | 5/5 | 5/5 [57, 100] | 0 | – | 2.58 / 2.67 | 1.39 [1.37–1.44] | 31.6 [31.5–32.2] |
| C | G_resist_low | 5/5 | 5/5 [57, 100] | 0 | – | 2.26 / 2.51 | 1.06 [1.04–1.11] | 29.7 [29.5–29.9] |
| C | G_resist_high | 4/4 | 4/4 [51, 100] | 0 | – | 2.60 / 2.65 | 1.79 [1.76–1.82] | 39.7 [39.1–42.0] |
| C | G_offset | 4/4 | 4/4 [51, 100] | 0 | – | 2.56 / 2.72 | 1.34 [1.29–1.37] | 32.1 [31.6–32.6] |

### 同种子对比（每场景前 5 个种子 73x10–73x14；C 未运行的 2 个种子单独标出）

| scene | A 固定进刀 | B 力反馈 = SM | C GPT + 力反馈 = AG | 说明 |
|---|---|---|---|---|
| G_nominal | 5/5（过载 0） | 5/5 | 5/5 | |
| G_resist_low | 5/5（0） | 5/5 | 5/5 | |
| G_resist_high | 3/5（KNIFE_OVERLOAD 2：73212、73214） | 5/5 | 4/4（+1 not run：73214） | |
| G_offset | 5/5（0） | 5/5 | 4/4（+1 not run：73314） | |
| **all** | **18/20（过载 2）** | **20/20** | **18/18（过载 0；+2 not run）** | 只看 C 实际运行的 18 个种子：A 17/18（过载 1，73212）、B 18/18、C 18/18 |

- C 的技能执行与 B 相同（同一导纳进刀），18/18、0 次过载；高阻力场景平均接触力（每 trial 平均值的中位数）C 1.79 N、B 1.81 N、A 2.50 N（各自全部已运行 trial）。C 每个任务 7 次 GPT 调用；中位数：仿真时间 31.7 s、GPT 等待 11.8 s、任务时间 43.3 s。

## 5. 两两比较（Fisher 精确检验，仅作描述）

| suite | a | b | a k/n | b k/n | p |
|---|---|---|---|---|---|
| S1 | SM | DPstate | 29/29 | 22/29 | 0.0104 |
| S1 | SM | DPimage | 29/29 | 28/29 | 1 |
| S1 | AG | SM | 29/29 | 29/29 | 1 |
| S1 | AG | DPstate | 29/29 | 22/29 | 0.0104 |
| S1 | AG | DPimage | 29/29 | 28/29 | 1 |
| S2 | SM | DPstate | 37/40 | 12/40 | 7.97e-09 |
| S2 | SM | DPimage | 37/40 | 18/40 | 6.56e-06 |
| S2 | AG | SM | 37/40 | 37/40 | 1 |
| S2 | AG | DPstate | 37/40 | 12/40 | 7.97e-09 |
| S2 | AG | DPimage | 37/40 | 18/40 | 6.56e-06 |
| G/ALL | A | B | 33/40 | 39/40 | 0.0568 |
| G/ALL | C | B | 18/18 | 39/40 | 1 |
| G/G_nominal | A | B | 10/10 | 10/10 | 1 |
| G/G_nominal | C | B | 5/5 | 10/10 | 1 |
| G/G_resist_low | A | B | 10/10 | 10/10 | 1 |
| G/G_resist_low | C | B | 5/5 | 10/10 | 1 |
| G/G_resist_high | A | B | 3/10 | 9/10 | 0.0198 |
| G/G_resist_high | C | B | 4/4 | 9/10 | 1 |
| G/G_offset | A | B | 10/10 | 10/10 | 1 |
| G/G_offset | C | B | 4/4 | 10/10 | 1 |

## 6. GPT 开销（第 2 轮，正式 trial）

| cell | trials | calls/task | GPT wait s/task | wait share | tokens in/cached/out | cost USD | illegal | API_ERROR trials |
|---|---|---|---|---|---|---|---|---|
| G/C/ALL | 18 | 7 [7–7] | 11.8 [11.0–12.7] | 27% | 484031/386844/5657 | 1.642 | 0 | 0 |
| S1/AG/ALL | 29 | 7 [7–7] | 12.8 [12.1–13.5] | 28% | 838345/675022/9210 | 2.769 | 0 | 0 |
| S2/AG/ALL | 40 | 10 [7–10] | 18.2 [13.3–21.6] | 25% | 2175309/1833896/17352 | 6.116 | 0 | 0 |
| S3/AG/ALL | 30 | 13 [13–13] | 25.2 [23.5–27.7] | 25% | 2799302/2416435/18251 | 7.158 | 0 | 0 |

- 每任务中位数：GPT 调用 S1 7、S2 10、S3 13、C 7；估算花费 S1 $0.091、S2 $0.146、S3 $0.238、C $0.091（117 个正式 trial 合计 $17.68；加冻结检查 3 个 episode $0.98 = 第 2 轮总计 $18.67）。GPT 等待占任务时间约 25–28 %。0 次非法选择、0 个 API_ERROR trial。

## 7. DP 推理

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

## 8. 与第 1 轮的对照（不同种子，仅描述）

第 1 轮结果整体保留（SM/AG/G 被取代，见 `evidence/v3/formal/ROUND1_SUPERSEDED.md`）。两轮种子不同、每类 N = 5，下面的差异不作统计宣称。

| 方法 | S1 r1 → r2 | S2 r1 → r2 | S3 r1 → r2 |
|---|---|---|---|
| SM | 26/29 → 29/29 | 26/40 → 37/40 | 0/9 → 0/9 |
| AG（gpt-6-astra；r1 只计有效 trial） | 无有效 trial（API_ERROR 9）→ 29/29 | 9/13 → 37/40 | 11/20 → 22/30（I3 定义不同） |
| DP-state（同一 checkpoint） | 20/29 → 22/29 | 16/40 → 12/40 | 0/9 → 1/9 |
| DP-image（r2 重新选定 V2c） | 26/29 → 28/29 | 15/40 → 18/40 | 0/9 → 0/9 |
| 消融 A / B / C，全部场景 | A 6/10、B 8/10（G_resist_high）；C 5/6 有效 | A 33/40、B 39/40；C 18/18（每场景 ≤5 个种子） | |

SM 的 S2 分类（r1 → r2）：bump_after_cut 1/5 → 3/5，lateral_offset 4/5 → 5/5，lens_occlusion 5/5 → 5/5，push_occlusion_sync 5/5 → 5/5，shape_ood 2/5 → 4/5，slip_push_strong 4/5 → 5/5，slip_push_weak 3/5 → 5/5，stiffness_ood 2/5 → 5/5。

## 9. 结论（只写数据支持的）

1. **新指令（S3）是 AG 唯一占优的地方，而且优势很大**：AG 22/30（I1 7/10、I2 9/10、I3 6/10）；在 SM/DP 跑过的同 9 个种子上 AG 6/9，SM 0/9、两个 DP-image 0/9、DP-state 1/9（碰巧）。非 agentic 方法不读指令，这是能力差异，不是调参差异。AG 剩下的失败主要是第二刀位置超出 8 mm 容差（5/8），另有一次技能代码异常（IndexError）。
2. **在 S1/S2 上 AG 没有带来任何好处**：S1 29/29、S2 37/40，与 SM 完全相同；66/69 个种子技能序列与 SM 一样，失败在同样 3 个种子上。代价是每任务 7–10 次 GPT 调用、约 $0.09–0.15、任务时间多约 25–28 %（GPT 等待）。所以 S1/S2 的稳健性来自共享的技能层，而不是 GPT 规划。
3. **第 2 轮技能层（SM）在 S1、S2 上都很高**：S1 29/29、S2 37/40（8 类中 6 类 5/5）。SM 自己的 verify：S1 0 FP / 0 FN；S2 0 FP、8 FN（导致多切，32 次额外切割分布在 27 个 trial）。与第 1 轮（26/29、26/40）相比更高，但种子不同、N 小，只作描述。
4. **DP 在分布内接近 SM，在 S2 明显更差**：S1 DP-image 28/29、DP-state 22/29；S2 DP-state 12/40、DP-image 18/40、附加 DPimage_pert 21/40（SM、AG 37/40）。DP 的失败多数是 END_FLAG（策略自己结束但评估不合格），其余为 TIMEOUT。
5. **力反馈（消融 G）**：高阻力场景固定进刀 A 3/10（7 次 KNIFE_OVERLOAD），力反馈 B 9/10（0 次过载）；全部 40 个 A 33/40、B 39/40（Fisher p = 0.057，仅描述）。同 5 个种子上 A 18/20（过载 2）、B 20/20、C 18/18（0 次过载，2 个 not run (budget)）：C 与 B 用同一导纳进刀，结果相同，说明过载保护来自力反馈，GPT 调度既没有帮助也没有损害。
6. **同一个 DP-state checkpoint 在两轮之间 S2 从 16/40 变成 12/40**（只换种子），说明在每类 N = 5 的规模下种子波动有几个 trial 那么大；第 8 节的轮间差异只作描述。

## 10. 局限

- AG 只用一个模型（gpt-6-astra）、默认采样、每个种子跑一次，规划器自身的随机性未知；S3 每条指令 AG 10 个种子、SM/DP 只有 3 个，同种子对比只有 9 个。
- 消融 C 按预算规则只跑了每场景前 5 个种子中的 18 个（2 个 not run (budget)），N 小。
- 一次 AG 失败来自冻结技能代码的异常（`vision_probe` 空点集 IndexError，I3 72312）；方法已冻结，未修。
- 组织参数是合成的，未用真实鸡肉标定；结论只适用于本仿真。
- N 小（S2 每类 5、S3 每条指令 3（SM/DP）或 10（AG）、G 每场景 10 / C 每场景 ≤5），区间很宽；Fisher p 值无多重比较校正，只作描述。
- 方法在开发种子上针对第 1 轮失败做了优化（预注册 §2）；第 2 轮测试种子事先未被任何方法运行，但"第 1 轮失败 → 修改 → 第 2 轮更好"仍可能部分来自对这些失败类型的针对性调整。
- 判定依赖 oracle 断裂图真值；评估器版事后探测与 oracle 的一致率：SM/AG 97–100 %，DP 68–76 %（主要是假阴性），不用于判成功。
- 峰值力在 v2 步长收敛检查中未通过，小的峰值差异不作结论（消融 G 用过载中止次数与平均接触力）。
- DP 推理延迟受共享 GPU 影响（第 7 节），不代表方法速度。

## 11. 轮后补充：多模型 S3 对比（Post-Round-2 Add-On）

为直接回应第 10 节第一条局限（"AG 只用一个模型 `gpt-6-astra`"），我们在**完全冻结的同一第 2 轮 S3 全部 30 个种子**（`72110..72319`，`src/dualcut/v3/agentic.py` 与 `evidence/v4/formal/` 未作任何修改）上使用 `src/dualcut/v3/gemini_agentic.py` 与 `scripts/v4_gemini_compare.py` 补充评估了两个 Gemini 规划器档位。完整逐种子表、token 缓存统计与对比图见 [`evidence/v4/formal_extra/GEMINI_COMPARISON.md`](formal_extra/GEMINI_COMPARISON.md) 与 [`s3_3tier_comparison.png`](formal_extra/s3_3tier_comparison.png)。

| 模型 / 方法 | S3 合计成功 | Wilson 95% CI | I1 (3段) | I2 (1/3) | I3 (修薄+中分) | 非法选择 | 思考 token | 估算总花费 | 单次成本 |
|---|---|---|---|---|---|---|---|---|---|
| `SM` / `DP-state` / `DP-image`（matched-9 阴性对照） | `0/9` / `1/9` / `0/9` | – | – | – | – | 0 | 0 | $0 (本地) | $0 |
| `gemini-3.5-flash-lite`（无思考 `none`） | **19/30** (63%) | [46%, 78%] | 9/10 | **10/10** | 0/10 | 16 *(已拦截重选)* | 0 | **$0.3877** | $0.0129 |
| `gemini-4-hydrogen`（中等思考 `medium`） | **24/30** (80%) | [63%, 90%] | **9/10** | 9/10 | **6/10** | **0** | 26,570 | **$2.4758** | $0.0825 |
| `gpt-6-astra`（第 2 轮冻结基线 `AG`） | **22/30** (73%) | [56%, 86%] | 7/10 | 9/10 | **6/10** | **0** | 0 | $7.1577 | $0.2386 |

- **`gemini-3.5-flash-lite`**：显式分数指令（`I1+I2`）达 19/20、花费仅约 GPT-6-Astra 的 1/18.5，但在需要结合几何厚度判断薄端再规划第二刀中点（`0.75 → ~0.38`）的 `I3` 上为 0/10（9 次在厚端 `0.25` 对刀碰撞，1 次对第二刀误用 `cut_position=null`）。
- **`gemini-4-hydrogen`（`medium`）**：零非法选择、零运行时异常，在全部 30 个种子上取得最高总成功率 **24/30（80%）**，花费仅为 `gpt-6-astra` 的约 1/2.9（`$2.48` vs `$7.16`）。
