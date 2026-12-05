# v3 设计（管家定稿，小兵共同遵守）— 2026-12-05

任务书：`~/Documents/chicken_cutting/BOSS_BRIEF_v3.md`。旧规则全部有效（CLAUDE_START_HERE「不允许的修复」：不放宽阈值、不滤峰值、不删失败试验、被取代结果移到 `superseded_*` 保留）。


> **当前阶段 = 预览（任务书 12-05 追加，优先级最高）**：正式实验、预注册、200 条演示都**暂停**。只做：四种方法（SM / AG / DP-state / DP-image）各在两个预览场景跑 1 次并录视频，DP 只用 20–30 条演示、每个训练 ≤ ~1 h。预览场景（开发种子，不是正式测试种子）：
> - `P1_normal` = `train_overrides(40100)`
> - `P2_slip`   = `s2_overrides('slip_push', 40101)`
> 预览产物统一放 `evidence/v3/preview/<method>_<P1_normal|P2_slip>/`：`result.json`（§3 字段，能填多少填多少）、`timeseries.csv`、`overview.mp4`（`sim.render('overview')`，640×480，按相机 10 Hz 每帧一张，**不加任何叠字**，H.264）、`frames.json`（每帧对应的仿真时间 s 列表）。评估一律 `dualcut.v3.evaluator.evaluate(sim,'halves')` + `force_metrics(sim.rows)`。管家负责拼 2×2 视频。

## 0. 公共约定
- 代码新放 `src/dualcut/v3/`；脚本 `scripts/v3_*.py`；原始结果 `evidence/v3/<suite>/`；大数据（演示帧、checkpoint）放 **git 之外** `~/Documents/chicken_cutting/data_v3/`（commit 里只放 manifest/哈希/训练曲线/小 JSON）。
- 所有 v3 场景由 `dualcut.v3.scenarios` 生成（唯一来源），一律 `knife_contact_always=1`：刀-组织模型（刃面接触 + 过程区）整个回合常开，任何方法面对同一物理（v2 只在 cut 技能里开，DP 没有技能，所以必须常开；SM/agentic 也同样常开）。
- 种子区间互不重叠：演示 20000–29999；DP 验证（选 checkpoint）30000–30999；开发/调参 40000–49999（及 v2 的 1000–1999）；正式测试 70000–79999（S1 70000+，S2 71000+，S3 72000+）。正式种子在 `evidence/v3/PREREGISTRATION.md` 提交之前谁都不许跑。
- 重任务一律 `systemd-run --user --scope -p MemoryMax=30G ...`（多进程池也包在一个 scope 里或每个进程各自包）。只有一块 4090：DP 训练和 EGL 渲染可以并存，Isaac 不在 v3 范围内。
- git：只 `git add <自己的文件>`，**禁止** `git add -A`/`git add .`、`git stash`、`git reset --hard`、`git checkout -- <别人文件>`、改写历史。提交信息末尾加 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`。仓库装了 pre-commit 钩子拦截 key。
- **API key**：只从环境变量读（`source ~/.config/openai.env`），绝不打印/写日志/写 trace/写 STATUS/提交。`OPENAI_MODEL=gpt-6.2-sol`（env 文件里没有 MODEL，需要自己 export）。

## 1. 场景随机化（已实现：`src/dualcut/v3/scenarios.py`）
训练/分布内（演示、DP 验证、S1）：网格形状 ∈ {fillet_v1, fillet_s1, fillet_s2}；三轴缩放 x/y/z ∈ U[0.95,1.15]；位置 ±10 mm、偏航 ±0.15 rad（`position_jitter`/`yaw_jitter`，由 seed 决定）；摩擦 `tissue_friction` ∈ U[0.6,1.0]；刚度 `fl_k` ∈ U[20,30]（默认 25）。
（缩放 <0.95 或 fl_k >~30 时现有 1 ms 质量缩放参考不可行，故范围如此；未改物理。）
S2 类别（`s2_overrides(kind, seed)`，在同种子分布内场景上加一种扰动）：slip_push（2.5 N/0.2 s，t∈[13,17] s）、lens_occlusion（镜头遮挡 2.5–6 s，t∈[13,16] s）、lateral_offset（中心 y 偏 ±25–35 mm，训练只有 ±10 mm）、shape_ood（未见过的 fillet_s3 外形 + 整体放大 1.2–1.3）、stiffness_ood（fl_k 10–12.5，训练 20–30）、slip_plus_occlusion（滑动 + 0.1 s 后镜头遮挡）。每方法 30 次 = 6 类 × 5。

## 2. 方法（同技能库/同 IK+伺服/同看门狗）
| 方法 | 上层 | 下层 |
|---|---|---|
| AG（agentic，GPT） | `GPTPlannerV3`：在技能边界调用真实 GPT 选技能（+参数+理由） | SkillExecutor 技能，本地连续力控闭环 |
| SM（固定状态机） | `RulePlanner` 固定转移（含 recover） | 同上 |
| DP-state | Diffusion Policy（CNN 1D U-Net，action chunk + receding horizon） | 动作 = 两臂 TCP 目标（位置 + 偏航），同一 `Arm.servo` IK 伺服，同一 `SkillExecutor.guard()` 看门狗 |
| DP-image | DP-state + `top` 相机 RGB+深度（降采样，ResNet18） | 同上 |
看门狗触发（KNIFE_OVERLOAD / HOLD_OVERLOAD / FORBIDDEN_CONTACT / JOINT_LIMIT / NONFINITE / TISSUE_UNSTABLE / EPISODE_TIMEOUT）一律计为失败，记 ABORT 原因。

## 3. 统一回合结果格式（每个 trial 一个目录，`result.json`）
必填字段：`method, suite(S1/S2/S3/smoke/demo), scenario_kind, instruction_id, seed, overrides, config_sha256, git_commit, success(bool, 评估器), eval{...}, failure_reason(None 或 ABORT 原因 / API_ERROR / BUDGET_EXHAUSTED / TIMEOUT / ...), sim_seconds, wall_seconds, peak_knife_force_N, hold_force_std_N(压持阶段), hold_force_mean_N, recoveries, skills[]（AG/SM）, gpt{calls, input_tokens, output_tokens, latency_s_total, latency_frac_of_task, illegal_choices, api_errors, model, cost_usd_est}（AG）, dp{inference_hz, latency_ms_mean, latency_ms_p95, steps}（DP）`。另存 `timeseries.csv`（sim.rows）。
任务时间 = 仿真时间 + GPT 等待时间（仿真在技能边界暂停，GPT 延迟单独报，并报占比）。

## 4. 统一评估器（`src/dualcut/v3/evaluator.py`，cut_w3 负责）
回合开始前（方法动手之前）：评估器用 RGB-D 做一次无遮挡观测 `pre_obs` 并保存（与方法无关）；真值用 `tissue.local_rest`（缩放后局部坐标，长轴 = 局部 y，厚端在 −y = 左臂一侧）。
回合结束后（方法自己结束 / DP 输出结束 / 超时 / 看门狗）：
1. **oracle_graph**：未断连接图的连通分量与质量占比（`tissue.components()`）。
2. **块数/额外肉条**：质量占比 ≥15% 的分量 = 有效块；占比在 [1%,15%) 的分量 = 额外肉条（计数）。
3. **切线位置误差**：断裂连接在**静止局部坐标**下的中点沿长轴 y 的分布，按最近目标切线归簇，每刀误差 = |簇中位 y − 目标 y|。目标：S1/S2 "切成两半" = 局部 y=0（平面形心，网格局部原点即平面形心，缩放保持）；S3 按指令（见 §6）。阈值 8 mm（沿用 v2 `max_lateral_error` 标准）。
4. **成功** = 有效块数 = 目标块数，且额外肉条 = 0，且每刀误差 ≤ 8 mm。
5. **vision_probe（评估器版）**：仅 S1/S2 单刀任务。方法结束后评估器接管：刀抬到安全高度、压板抬起，在 `pre_obs` 切线的支撑侧重新压持，跑与 SkillExecutor 相同的 `vision_probe()`（拖动 + 切缝判据，阈值不改），得 `vision_separated`（失败则 `UNDETERMINED`）。报告与 oracle_graph 的一致率（含混淆矩阵）。AG/SM 回合内 verify 的判定另行记录。评估器的探测在方法结束之后，不影响方法自己的结果判定。

## 5. AG 规划器（cut_w1）
- 真实 OpenAI Responses API，工具 `execute_skill`：`{skill: enum, cut_position: number|null（沿观测长轴、从左端（world −y 端）起的比例 0–1，只对 align 有效，null=默认居中）, reason: string}`；strict schema。
- 每次调用记录：model、response_id、input/output tokens、延迟、选中技能+参数、reason、是否非法（非法 = 不在 allowed_skills 或参数非法：执行器拒绝，把错误作为工具结果返回给模型重新选，计数，单回合非法上限后判失败）。
- 失败重试：网络/5xx/限流有限次（例如 3 次指数退避）；仍失败 → 该 trial 失败，`failure_reason=API_ERROR`，单独统计。
- 全局预算：所有 v3 GPT 请求（含重试、冒烟、模型对照）写入 `~/Documents/chicken_cutting/data_v3/gpt_ledger.jsonl`（文件锁追加，**不含 key**），上限 4000；≥3000 时在 STATUS_v3 提醒；到 4000 拒绝新请求（`BUDGET_EXHAUSTED`）。
- 不许 mock/别的模型冒充；主结果只用 gpt-6.2-sol；gpt-5.5 只做小样本附加对照。
- 观测给模型的是结构化状态（视觉估计、力、技能结果、指令），不给仿真特权真值（verify 的工具结果只含 vision_probe 判定）。

## 6. S3 新指令（不改代码，只改自然语言）
参数化接口（三种方法都"能用"）：`align(cut_position)` + 允许 VERIFIED 之后再 observe 开始下一刀（多刀）。左端 = world −y 端（左臂侧，默认是厚端）。
- I1 "把鸡胸切成三段（两刀）"：目标切线 y = 1/3、2/3 长度处（局部 rest 坐标沿长轴范围），3 块。
- I2 "在离左端 1/3 处切一刀"：目标 y = 1/3 处，2 块。
- I3 "先把薄的那头修掉（切掉尖端约 1/5），再从中间切开"：目标 y = 0.8 处与 y = 0（形心），3 块（尖端那块可小于 15%——I3 的块判定用 ≥3% 质量）。
具体判据由 cut_w3 写进 PREREGISTRATION（之后不改）。AG 每条 10 次；SM 与 DP 不改代码/不重训每条跑 3 次照实记录，做不到记 0 并在能力覆盖表标"需改规则/需重录演示"，不并入成功率均值。

## 7. DP（cut_w2）
- 演示：SM（rgbd，force）在 `train_overrides(seed)`，seed 20000+ 自动录制，只保留评估器判成功的；先 20 条跑通整条训练/评估管线，再扩到 ~200。录制 10 Hz：两臂关节角、两臂 TCP 位姿、两腕力（扣偏置，`sim.contact_force(arm,False)`）、`top` RGB + 深度（存原分辨率或 128×128 降采样，至少满足 DP-image）、指令 TCP 目标（由 `data.ctrl` 关节指令 FK 得到，即伺服实际执行的参考）。两个 DP 共用一份数据。
- 观测不得用仿真特权状态（节点位置、损伤、oracle）。动作：两臂 TCP 目标（xyz + 偏航）+ 结束标志；执行：10 Hz 策略步之间 100 Hz 插值，`arm.servo(ref, rot_z(yaw))`（刀）/ `rot_z(yaw)@PAD_R`（压板），每个控制 tick 走 `SkillExecutor.tick()` 同款物理步 + `guard()`。
- 训练在 4090，记录训练曲线；checkpoint 按 DP 验证种子（30000+）上的固定规则选（例如验证集评估器成功率最高，平手取较早 epoch），规则写进 PREREGISTRATION，不看测试集。
- DP 结束：输出结束标志（连续 k 步）或超时（与 SM 相同的 120 s 回合上限）→ 统一评估器判定。
