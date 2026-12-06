# PREREGISTRATION v3 — 消融 G 章节草稿（cut_w4，2026-12-05）

> 供管家并入 `evidence/v3/PREREGISTRATION.md`。代码：`src/dualcut/v3/ablation.py`、`scripts/v3_ablation_run.py`、`scripts/v3_ablation_calib.py`、`tests/test_v3_ablation.py`。

## G.0 研究问题
控制层消融：切割技能里的力反馈（右臂进刀导纳）有没有用？以及在同样力反馈下，GPT 技能调度相对固定规则流程有没有差别。结论只基于成功率、超载 ABORT 次数、平均刀力、完成时间；**峰值力不作为结论依据**（见 G.5）。

## G.1 组定义（同一仿真、同一技能库 / IK / 伺服 / 看门狗、同一 RGB-D 感知、同一评估器）
| 组 | 上层 | 切割技能进刀（右臂 z 参考） | 实现 |
|---|---|---|---|
| A | `RulePlanner`（与 SM 相同的固定流程，含 recover / 重切 / release 规则） | **固定速度** v_fix = 0.002922 m/s（标定见 G.2）：不读腕力，不回退；从当前参考速度以 0.1 m/s² 的加速度限制（与导纳相同）趋近 v_fix；整段切割行程（含刀接触前的空中接近段）都用 v_fix | `ablation.FixedFeedExecutor`：SkillExecutor 子类，只把 `self.feed` 换成 `ConstantFeed(v_fix)`；`controller` 仍为 'force'，所以 `do_cut` 的其余代码路径（视觉跟线、锯切、横向偏差、看门狗、2 s 触底停留、30 s 超时）完全相同 |
| B | `RulePlanner` | 力反馈导纳（目标 2.0 N、增益 0.004 (m/s)/N、上限 8 mm/s、回退上限 4 mm/s、0.1 m/s² 加速度限制）= SM | 原 `run_skill_episode(planner='rule')`，与 SM 逐位相同（`tests/test_v3_ablation.py`：同种子 timeseries sha256 相同） |
| C | `GPTPlannerV3`（真实 OpenAI Responses API，`gpt-6.2-sol`）= AG | 同 B | 原 `run_skill_episode(planner='gpt')` |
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
