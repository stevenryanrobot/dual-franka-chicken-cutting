# PREREGISTRATION v3 — agentic (GPT) vs fixed state machine vs Diffusion Policy

提交时间：2026-12-06 01:34 EST；方法冻结提交：2c5e213（cut_w1 `W1_METHOD_FROZEN`）；本文件提交后打 tag `v3-prereg-r1`。正式运行一律在该 tag 的独立 worktree 中进行。
本文件由管家合并：§0–§8 管家；附录 A = cut_w1 章节（S2/S3/强推/AG/runner）；附录 B = cut_w4 章节（消融 G）；附录 C = cut_w2 DP 选择规则（训练前已提交 4820ee1）。若正文与附录冲突，以正文 §1b（种子轮次）、§3a（指令原文、I1 有效块阈值修正）为准。

> 本文件提交后不改。之后任何偏离（代码 bug 修复后重跑、trial 无法运行等）只追加到 `evidence/v3/DEVIATIONS.md`，并说明原因与影响；被取代的结果保留在 `formal_superseded_*`。

## 0. 研究问题
agentic 方法（大模型只在技能边界选技能 + 参数，连续力控在本地闭环，故障恢复）比固定状态机（SM）、比端到端 Diffusion Policy（DP-state / DP-image）好在哪里、差在哪里。结论由数据决定，不预设；agentic 输了照实写。

## 1. 方法（同一仿真、同一技能库/IK/伺服/看门狗；看门狗触发 = 失败）
- **SM**：`RulePlanner` 固定转移（含 recover，verify 未分离 → 沿原线最多重切 2 次 → release）。不读指令。
- **AG**：`GPTPlannerV3`，真实 OpenAI Responses API，模型 `gpt-6-astra`（用户 12-05 深夜追加 2 指定；预览用的 gpt-6.2-sol 结果不混入），工具 `execute_skill{skill, cut_position, reason}`（strict）。观测 = 结构化感知/力/技能结果 + 自然语言指令，无仿真真值。API 错误：最多 3 次尝试（指数退避），仍失败 → trial 失败，原因 API_ERROR，单独统计。非法选择：拒绝不执行、返回给模型重选并计数，单回合 > 3 次 → 失败（ILLEGAL_CHOICES）。预算：v3 全部 GPT 请求上限 4000（账本 `data_v3/gpt_ledger.jsonl`，含重试/冒烟/开发），≥3000 提醒，到上限停止，剩余 trial 记 BUDGET_EXHAUSTED。
- **DP-state / DP-image**：CNN Diffusion Policy（Chi et al.），配置与 checkpoint 按附录 C 的规则只用验证种子选定；选定结果在正式 DP 运行前记录于 `evidence/v3/dp/SELECTED.md`（数据选择记录）。。
- 任务时间：SM/DP = 仿真时间；AG = 仿真时间 + GPT 等待（仿真在技能边界暂停），另报 GPT 延迟占比。

## 1b. 方法定稿与测试种子轮次（任务书「深夜追加 2」）
- 本预注册之前，AG（提示词、状态摘要、参数接口、恢复策略、感知/控制）只在开发种子 40000–49999 上迭代优化；每轮改动与前后对比记录在 `workers/v3/full/cut_w1_STATUS.md`。方法冻结提交 = 2c5e213（2026-12-06 01:33；开发轮次见 cut_w1 STATUS「Dev optimisation log」及附录 A §3.6）；DP 只按验证种子选择（§6）。
- 正式测试种子按"轮次"组织：第 k 轮（k=1,2,…）只在方法再次冻结并追加本节记录后才能启用。若第 1 轮正式结果出来后又改了方法，第 1 轮结果整体标 superseded（保留不删），用第 2 轮种子重跑，论文报告最终轮并说明迭代过几轮。
- 种子公式（k 从 1 开始）：S1 = 70000+100(k−1)+i（i=0..29）；S2 类 c = 71000+100c+10(k−1)+i（i=0..4）；S3 指令 j = 72000+100j+10(k−1)+i（i=0..9）；G 场景 g = 73000+100g+10(k−1)+i（i=0..9）。

## 2. 代码版本
正式 trial 只能在干净提交上运行（runner 拒绝 `+dirty`），每个 result.json 记录 `git_commit`。本预注册提交时的代码版本 = 本文件所在提交。

## 3. 场景与种子（正式种子 70000–79999，此前未被任何方法运行）
- **S1 正常（分布内）**：`train_overrides(seed)`，§1b 第 k 轮的种子（第 1 轮 = 70000–70029）；每方法 30 次。
- **S2 扰动/分布外**：8 类 × 5（定义、触发时间、组合类 C1/C2 的设计理由见附录 A §1；强推标定见附录 A §2） = 每方法 40 次；类 c（按下表顺序 c=0..7）用 §1b 第 k 轮的种子，`s2_overrides(kind, seed)`。
- **S3 新指令**：三条指令 I1/I2/I3（附录 A §3.2；正式 goal 为 §3a 的英文原文）；指令 j（j=1..）用 §1b 第 k 轮的种子；AG 10 次（全部 10 个种子），SM / DP-state / DP-image 各 3 次（前 3 个种子）。SM/DP 不改代码不重训；做不到记 0，列入能力覆盖表，不和成功率混算均值。
- 所有方法在同一 (suite, kind/指令, seed) 上面对完全相同的场景。

## 3a. 正式自然语言指令（英文原文，管家 21:42 决定；中文原意见附录 A §3.2）
正式运行使用**冻结代码中的中文指令原文**（`dualcut.v3.agentic.GOAL_HALVES`、`dualcut.v3.scenarios.S3_INSTRUCTIONS`），即开发种子上用 gpt-6-astra 验证过的版本。
管家在 21:42 曾决定改用英文指令，但 cut_w1 的冻结与开发验证都是在中文指令上完成的；冻结后再改语言需要重新验证，07:00 截止前没有时间，所以撤回该决定（DECISION 01:38）。论文/PPT 中给出英文翻译并注明 translated；GPT 的理由原文为中文，引用时附英文翻译并注明。

| id | 指令原文（给规划器的 goal） | English translation (for the paper) |
|---|---|---|
| halves (S1/S2/G) | 把鸡胸横着切成两半 | Cut the chicken breast crosswise into two halves. |
| I1_three_pieces | 把鸡胸切成三段（两刀） | Cut the chicken breast into three pieces (two cuts). |
| I2_cut_at_third | 在离左端 1/3 处切一刀 | Make one cut one third of the way from the left end. |
| I3_trim_tip_then_halve | 先把薄的那头修掉（切掉尖端约 1/5），再从中间切开 | First trim off the thin end (about one fifth), then cut the rest in half through the middle. |

**I1 有效块阈值（预注册前修正，任何正式 trial 之前）**：cut_w1 在开发种子 40300–40315（三种训练网格）上发现，严格切在长度 2/3 处时右侧三分之一只有 12.1–12.5 % 质量（锥形薄端），在原定 15 % 有效块阈值下任何方法都不可能成功（同时会被算作"额外肉条"）。修正：I1 的有效块阈值改为 5 %（与 I3 用 3 % 的理由相同：低于预期最小块并留余量）；目标切线（1/3、2/3 长度）和 8 mm 位置容差**不变**。代码 `evaluator.TASKS['I1_three_pieces']['piece_min']=0.05`，随本文件同一提交。

## 3b. 已知问题（预注册前已知，照实报告）
- 渲染与轨迹：开/关 overview 视频会得到两条不同（各自确定）的轨迹（MeatRenderer 切口网格依赖渲染历史，影响之后的感知图像）。正式运行所有方法一律开 overview 10 Hz。
- 共享核心改动：强推用位移受限的 `Simulation.hand_push`（`Config.dist_push_distance`，默认 0 = 旧行为逐位不变）；新增 Config 字段使所有 config_sha256 与预览不同（预期）。
- 评估器版 vision_probe 的开发验证：TP5 FN2 FP0 TN9（种子 46000–46015），假阴性来自 v2 切缝判据（2.5 mm）的保守性；AG/SM 自己 verify 时已把半块拖开，DP 没有——一致率按方法分开报告。
- 步长收敛峰值项未通过（0.25↔0.125 ms 21.6% > 15%）：不以峰值力的小差异下结论。
- 机器负载：同机有别的项目进程，墙钟时间不作为方法指标（只报仿真时间与 GPT 等待）。

## 4. 成功判据（统一评估器 `dualcut.v3.evaluator`，方法结束后判定）
- oracle_graph：未断连接图连通分量；有效块 = 质量占比 ≥ piece_min（halves/I2：15%；I1：5%（§3a 修正）；I3：3%）；额外肉条 = [1%, piece_min) 的分量。
- 切线位置误差：断裂连接中点在静止局部坐标沿长轴的中位位置 vs 目标线（最近目标归簇），阈值 8 mm（v2 标准）。
- **成功** = 有效块数 == 目标块数 且 额外肉条 == 0 且 每刀误差 ≤ 8 mm，且方法本身没有因看门狗/API/预算/超时失败。
  （AG/SM 方法自己 release 时未 verify → 记录 `RELEASED_UNVERIFIED`；即使 oracle 已分离也计失败。DP 没有 verify，以结束标志或超时结束后直接评估。）
- **vision_probe（评估器版，S1/S2）**：方法结束后由评估器重新压持并跑同一探测（阈值不改），报告与 oracle 两半分离的一致率和混淆矩阵；UNDETERMINED 单列。它不参与成功判定。

## 5. 指标与分析
- 每 suite × 方法（S2 再按类、S3 按指令）：成功率 + Wilson 95% 区间；切线误差；峰值刀力（100 Hz 记录）；压持力均值/波动（接触期间）；完成时间；恢复次数；失败/ABORT 原因分布；额外肉条数。
- 语言：正式实验的自然语言指令为中文原文（§3a），论文给英文翻译。
- AG：每任务 GPT 调用数、总延迟及占比、token（输入/缓存/输出）、估算费用（官方价表）、非法选择数、API_ERROR 数。DP：推理频率、延迟均值/p95。
- 主要比较（描述性，n 小，不做多重比较校正的显著性宣称）：S2 合计与各类 AG vs SM、AG vs DP；S3 能力覆盖表；S1 作为"正常场景无差别"的对照。两两成功率差报告 Fisher 精确检验双侧 p 作为参考。
- 所有 trial 都报告，不删失败；不重跑挑结果。

## 6. DP checkpoint / 变体选择规则
见附录 C（原文照抄）。

## 7. 回合上限
S1/S2：`max_episode_time=120 s`、`max_agent_steps=24`（与预览相同）。S3：`max_agent_steps=48`、`max_episode_time=240 s`（附录 A §3.3），所有方法相同。。

## 7b. 消融 G（控制层：力反馈有没有用）
见附录 B：A 固定进刀 2.922 mm/s（开发种子 44000–44009 标定）/ B 力反馈导纳 = SM / C gpt-6-astra + 力反馈 = AG；场景 G_nominal、G_resist_low（fl_k 20, Gc 10）、G_resist_high（fl_k 30, Gc 22）、G_offset（= S2 lateral_offset）；第 1 轮种子 73000+100g+i（i=0..9）；每格 N=10，三组同种子配对。
注意：步长收敛检查的峰值力一项未通过（0.25↔0.125 ms 峰值差 21.6% > 15%），因此不以峰值力的小差异作结论；结论基于成功率、超载 ABORT 次数、平均刀力、完成时间。

## 7c. 时间取舍与批次（用户硬性时间：07:00 EST 第一版交付；本节在任何正式 trial 之前写定）
- 优先级：① SM 与 AG 的 S3、S2、S1 以及消融 G；② DP-state、DP-image（训练/选择完成后才开始）。
- 每个 job 内部按"轮转"顺序执行：对该 job 的所有格子（类/指令/场景），先跑每格第 1 个种子，再每格第 2 个种子……（种子顺序 = 本文件列出的顺序）。因此任何时刻停止，各格完成的 N 只差 ≤1，且完成哪些 trial 只由预先定好的顺序决定，与结果无关。
- 报告：每格写实际完成的 N 与 Wilson 95% 区间；没跑完的标 "in progress"。07:00 之后继续跑完全部预注册 trial，出更新版本。

## 8. 运行与续跑
每个 suite×方法一个可续跑 job；已有 result.json 的 trial 跳过；中断的 trial（只有 `.tmp`）删除后从头重跑——这不是"重跑挑结果"，因为中断的 trial 没有结果。所有续跑写进 job 日志。


---
# 附录 A — cut_w1 章节（原文）

# PREREGISTRATION — cut_w1 sections (S2 classes, strong push calibration, S3 instructions, AG parameters, runner)

Draft by cut_w1 for the 管家 to merge. Code references are to the commit that carries this file.
Everything below was fixed **before any method was run on a disturbed/S3 scene of the formal seed ranges**; the only
method runs used for design were development-seed checks that the scenes do what they say (listed in §2.3 / §3.6).

---------------------------------------------------------------------------------------------------------------
## 1. S2 — 8 classes × 5 trials per method (`dualcut.v3.scenarios.s2_overrides(kind, seed)`)

Base scene of every S2 trial = the in-distribution scene of the same seed (`train_overrides(seed)`: mesh ∈
{fillet_v1, s1, s2}, scale x/y/z ∈ U[0.95,1.15], position ±10 mm, yaw ±0.15 rad, friction U[0.6,1.0], fl_k U[20,30],
knife_contact_always=1) plus the class's perturbation. All random draws are deterministic in the seed
(`np.random.default_rng([seed, 2])`, draws in the order written). **Every disturbance is triggered by simulation
time**, never by a method's state, so it applies identically to SM, AG, DP-state and DP-image. The weak push is a
constant force of `dist_push_force` N in world +y, split equally over all meat nodes, for `dist_push_duration` s. The
strong push is a displacement-bounded "hand" push (`dist_push_distance` > 0, `Simulation.hand_push`): a PD controller
on the meat's node mean follows a minimum-jerk profile of `dist_push_distance` in +y over `dist_push_duration`, total
force capped at `dist_push_force`, distributed in proportion to node mass, nothing afterwards (§2 explains why a
constant force could not be used). The lens
occlusion makes an opaque occluder appear in front of the perception camera (`top`) for the window.
Seeds: class k (order of the table, k = 0..7) uses 71000+100k … 71000+100k+4.

| k | class | perturbation (exact) | trigger | why it is in S2 |
|---|---|---|---|---|
| 0 | `slip_push_weak` | push 2.5 N for 0.2 s (identical to the preview `slip_push`) | t0 ~ U[13,17] s (first cut in progress for every seed: cut starts 10.4–10.6 s, shortest nominal cut 11.2 s) | preview showed it stays under the 12 mm slip gate but presses the kerf shut → verify false negatives → repeated re-cuts (user asked to keep and report it) |
| 1 | `slip_push_strong` | hand push 30 mm / 0.3 s, cap 8 N (calibrated, §2: peak slip median 19 mm, 13.6–27.7 mm) | t0 ~ U[13,17] s (same draw as k=0) | slip clearly above the 12 mm TISSUE_SLIP gate → exercises `recover` (user decision 2) |
| 2 | `lens_occlusion` | occluder for U[2.5,6] s | t0 ~ U[13,16] s | perception loss during the cut |
| 3 | `lateral_offset` | meat centre y = ±U[25,35] mm (sign random; training only ±10 mm) | from the start | out-of-distribution placement |
| 4 | `shape_ood` | unseen mesh `fillet_s3`, uniform scale U[1.2,1.3] (training ≤1.15) | from the start | out-of-distribution shape/size |
| 5 | `stiffness_ood` | fl_k U[10,12.5] (training 20–30) | from the start | out-of-distribution material |
| 6 | `push_occlusion_sync` (C1) | strong push (as k=1) **and** occluder for U[8,10] s, both starting at t0 | t0 ~ U[13,17] s | combination 1, below |
| 7 | `bump_after_cut` (C2) | strong push (as k=1) | t0 ~ U[26,32] s | combination 2, below |

(The preview-era names `slip_push` and `slip_plus_occlusion` keep their old definitions for compatibility; they are not
formal S2 classes.)

### 1.1 Combination classes — motivation, and what the fixed state machine does not cover
The SM's fixed transitions (`RulePlanner`): PAUSED → `recover` if offered else `abort`; verify NOT separated →
`observe` + re-cut **along the executed line** (at most 2 extra passes) → `release`; otherwise the linear sequence
observe→stabilize→align→cut→retract→verify→release. The planners (SM, AG) choose among the same allowed skills; DP
has no skills. The combination classes were chosen from situations where those rules prescribe one fixed reaction
although a different legal reaction exists; they are **not** built to make SM or DP fail: each uses the same physics,
the same calibrated push, durations that the shared `recover` skill can survive (see C1), and the outcome for every
method was unknown when they were fixed.

**C1 `push_occlusion_sync` — "someone reaches across the board".** The person's arm blocks the camera and knocks the
meat at the same moment, during the first cut; the camera stays blocked for 8–10 s. Realistic: in a shared kitchen
line the most common cause of a sudden occlusion is a hand/arm in the camera's view, often touching the product.
- What happens in the skill library (same for SM/AG): the cut loop's next 10 Hz camera check fails → OBSERVATION_UNCERTAIN
  (the slip itself is not observed: the camera is blind) → PAUSED, `recover` offered. `recover` withdraws the knife and
  clears the pad (~7 s of motion) and then re-observes with up to 6 × 1 s of patience, so an 8–10 s occlusion ends
  within its patience (chosen so that the shared skill can survive it, not so that it fails).
- Not covered by the fixed rules: the meat now carries a partial kerf from the interrupted first stroke **and** has
  been displaced ~14–28 mm (§2) while unobserved. SM's rule always continues with `align` on the freshly estimated default
  line; it has no notion of "a partial kerf already exists — continue it / check where it is" (the re-observed line
  may or may not coincide with the existing kerf). A planner reading the perception summary (visible gaps, geometry)
  and the skill results can choose differently (e.g. re-observe once more, or align with `cut_position` to the
  existing kerf, or accept the default line). Whether this helps is the question; it may equally hurt.

**C2 `bump_after_cut` — "the board is knocked late in the task (after the stroke / during the check)".** Same
calibrated push, but late: t0 ~ U[26,32] s. In the nominal SM timeline of 41 development demos (seeds 20000+,
cut_w2's recordings, no disturbance) the first stroke ends at 21.6–40.6 s (median 25.3 s) and the first verification
ends 27.8–58 s; for t0 ~ U[26,32] the push lands after the stroke and before the end of the first verification in
~62 % of scenes, during the stroke in ~14 % (then it acts like `slip_push_strong`), and after the first verification
in the rest (often after the task already ended). The phase actually hit is reported per trial (from the timeline).
- Realistic: an inspection/drag probe is a slow phase in which a person or a neighbouring machine bumps the board.
- Not covered by the fixed rules: if the halves are already separated, a bump during/just before the drag probe moves
  the free half, the probe can report NOT separated, and SM's only reaction is to re-cut **along the executed line**
  — which, after the meat moved, is no longer where the kerf is (risk of cutting a parallel strip, or cutting air).
  Legal alternatives exist that the fixed table never takes: `verify` again (RETRACTED allows it), or `observe` and
  re-align on the visible gap with `cut_position`. Conversely a planner may wrongly accept a disturbed probe; both are
  reported.

Smoke checks (development seeds only, SM, 1–2 per class): see §1.2 — they only confirm that the disturbance happens
and nothing crashes; the design was not changed after them.

### 1.2 Development smoke checks of the S2 classes
`evidence/v3/calibration/s2_smoke/` (SM, seeds 40600–40607 one per class, plus 40616/40617 for C1/C2; definitions
fixed before the runs and unchanged after). Every disturbance fired at its drawn time and every episode ran to the end.

| class | seed | SM success | faults → recoveries | note |
|---|---|---|---|---|
| slip_push_weak | 40600 | yes | TISSUE_SLIP ×2 → 2 | |
| slip_push_strong | 40601 | yes | LATERAL_DEVIATION → 1 | |
| lens_occlusion | 40602 | yes | OBSERVATION_UNCERTAIN → 1 | |
| lateral_offset | 40603 | yes | – | |
| shape_ood | 40604 | yes | TISSUE_SLIP ×2 → 2 | |
| stiffness_ood | 40605 | no (RELEASED_UNVERIFIED) | – | kerf never ≥ 2.5 mm in 3 passes, 1 extra strip |
| C1 push_occlusion_sync | 40606, 40616 | yes, yes | OBSERVATION_UNCERTAIN → 1 each | recover re-observed until the occlusion ended, then re-aligned on the moved meat |
| C2 bump_after_cut | 40607, 40617 | no, no (RELEASED_UNVERIFIED) | – | push at 29.3 / 27.0 s, during the first verify: the pushed free half "followed" the drag 53–56 mm → "not separated" → re-cuts along the executed line, later probes kerf 0.3 mm |

These are single development runs, not estimates of anything.

---------------------------------------------------------------------------------------------------------------
## 2. Strong push calibration (`scripts/v3_calib_strong_push.py`, `evidence/v3/calibration/strong_push/`)
Development seeds only; the 12 mm TISSUE_SLIP gate unchanged. Slip = simulator-truth displacement of the meat's node
mean in +y within 1.5 s of t0 (a scene property, never a method input). Full note: `strong_push/README.md`.
- Constant-force pulses (3–10 N, 0.2–0.4 s; `grid_superseded_*`) are bimodal: with the pad in contact the meat slips
  10–33 mm, when the pad loses contact only board friction (~1–1.5 N) resists and the meat is flung 0.07–3.7 m off
  the board (already at 3 N / 0.2 s on 2/3 seeds). No constant force gives a controlled 15–25 mm slip on the board.
- Hand-push grid (seeds 40200–40209, 0.3 s, cap 8 N): commanded 20 / 25 / 30 mm → peak slip median 12.1 / 15.8 /
  19.7 mm, in 15–25 mm 2 / 6 / 8 of 10, all on the board and observable. **Chosen: 30 mm / 0.3 s / 8 N.**
- Confirmation with full SM episodes, seeds 40200–40219: peak slip min 13.6, median 19.3, max 27.7 mm; > 12 mm 20/20;
  in 15–25 mm 12/20 (slip is larger for an earlier push, i.e. a shallower knife). A fault was raised within 0.3 s of
  the push on 18/20 (TISSUE_SLIP 6, LATERAL_DEVIATION 12 — the knife sits in the kerf and the meat moves under it); on
  the two latest pushes (t0 16.4/16.5 s, 14.9/13.7 mm) no fault fired and the cut continued. SM ran `recover` on
  19/20 and succeeded on 16/20 (reported only to show the scene works; not used to choose parameters).
- `slip_push_weak` keeps the preview `slip_push` (2.5 N / 0.2 s) unchanged.

---------------------------------------------------------------------------------------------------------------
## 3. S3 — new instructions (natural language only; same code for every method)

### 3.1 Parameterised interface (available to every method; `dualcut.skills`)
- `align(cut_position)`: `cut_position = null` → the default line (across the long axis through the middle of the
  visible meat, unchanged v2 behaviour, bit-identical: §3.5). `cut_position = f ∈ [0,1]` → a line across the
  **observed** long axis at fraction f of the observed length, measured from the left end (world −y, left-arm side,
  the thick end in every training mesh), using the RGB-D points of the last `observe` (robust extreme points along the
  long axis; chord-centred across the meat like the default). Development check against truth on seeds 40100–40105:
  observed length within 2 mm of the rest length, line position error 0.1–1.1 mm for f ∈ {1/3, 2/3, 0.8}.
- The support pad is re-placed next to the requested line automatically (on the left-arm side whenever ≥ 45 mm of the
  crossed piece is left of the line — true for all S3 lines; placing it on the right makes the left arm reach across
  the cut line and the knife path collides with it, found on development seed 40300). Its distance from the line is
  clip(left piece length / 2, 30 mm, 40 mm) (40 mm = the default; on a ~53 mm piece 40 mm hung over the end, the pad
  slid instead of dragging and the cut error was 7–9.5 mm). Before the pad moves, the knife is lifted and parked on
  its own (+y) side so the arms do not cross (development seed 40300, second line of I1).
- On a parameterised line the cut loop's slip / lateral-deviation check (same 12 mm gate) tracks the visible meat on
  the side of the **larger** piece crossed by the line instead of the whole visible meat (the small piece being cut
  off moves freely: tip trim on seed 40300 raised TISSUE_SLIP twice with whole-meat tracking). The default line keeps
  the v2 whole-meat tracking.
- Several cuts: after a cut is verified separated (state VERIFIED), `observe` starts the next cut (new line); that cut
  must be verified again before `release` counts as complete. After a NOT-separated verify, `observe` starts a re-cut
  pass on the executed line (as before); `align` with null or a position within 0.05 of the executed one follows the
  executed line exactly.
- `verify` / `vision_probe`: unchanged rule (drag + kerf thresholds), mirrored automatically if the pad is on the
  right; the free side is everything beyond 8 mm of the line on the non-pad side. For the small tip piece of I3 the
  probe may be unreliable; this is recorded, not tuned. Success is decided by the oracle evaluator only.
- Planner observation gains camera-derived geometry (`meat_geometry`: long-axis end points, length, top-surface
  thickness near each end, visible gaps along the axis as fractions) and `cut_plan` (cut number, cuts verified,
  current cut_position, pad side). These are perception quantities, not simulator truth.
- GPT tool: `execute_skill{skill: enum, cut_position: number|null, reason: string}`, strict schema; `cut_position`
  non-null for any skill other than align, or outside [0,1], is an illegal choice (rejected, counted, returned to the
  model to choose again).
- SM (`RulePlanner`) is unchanged: it never reads the instruction and always uses the default line, so it cuts the
  meat in half; the evaluator judges it against the instruction. DP is not retrained (cut_w2).

### 3.2 Instructions (goal text given verbatim; targets in `dualcut.v3.evaluator.TASKS`)
| id | instruction (verbatim) | target cut lines (fraction of the rest long-axis extent from the left/−y end) | pieces | valid piece | why |
|---|---|---|---|---|---|
| I1_three_pieces | 把鸡胸切成三段（两刀） | 1/3 and 2/3 | 3 | ≥ 15 % mass | needs two cuts and a non-default line; SM's rules have exactly one line (through the middle) and stop after one verified cut |
| I2_cut_at_third | 在离左端 1/3 处切一刀 | 1/3 | 2 | ≥ 15 % | one cut, but at a position given only in language; SM always cuts the middle (error ≈ L/6 ≫ 8 mm) |
| I3_trim_tip_then_halve | 先把薄的那头修掉（切掉尖端约 1/5），再从中间切开 | 0.8, then the plan centroid (local y = 0) | 3 | ≥ 3 % (tip) | requires deciding which end is thin from perception (thickness at both ends is in `meat_geometry`), an ordered two-cut plan, and a small-piece trim; SM covers none of it |

Success = valid pieces == target, no extra strips (components in [1 %, valid-piece threshold)), every cut within 8 mm of
its target (nearest-target clustering), and the method ended with its own verified release (no watchdog/API/budget/
timeout failure). "Left" is defined for the planner in the tool instructions (world −y end); the instructions never
mention coordinates.

Capability table for SM/DP: they run unchanged; a failure is recorded as 0 with the note "需改规则 / 需重录演示".

### 3.3 Episode limits
S3, every method: `max_agent_steps = 48`, `max_episode_time = 240 s` (S1/S2: 24 / 120 s). Reason: two cuts with up to
two re-cut passes each + a recovery need up to ~2 × 13 skills and ~2 × 90 s of simulated time
(development: one nominal cut ≈ 30 s sim, a slip-recover cut ≈ 80 s).

### 3.4 Seeds
Instruction j (I1, I2, I3 → j = 1, 2, 3) uses seeds 72000+100j … +9: AG all 10, SM/DP-state/DP-image the first 3.

### 3.5 Default path unchanged
`scripts/v3_calib_default_check.py --video`: SM on the preview scene train_overrides(40100) with the extended skill
library reproduces `evidence/v3/preview/SM_P1_normal/timeseries.csv` byte for byte (sha256 6174aac5…). Note: video on
vs off gives two different (each deterministic) trajectories, because the meat renderer rebuilds its cut mesh
path-dependently and the extra overview renders change later perception images; formal runs always record video.

### 3.6 Development runs of the interface (dev seed 40300; superseded runs kept in `evidence/v3/dev/superseded_*`)
Each change below was made because of a development run; before/after are in the superseded folders' READMEs.
| change | development evidence |
|---|---|
| pad on the left-arm side unless < 45 mm of the crossed piece is left of the line | align(1/3) with the pad on the right: PLAN_FAILED (left arm vs knife) |
| pad distance clip(len/2, 30, 40 mm) | 40 mm and 38 mm on a ~53 mm piece: verify false negative (kerf 0.3 mm), cut error 7–9.5 mm; 30 mm: verified, 1.3 mm |
| knife parked on its own side before the pad moves | I1 second line: PLAN_FAILED (knife crossed the left arm's wrist) |
| tracking ignores a small (< 25 %) cut-off piece; surface height kept if the line band is hidden | I3 tip cut: TISSUE_SLIP twice with whole-meat tracking (AG recovered once, then aborted); tracking only the pad side: hidden by the pad; tracking only the larger side: 1/3 cuts accurate but kerf 0.8 mm → verify false negative |
AG (`gpt-6.2-sol`, before the model change) on I2: `observe, stabilize, align(0.333), cut, retract, verify, release`,
success, cut error 1.3 mm, 7 calls, 0 illegal choices. AG on I3 chose align(0.800) for the thin right end from
`meat_geometry` thickness (before the tracking change: slip, recover, slip, abort). SM on I1/I2/I3: cuts the middle
(I2 error 15 mm; I1/I3 2 of 3 pieces) as expected. Development with `gpt-6-astra` continues until the method freeze
(`W1_METHOD_FROZEN`), results in cut_w1 STATUS.

---------------------------------------------------------------------------------------------------------------
## 4. AG formal parameters
- Model **`gpt-6-astra`** (user, 12-05 late addition 2; the runner refuses any other `OPENAI_MODEL` for formal AG
  trials; preview / early development runs with `gpt-6.2-sol` are not mixed in), OpenAI Responses API; no temperature / reasoning parameters are sent (API
  defaults); `tool_choice` forced to `execute_skill`, `parallel_tool_calls=false`, one conversation per episode
  chained by `previous_response_id`. Instructions text and tool schema are stored (with sha256) in every
  `gpt_trace.json`.
- Retries: client retries off; our own 3 attempts per request with 1 s / 2 s back-off on connection, timeout, 429 and
  5xx errors; still failing → trial failed, `API_ERROR`, counted separately; never re-run to pick results.
- Illegal choices: rejected, not executed, returned to the model; > 3 in an episode → `ILLEGAL_CHOICES` (failure).
- Budget: global ledger `data_v3/gpt_ledger.jsonl` (every attempt, incl. retries/dev/smoke/model comparison); ≥ 3000
  → BUDGET_WARN in STATUS; ≥ 4000 → requests refused (`BUDGET_EXHAUSTED`), the runner stops launching AG trials.
  Expected use: S3 30 trials × ~15–30 calls + S2 40 × ~8–20 + S1 30 × 7 ≈ 1.2–2.0 k.
- Price for the cost estimate: official pages developers.openai.com/api/docs/pricing and /models/gpt-6-astra
  (gpt-6-astra standard tier: input $10.00/M, cached input $1.00/M, output $50.00/M; read 2026-12-05; cache writes
  $12.50/M are not reported separately in usage and not included). Token counts are always reported.
- Task time = simulated time + GPT waiting time (simulation paused at skill boundaries); GPT latency share reported.
- gpt-5.5 small comparison (not in the main tables): S3 I1 and S2 `push_occlusion_sync`, 3 trials each on the first
  3 formal seeds of that cell, `evidence/v3/formal_extra/gpt55/`.

## 5. Runner (`scripts/v3_formal_skill.py`) — skip / resume rules
- `--suite S1|S2|S3 --method SM|AG --round k [--kinds …] --workers N` (≤ 12 simulation processes for cut_w1 in total);
  trial list from `dualcut.v3.scenarios.formal_trials(suite, method, k)` = the §1b seed formulas of round k
  (round 1: S1 70000–70029, S2 class c 71000+100c … +4, S3 instruction j 72000+100j … +9; SM/DP: first 3).
- Rotation: within a job, trials are ordered by seed index first, then class / instruction, so every cell gets its
  first seeds before any cell gets later ones (an early stop leaves balanced N).
- Refuses to run unless PREREGISTRATION.md is committed and the tracked tree is clean; each result records
  `git_commit` (no `+dirty`).
- Idempotent: a trial with `result.json` is skipped. A trial is written to `<trial>.tmp/` and renamed when complete;
  a leftover `.tmp` (interrupted by a crash/reboot, no result) is deleted and the trial is run from the start — this
  is not result picking, an interrupted trial has no result.
- Per trial: `posthoc.capture_pre` before the method acts, oracle evaluation saved, then `posthoc.probe_after`
  (S1/S2; S3 → SKIPPED by the API). Stored: result.json, timeseries.csv.gz, frames.json, gpt_trace.json (AG),
  config.json, console.txt; overview.mp4 in `data_v3/formal_videos/<same path>/` with its sha256 in result.json.
- Launch through `v3_jobs/launch.sh`, one job per suite × method (`w1_<suite>_<method>`); after a reboot
  `v3_resume.sh` restarts unfinished jobs, which continue from the first trial without result.
- Order: S3 (AG, SM) and S2 (AG, SM) first, S1 after.


---
# 附录 B — cut_w4 章节（原文，型号已更正）

# PREREGISTRATION v3 — 消融 G 章节草稿（cut_w4，2026-12-05）

> 供管家并入 `evidence/v3/PREREGISTRATION.md`。代码：`src/dualcut/v3/ablation.py`、`scripts/v3_ablation_run.py`、`scripts/v3_ablation_calib.py`、`tests/test_v3_ablation.py`。

## G.0 研究问题
控制层消融：切割技能里的力反馈（右臂进刀导纳）有没有用？以及在同样力反馈下，GPT 技能调度相对固定规则流程有没有差别。结论只基于成功率、超载 ABORT 次数、平均刀力、完成时间；**峰值力不作为结论依据**（见 G.5）。

## G.1 组定义（同一仿真、同一技能库 / IK / 伺服 / 看门狗、同一 RGB-D 感知、同一评估器）
| 组 | 上层 | 切割技能进刀（右臂 z 参考） | 实现 |
|---|---|---|---|
| A | `RulePlanner`（与 SM 相同的固定流程，含 recover / 重切 / release 规则） | **固定速度** v_fix = 0.002922 m/s（标定见 G.2）：不读腕力，不回退；从当前参考速度以 0.1 m/s² 的加速度限制（与导纳相同）趋近 v_fix；整段切割行程（含刀接触前的空中接近段）都用 v_fix | `ablation.FixedFeedExecutor`：SkillExecutor 子类，只把 `self.feed` 换成 `ConstantFeed(v_fix)`；`controller` 仍为 'force'，所以 `do_cut` 的其余代码路径（视觉跟线、锯切、横向偏差、看门狗、2 s 触底停留、30 s 超时）完全相同 |
| B | `RulePlanner` | 力反馈导纳（目标 2.0 N、增益 0.004 (m/s)/N、上限 8 mm/s、回退上限 4 mm/s、0.1 m/s² 加速度限制）= SM | 原 `run_skill_episode(planner='rule')`，与 SM 逐位相同（`tests/test_v3_ablation.py`：同种子 timeseries sha256 相同） |
| C | `GPTPlannerV3`（真实 OpenAI Responses API，`gpt-6-astra`（管家合并时按「深夜追加 2」更正：原草稿写 gpt-6.2-sol））= AG | 同 B | 原 `run_skill_episode(planner='gpt')` |
看门狗（KNIFE_OVERLOAD 12 N / HOLD_OVERLOAD / FORBIDDEN_CONTACT / JOINT_LIMIT / NONFINITE / TISSUE_UNSTABLE / EPISODE_TIMEOUT 120 s）对三组完全相同，任何触发 = 失败。A 组没有力回退，所以刀力超过 12 N 时由看门狗判 KNIFE_OVERLOAD ABORT（这正是要测的"超载 ABORT 次数"）。
压板（左臂）的压持导纳三组都保留（消融只关右臂进刀导纳）。

## G.2 固定进刀速度标定（开发种子，已完成）
- 开发种子 44000–44009（cut_w4 开发区间 44000–44099，不与其他小兵重叠），场景 `train_overrides(seed)`（= G_nominal 的定义），SM（= B 组），rgbd，无视频。
- 定义：每个切割行程从 timeseries 和导纳输出日志重建 z 参考 `z_ref(k)=max(bottom, z_ref(k−1)−v_k·dt)`；"刀在肉内"窗口 = 第一个刀–组织接触力 `material_force_z > 0.05 N` 的切割 tick 到（z_ref 触底，或最后一个有接触的 tick）中较早者；行程的平均进刀速度 = 窗口内 z_ref 下降量 / 窗口时长。
- v_fix = 10 个种子**第一刀**（标称贯穿切割）的平均进刀速度的均值 = **2.922 mm/s**（逐种子：2.80, 2.68, 2.30, 3.48, 2.69, 3.55, 2.98, 3.10, 2.62, 3.02 mm/s；SD 0.39 mm/s；范围 2.30–3.55 mm/s；10/10 标定回合成功，44006 有一次重切（第二刀无接触，不参与））。重切行程只报告，不参与。
- 证据：`evidence/v3/calibration/fixed_feed/fixed_feed.json`、`per_seed/*.json`。
- 注：导纳版接触前的空中段以 8 mm/s 接近；A 组空中段也是 v_fix，所以 A 的完成时间包含更慢的空中接近，报告完成时间时一并说明（不是额外的控制优势/劣势结论）。

## G.3 场景（正式种子 73000–73309，此前未被任何方法运行）
| 场景 k | 定义 | 种子 | 理由 |
|---|---|---|---|
| 0 G_nominal | `train_overrides(seed)` | 73000–73009 | 分布内标称 |
| 1 G_resist_low | `train_overrides(seed)` 并设 `fl_k=20`、`fl_gc=10` | 73100–73109 | 低阻力：fl_k 取训练范围 U[20,30] 下端；断裂能 Gc 取 v2 验收已用过的低材料档（`evidence/v2/acceptance_fillet/material_10.0`；默认 15 J/m²） |
| 2 G_resist_high | `train_overrides(seed)` 并设 `fl_k=30`、`fl_gc=22` | 73200–73209 | 高阻力：fl_k 取训练范围上端（>~30 时 1 ms 质量缩放参考不可行，不超出）；Gc 取 v2 验收高材料档（`material_22.0`） |
| 3 G_offset | `s2_overrides('lateral_offset', seed)`：中心 y 偏 ±25–35 mm | 73300–73309 | 位置偏移；与 S2 lateral_offset 定义**完全相同**（训练只有 ±10 mm 抖动），论文只需一个定义 |
刚度与 Gc 同时取低/高档（阻力的两个来源同向），其余随机化（外形、缩放、摩擦、位置/偏航抖动）与 G_nominal 同种子相同。
**同种子跨组**：每个场景的 10 个种子在 A/B/C 三组完全相同（配对设计）。

## G.4 N、顺序与运行
- 每格（组 × 场景）N=10，共 3×4×10 = 120 trial；C 组约 40 trial × ~7–20 次 GPT 调用，计入全局 4000 账本。
- `scripts/v3_ablation_run.py`（job `w4_G`，≤ 6 进程）：拒绝未提交预注册 / dirty tree / cut_w3 未声明 `W3_POSTHOC_READY`；幂等（已有 result.json 跳过，中断的 `.tmp` 删除重跑）；原子写。
- 提交顺序 = 轮转：种子序号 i=0..9 外层，场景 k、组 A/B/C 内层，所以中途截止时各格 N 均衡（最多差 1）。报告实际 N + Wilson 95% 区间，没跑完写 "in progress"。
- 输出 `evidence/v3/formal/G/<A|B|C>/<scene>/seed_<seed>/`（result.json、timeseries.csv.gz、frames.json、gpt_trace.json(C)、console.txt）；视频 `~/Documents/chicken_cutting/data_v3/formal_videos/G/...`。
- 失败 trial 全部保留，不重跑挑结果；API_ERROR / BUDGET_EXHAUSTED 单列。
- 评估器版 vision_probe（posthoc）三组都跑，只报一致率，不参与成功判定。

## G.5 指标（每格；S1/S2 同一评估器与成功判据，见 §4）
1. 成功率 + Wilson 95% 区间（主指标）。
2. 超载 ABORT 次数：`failure_reason` 为 KNIFE_OVERLOAD / HOLD_OVERLOAD 的 trial 数（其他 ABORT 原因分布一并列出）。
3. 平均刀力：刀–组织接触期间（`|material_force_z| > 0.05 N`，与评估器 `force_metrics` 的接触定义相同；任何技能阶段）右腕力范数 `force_norm` 的均值（100 Hz timeseries，由汇总脚本 `scripts/v3_ablation_summary.py` 从 timeseries.csv.gz 计算）；以及峰值刀力（`peak_knife_force_N`，100 Hz 记录）。
4. 完成时间：仿真时间（A/B），C 另报 仿真时间 + GPT 等待时间 及 GPT 延迟占比。
5. 恢复次数、重切次数、切线位置误差（描述性）。
比较（描述性，n=10 小，不做显著性宣称）：A vs B（力反馈的作用）、C vs B（调度层的作用），按场景并汇总；成功率差附 Fisher 精确检验双侧 p 仅供参考。

**注意事项（写进结果与局限）**：v2 步长收敛检查中刀力峰值一项未通过（0.25 ms vs 0.125 ms 相差 21.6% > 15%，`evidence/v2/step_convergence/README.md`），所以**不以峰值力的小差异下结论**；峰值力照常报告，但关于"哪种控制更好"的结论只基于成功率、超载 ABORT 次数、平均刀力和完成时间。组织参数是合成的、未用真实鸡肉标定。

## G.6 冒烟（开发种子，已完成）
开发种子 44010（G_nominal 定义），每组 1 次（C 组真实 GPT 1 次）：`evidence/v3/dev/G_smoke/`。结果：A 成功（仿真 38.6 s，峰值刀力 4.96 N，1 刀）；B 成功（57.1 s，2.58 N，第一次 verify 判未分离 → 按规则重切一次后分离）；C 成功（40.2 s 仿真 + GPT 等待 = 56.2 s，2.69 N，7 次 GPT 调用，1 刀）。三组都跑了评估器版 posthoc 探测（status OK）。只验证管线能跑，不作任何比较结论。
测试 `tests/test_v3_ablation.py` 5/5 通过（`evidence/v3/calibration/fixed_feed/pytest_ablation.txt`），包括：B 组经 `run_group` 与直接 SM `run_skill_episode` 在开发种子 44010 上 timeseries sha256 逐位相同（且在同进程先跑一次 A 之后仍相同：替换不泄漏）；A 组 timeseries 与 B 不同、result.json 记 `feed_mode=fixed`。


---
# 附录 C — DP 选择规则（cut_w2，原文）

# DP checkpoint / 变体选择规则（全面阶段，训练开始前写定并提交，之后不改）

适用于 DP-state 和 DP-image（两个模型**各自独立**选择）。管家可原样抄进 PREREGISTRATION。

## 数据
- 训练演示：SM 在 `train_overrides(seed)` 录制、评估器判成功的演示，种子 20000 起按顺序直到保留 ≥200 条（失败的种子照记，不补挑）。
- 验证演示：种子 30000–30024 中成功的，**只**用于计算验证去噪损失。
- 验证 rollout 场景：`train_overrides(seed)`，seed = 30500–30519（20 个），与任何演示种子、开发种子、测试种子不重叠。
- 测试种子（70000+）在选择中一律不看。

## 1. 每个变体的训练与候选 checkpoint
- 每 1000 次迭代用 EMA 权重算一次验证去噪损失（每个验证样本固定扩散步 t 和噪声，生成器种子 1234，跨评估可比）。
- **收敛 = 连续 10 次评估没有出现新的最低验证损失**（新最低 = 低于此前最低值的 99.5%），且已训练 ≥20 000 次迭代；收敛即停。若先到达该变体预设的总迭代数（余弦学习率终点）或时间上限，也停，并记录"未按判据收敛"。
- 训练中每 10 000 次迭代存一个 EMA 快照（固定间隔）。
- 候选 checkpoint（去重后最多 3 个）：
  - `best`：验证去噪损失最低的 EMA 权重（平手取较早）；
  - `last`：停止时的 EMA 权重；
  - `mid`：固定间隔快照中迭代数最接近 `last 迭代数 / 2` 的那个（平手取较早），与 best/last 相同则不加。

## 2. 验证 rollout
- 每个候选在 20 个验证 rollout 场景上各跑 1 次（与正式实验相同的执行器：10 Hz 策略、100 Hz 线性插值、`Arm.servo` IK 伺服、`SkillExecutor.tick()` + `guard()` 看门狗；结束 = 结束标志 >0.5 连续 3 步或 120 s；DDIM 10 步，采样生成器种子 0）。
- 成功 = 无看门狗 且 `evaluate(sim,'halves')['success']`。

## 3. 选择
1. 在该模型所有（变体 × 候选）中选验证 rollout **成功数最多**的；
2. 平手 → 验证去噪损失更低的；
3. 再平手 → 更早的（先比变体编号 V0<V1<V2<V3，再比迭代数）。
- 所选（变体 × checkpoint）用于 S1/S2/S3 全部正式实验，之后不再更换。

## 变体
- 每个模型 ≤4 个变体（含基线 V0 = 预览配置在 ~200 条演示上重训）。
- 只允许 DP 文献中的标准做法：观测历史长度、action/prediction horizon、更多数据、数据增强（图像随机裁剪/颜色抖动、低维噪声）、训练时长/学习率调度、模型容量、观测中去掉上一动作（防"copycat"，Wen et al. 2020）。
- **不允许**：特权信息（节点位置、损伤、oracle、技能相位标签作为观测）、手写规则补丁（执行器里强制下到某个 z、强制锯切、强制不准提前结束等）。
- 后一个变体的设计可以参考前面变体的验证结果（只看验证种子）；每个变体的改动、理由、训练时长、验证结果记录在 `VARIANTS.md`。
