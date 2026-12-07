# PREREGISTRATION r2 — 第 2 轮正式测试（v4）

> 起草 v4_w7，管家审定（02:45 批准结构与内容，03:15 指示填完）；管家提交并打 tag `v4-prereg-r2`。
> 本文件提交后不改；之后任何偏离只追加到 `evidence/v4/DEVIATIONS_r2.md`（原因 + 影响）；被取代的结果保留在 `*superseded*` 目录。

提交时间：见本文件所在提交（管家提交）；方法冻结提交：**7a0a53a**（v4_w1 `V4_METHOD_FROZEN 7a0a53a`，03:12；master 已快进到 7a0a53a）；DP 选定：v4_w3 `DP_SELECTED ba57618`（`evidence/v4/dp/SELECTED.{md,json}`，附录 R2-C）；本文件提交后打 tag `v4-prereg-r2`，第 2 轮正式运行一律在该 tag（或包含该 tag 的、在 DEVIATIONS_r2 中登记的修复提交）的干净 worktree 中进行。

## 0. 与第 1 轮预注册的关系
- `evidence/v3/PREREGISTRATION.md`（tag `v3-prereg-r1`，下称 **r1**）的研究问题（§0）、方法定义（§1）、场景（§3、附录 A）、成功判据与指标（§4、§5）、回合上限（§7）、消融 G（附录 B）、DP 选择规则（附录 C）、轮转与续跑（§7c、§8）**全部继续有效**，除非本文件明确修改。本文件只写第 2 轮的差异。
- 修改仅限：(1) 技能层/agent 侧/DP 在开发种子上做的优化（§2），(2) S3 指令 I3 的指令原文与判据（§4，理由见附录 R2-A），(3) 第 2 轮种子（§3），(4) 不可构建场景的处理规则（§3.2），(5) GPT 调用上限与额度中断处理（§6），(6) 输出位置（§9）。成功阈值、位置容差、有效块阈值（halves/I2 15 %、I1 5 %、I3 3 %）、看门狗阈值、TISSUE_SLIP 12 mm 门槛**一律不改**。

## 1. 为什么有第 2 轮（r1 §1b）
r1 §1b 规定：第 1 轮正式结果出来后若再改方法，第 1 轮结果整体标 superseded（保留不删），用第 2 轮种子重跑，论文报告最终轮并说明迭代轮数。第 1 轮（12-06）之后，在开发种子（40000–49999 中 v4 分配的区间，见 COMMON.md）上改了技能层（完成判定探测、多刀压板、压持/恢复）、agent 侧（状态摘要/提示词，带开关）、I3 定义，并按 r1 附录 C 的同一规则重新选择了 DP（结果：DP-state 仍是 v3 的 checkpoint，DP-image 换成新训练的 V2c）。因此：
- **第 1 轮结果全部保留**，标注 **"round 1 (superseded for SM/AG after skill changes)"**。SM、AG、消融 G 的 A/B/C 组（共用技能层）第 1 轮结果被取代；论文主表用第 2 轮。
- **DP**：**DP-state** 第 2 轮选定的仍是 v3 的 DPstate_V0 best@55k（checkpoint 与 DP rollout 代码未变；只有评估器版 posthoc 探测换成新动作、I3 判据改了），所以第 1 轮 DP-state 的成功/失败结果（S1、S2，以及按第 1 轮 I3 判据的 S3）作为第 1 轮结果仍有效，但主表用第 2 轮（与 SM/AG 同种子配对）。**DP-image** 重新选定为 V2c best@116k，第 1 轮 DP-image 结果标 superseded。S3 的 DP/SM 第 1 轮结果在 I3 上按第 1 轮 I3 判据评定，与第 2 轮不可比。
- **AG 第 1 轮有效 trial**（gpt-6-astra，r1 DEVIATIONS D1：非 API_ERROR 的 trial）在论文中作为单独一栏/一段 "AG round 1 (gpt-6-astra, superseded skills)" 报告，**不与第 2 轮混算**。
- 迭代轮数如实写：方法开发（开发种子）→ 第 1 轮正式（v3-prereg-r1）→ 开发种子上的第 2 次优化 → 第 2 轮正式（本文件）。

## 2. 方法变化清单（第 1 轮冻结 2c5e213 / 正式代码 db58271 → 第 2 轮冻结 7a0a53a）
每项在开发种子上做，改动前后对比与提交号见对应小兵 STATUS 与 `evidence/v4/dev/<小兵>/`。SM 与 AG 共用技能层（同一 `SkillExecutor`），所以技能层改动同时作用于 SM、AG、消融 G 的 A/B/C；DP 不使用技能层的决策逻辑，只共用执行器的看门狗与评估器。

| 项 | 改了什么（技能层/agent/DP） | 作用于 | 开发种子（调参 / 留出） | 改动前 → 后（开发种子） | 提交 | 来源 |
|---|---|---|---|---|---|---|
| A1 完成判定 vision_probe 假阴性 | 鸡胸探测把支撑半块拖动 **20 mm**（原 10 mm，`fl_probe_drag=0.020`）；压力 3 N、跟踪、阈值（follow ratio 0.03、最小切缝 2.5 mm）**都不变**。机理（离线 + 探测实验室真值诊断）：压板在软肉上打滑，10 mm 行程时切缝附近的支撑半块只移动 1–3 mm，贯穿切口的表面切缝在至少一段仍 < 2.5 mm。其他探测动作参数（regrip、多帧、卸压）试过、默认关 | SM, AG, G-A/B/C；评估器版 posthoc 探测（§5.3） | 47000–47199 / 47200–47399 | 调参种子 51 个探测状态（同一快照逐位复现）：TP/FN/FP/TN 23/10/0/18 → 29/4/0/18，部分切开负例的最小 follow ratio 0.030 → 0.039。**留出** 47200–47241 SM 完整回合配对（20 正常 + 22 S2）：成功 33/42 → 36/42；首次探测 27/8/1/3 → 32/3/0/4；全部探测 33/19/1/3 → 36/6/0/6（FP 1 → 0）。负例是人工部分切开（提前停刀/底部留连），FP 0 是证据不是证明 | 8b39e46（v4/v4_w1；证据 eee700b `evidence/v4/dev/v4_w1/README.md`） | v4_w1 STATUS |
| A2 多刀压板遮挡 | `SkillExecutor.clear_view()`（`CLEAR_VIEW_VERSION=2`）：(1) VERIFIED 状态下的 observe（下一刀开始）先把刀和压板送回起始位姿再观察；(2) 对**新线**的 `align(cut_position)`，若最近的几何不是从无遮挡视角得到的（例如重切后或 recover 后），先清视野再观察。默认单刀路径不变；无数值参数 | SM, AG（多刀只在 S3 出现；SM 只切一刀，路径不变） | 48000–48199 / 48200–48399 | 脚本化技能序列（库机制检查，不是方法）：I1 **留出** 48200–48204 成功 2/5 → 4/4（第二刀最大误差 14.4 → 3.6 mm；48204 重跑待完成），调参 4/5 → 4/5；第 1 轮 AG I1 决策回放到 48100–48106（无 GPT）：第二刀 0.4–5.7 mm、5/7 成功（第 1 轮正式 4/7 失败，第二刀 12.0–14.3 mm）；I2 回归 6/7 成功、7/7 几何合格、误差 ≤ 1.3 mm。未解决：I1@48004 第一刀 3 次探测假阴性后第二刀仍偏 11.5 mm（非遮挡，未诊断） | 3025a56（代码；62187cc 证据），与 I3 定义同一分支 | v4_w2 STATUS、`evidence/v4/dev/v4_w2/A2_A3_before_after.md` |
| A3 I3 指令/判据自洽 | 指令原文与目标切线改（§4、附录 R2-A）；阈值不变 | 评估器（所有方法）、AG 的输入 | 48000–48399（只构建场景，无方法） | 任务定义；脚本化序列的尖端块质量 1.9–4.6 %（4/10 低于 3 %）→ 4.4–6.9 %（全部有效）；I3 脚本化成功率仍低（与 A4 合并后调参+留出 1/6、几何合格 4/6，失败主要是 0.375 线处探测假阴性 → RELEASED_UNVERIFIED） | 3025a56（`evaluator.TASKS`、`scenarios.S3_INSTRUCTIONS`、tests） | v4_w2 `prereg_r2_sections/A3_I3.md` |
| A4 压持/恢复（实为切割中的侧向跟踪） | 刀片嵌入肉表面以下 4 mm（`EMBED_DEPTH`）后冻结切割中的视觉侧向跟踪；TISSUE_SLIP 12 mm 门槛不变、仍每帧检查。机理（真值只离线打印）：刀嵌入后侧向参考追视觉质心 → 嵌入的刀片把肉往同方向拖 → 质心再移的正反馈（约 5 s 内 1 → 12 mm），不是压持力不够。另试过的 R（恢复撤刀备选路径，E 之下没有触发场景）、H（恢复后压持力 ×2）未采用（v4_w6 §9） | SM, AG, G-A/B/C | 47400–47599 / 47600–47799 | 调参 shape_ood 47400–47411：4/12 → 11/12；**留出** shape_ood 47600–47604：0/5 → 5/5（recover 6 → 0）；正常场景无回归：留出 47600–47609 9/10 vs 9/10、调参 47400–47404 5/5 vs 5/5；真实推动的检测/恢复逐种子不变；调参+留出合计（v4_w6 STATUS §6–§8，旧探测 10 mm 下）：stiffness_ood 4/10 → 5/10（剩余失败全是探测假阴性）、push_occlusion_sync 6/6 → 5/6、**lateral_offset 6/6 → 4/6**（两次 RELEASED_UNVERIFIED，真值已分离而探测判未分离；冻结侧向跟踪后第一次 verify 的切缝中位数 5.0 → 2.2 mm）。集成后（A1 拖动 20 mm + A4）lateral_offset 回归 master 7/8 → integrate 8/8，见下方回归表与 A4 取舍 | c6af24c（方法，`skills.py` do_cut 一处 + 常量 `EMBED_DEPTH`；58963c7 只加开发脚本） | v4_w6 STATUS |
| A5 agent 侧 | 状态摘要/提示词 r2 变体，开关 `AG_PROMPT_VARIANT=r2`（关 = 第 1 轮 agent 逐字相同，`tests/test_v4_prompt_variant.py` 与 tag v3-prereg-r1 的 agentic.py 逐个请求参数比对）；r2 = 指令附录 + `perception_r2`（块的长度/俯视体积比例估计、每刀请求/实际位置与 verify 结果、上次 verify 的原始量与阈值余量；只用感知量，graph_truth_* 不复制，有测试）；是否采用按 §6.2 规则在额度恢复后决定 | AG, G-C | 48400–48599（脚本回放）；48590 起（真 GPT 冻结验证） | 无 GPT 时无法做 agent 侧前后对比（开关关 = 与 r1 逐字相同；r2 是否采用由 AG_FREEZE 决定）；第 1 轮 trace 脚本回放：v3 技能（master 756abc8）上 17 条第 1 轮 trace 回放到两组开发种子共 34 个：15/34 成功；集成代码 6102225（= 冻结的 src）上已完成的 9 个全部成功（含第 1 轮失败的 bump_after_cut RECOVER_FAILED / METHOD_ABORTED、push_occlusion_sync RECOVER_RETRACT_PATH_BLOCKED，以及 I3 用新定义的脚本化 0.75/0.375 两条），其余在跑（约 04:00），结果在 `evidence/v4/dev/v4_w5/replay/TABLE.md`，不影响任何冻结决定 | 6631a0b（v4/v4_w5，与 agentic.py + skill_episode.py + test 一起合并） | v4_w5 STATUS |
| A6 DP 基线 | 按 r1 附录 C 的同一规则重新选择（v3 已选 checkpoint 作为候选参加，带其 v3 验证结果）。新候选：DP-image V2c（v3 V2 从 69k 续训到收敛判据）、DP-state V3（V0 配置 + 200 条 + 新增正常场景演示，种子 20213 起的连续前缀中成功的）。附加变体 **DPimage_pert**（标注为附加，不替换主基线）= P2：从 DPimage_V2 best@69k 初始化，在 200 条 + 扰动场景演示（种子 25000 起，8 类轮转）上微调。诊断：DP-state 切偏来自观测中没有切线位置（无相机；示教者有相机），不是归一化/训练不足（`evidence/v4/dp/diag/`）——不补特权信息。**选择结果（ba57618）**：DP-state = v3 DPstate_V0 best@55k（验证 17/20；新候选 V3 best 16/20、last 11/20，未选），sha256 2f8dc90d…；DP-image = **v4 DPimage_V2c best@116k**（验证 20/20、去噪损失 0.001154；v3 选定的 V2 best@69k 为 18/20），sha256 ca86f56c…。附加 **DPimage_pert = P2 last@40k**（验证 19/20、去噪损失 0.000935；best@36k 同为 19/20），sha256 714e0ac4…，SELECTED.json 键 `DPimage_pert`（提交 de81121，runner `--workers` 修复 36f0de1，并入 7a0a53a）；主基线选择不变 | DP-state, DP-image（+ 附加变体 DPimage_pert） | 验证 rollout 30500–30519（r1 附录 C） | 验证 rollout 成功数（30500–30519）：DP-state 17/20（v3 选定，保留）vs 新 V3 16/20；DP-image 18/20（v3 选定）→ 20/20（V2c） | fcee979（v4/v4_w3：runner `--round 2` + 方法 `DPimage_pert`；训练代码；rollout 代码未改）+ 选择提交 fecd1b0 / ba57618 | v4_w3 STATUS、`evidence/v4/dp/SELECTED.{md,json}` |
| A7 渲染观感 | 只改离线展示渲染（`dualcut.v4.display`：自己的 GL 上下文/场景，不改感知相机与 overview 视频的渲染路径；正式 runner 不导入它） | 无（不作用于任何方法） | 49000–49099 | 逐位不变核对：开发种子 40100 的 SM timeseries sha256 6174aac5… == v3 参考；开发种子 49000 带 3 个展示视角 == 不带（b1e396f4…）；观感前后对比 `evidence/v4/render/` | 6dc6682（v4/v4_w4；正式运行不需要合并） | v4_w4 STATUS |
| A8 步长收敛峰值项 | 只诊断，物理未改（v4_w4 02:03 A8 DONE；第 2 个场景 dev 49000：0.5/0.25/0.125/0.0625 ms 原始峰值 2.79/2.87/2.77/2.88 N，约 4 % 内、无孤立尖峰，断裂功 67.2–67.3 mJ）：0.25↔0.125 ms 的原始单步峰值差 21.6 % 复现；100 Hz 记录的最大值差 3.5 %、p99.9 2.5 %、1 ms 窗口最大 2.4 %、平均切割力 5.8 %、断裂功 0.008 %；0.125 ms 的峰值来自单个 0.375 ms 过程区瞬态 | — | v2 默认场景 | `evidence/v4/step_convergence/README.md` | 2a8cc27（诊断） | v4_w4 STATUS |
| runner | `--round 2` 支持、预注册/tag 检查、不可构建场景排除（§3.2），方法无关 | 全部 | — | — | 51a5126 等（v4_w7） | v4_w7 STATUS |

**A4 是否进冻结的规则（管家 DECISION 02:35 原文，在看到回归结果之前定下）**：在集成回归中专门加 lateral_offset（integrate vs master 同种子 ≥6，49546 起）。若 integrate（含 A1 拖动 20 mm）在该类上比 master 少成功 ≥2 且其他类没有对应收益 → A4 不进冻结；否则保留，并把该类结果照实写进论文与诚实清单。
- **集成回归**（开发种子 49500–49551，master 756abc8 vs integrate 6102225 = 冻结 src，同种子；SM + 脚本化 S3；`evidence/v4/dev/v4_w1/regression/README.md`）：

  | 类 | N | master | integrate |
  |---|---|---|---|
  | S1 normal | 12 | 11 | 12 |
  | S2（8 类；lateral_offset 8 个种子） | 22 | 17 | 20 |
  | — 其中 bump_after_cut | 2 | 1 | **0**（回归：撞击落在第一次探测期间，重试沿旧线在被撞动的肉上重切 → RECOVER_FAILED） |
  | — 其中 lateral_offset（管家规则） | 8 | 7 | 8 |
  | S3 脚本化 I1/I2/I3（I3 两边定义不同） | 6 | 3 | 6 |
  | 合计 | 40 | 31 | 38 |

  方法自己 verify 的假阴性 15 → 2，假阳性 0 → 0（不计 I3 修尖的真值标注假象 2/2）。默认路径检查：master 与 v3 参考逐位相同；integrate 不逐位相同（A1 + A4 改变了轨迹），成功、技能序列相同。测试：130 通过 + 1 个记录在案的非严格 xfail（posthoc 46005 刀在肉中的情形：A4 改变了切割，评估器版探测在拖动 10/20 mm 下都判假阴性）。
- **A4 取舍（按上面规则）**：lateral_offset 上 integrate 8/8 vs master 7/8（49526/49527 + 49546–49551；integrate 首次探测 8/8 TP、最窄切缝 ≥ 4.2 mm、每个 1 刀）——没有"少成功 ≥ 2"，**A4 保留在冻结中**（A1 的 20 mm 拖动把 A4 收窄的切缝重新拉开）。bump_after_cut 的 1 个回归（2 个种子中 master 1、integrate 0）照实报告并列入下面的清单。

没做成或没改善、因此**未纳入**冻结方法的改动，以及改动后仍存在的问题（从各小兵 STATUS / README 抄，02:40；03:20 按冻结回归补充）：
- A1：探测的 regrip（重新压持）、多帧取最大切缝、观察前卸压——没有额外效果或与 20 mm 拖动效果相同，未采用。仍有假阴性：slip_push_weak（压板在软肉上打滑，真实间隙 8–10 mm 但可见切缝 < 2.5 mm，拖得更远也不动）；bump_after_cut 的撞击落在探测期间时，重试沿旧线重切（不是探测动作的问题）。负例是人工部分切开，FP 0 是证据不是证明。
- A2：I1@48004 第一刀 3 次探测假阴性后，第二刀即使清视野后仍偏 11.5 mm（未诊断）。
- A3/I3：脚本化技能序列下 I3 仍很难成功（与 A4 合并：6 个中 1 个成功，几何合格 4/6），主要原因是 0.375 线处的探测假阴性 → RELEASED_UNVERIFIED。
- A4：恢复撤刀备选路径（R）与恢复后加大压持力（H）未采用；stiffness_ood 剩下的失败全是探测假阴性（软肉切缝 0.2–0.8 mm）；lateral_offset 上冻结侧向跟踪后第一次 verify 的切缝变窄（5.0 → 2.2 mm，旧探测下 6/6 → 4/6），见上表。
- 集成回归中 bump_after_cut 1 → 0（2 个种子）：撞击落在第一次探测期间，重试沿旧线重切（"扰动后的重试"问题，任何一项都没有改它）。
- A6：DP-state 切偏的原因是观测里没有切线位置（无相机），不是训练不足；不补特权信息，因此预期更多演示只能减少"没切开"类失败。
- A8：物理未改；第 2 个场景（开发种子 49000）各步长原始峰值差约 4 %、没有孤立尖峰；默认场景 0.125 ms 的单步尖峰仍在，所以仍不以峰值小差异下结论。

## 3. 第 2 轮种子（r1 §1b 公式，k = 2）
### 3.1 种子
| suite | 格 | 第 2 轮种子 | 每方法 N |
|---|---|---|---|
| S1 正常 | normal | 70100–70129（70000+100(k−1)+i） | SM/DP-state/DP-image/AG 各 30（减去 §3.2 排除） |
| S2 | 类 c（r1 附录 A §1 顺序，c = 0..7） | 71010+100c … +4（71000+100c+10(k−1)+i） | 每类 5，共 40 |
| S3 | 指令 j（I1, I2, I3 → j = 1, 2, 3） | 72010+100j … +9（72000+100j+10(k−1)+i） | AG 每指令 10；SM/DP-state/DP-image 每指令前 3 个 |
| 消融 G | 场景 g（G_nominal, G_resist_low, G_resist_high, G_offset → g = 0..3） | 73010+100g … +9（73000+100g+10(k−1)+i） | A/B/C 每格 10，三组同种子配对 |

- 具体：S2 slip_push_weak 71010–71014、slip_push_strong 71110–71114、lens_occlusion 71210–71214、lateral_offset 71310–71314、shape_ood 71410–71414、stiffness_ood 71510–71514、push_occlusion_sync 71610–71614、bump_after_cut 71710–71714；S3 I1 72110–72119、I2 72210–72219、I3 72310–72319（SM/DP 用 72110–72112、72210–72212、72310–72312）；G 73010–73019、73110–73119、73210–73219、73310–73319。代码：`dualcut.v3.scenarios.formal_seeds(suite, idx, 2)`、`dualcut.v3.ablation.g_seeds(k, 2)`。
- **不重叠核对**（v4_w7，2026-12-07 00:17）：第 2 轮 140 个种子与 r1 正式种子（70000–70029、71000+100c…+4、72100+100(j−1)…+9、73000+100g…+9）互不相交（公式偏移 +100 / +10）；全部在 70000–79999 内，因此与开发种子 40000–49999、DP 演示 20000 起（含扰动演示 25000 起）、验证 30000–30024 / 30500–30519 不相交；在 `dual_franka_cutting/evidence/`、`data_v3/`、`data_v4/` 的全部路径名与 v3 GPT 账本中搜索这 140 个种子：0 次出现（此前没有任何方法在这些种子上运行过）。

### 3.2 只构建场景的检查与不可构建场景（预注册规则）
- 规则：tag 之前允许、并且只允许对第 2 轮种子做**只构建场景**的检查：`Simulation(Config.load(**overrides))`（每个 runner 在方法动手前做的同一调用），不 step、不跑任何方法/策略/评估器。构建时抛异常的场景按 r1 DEVIATIONS D3 先例**对所有方法排除，不补种子**（补哪个种子是事后选择）。该格的 N 相应减少并在结果表中注明。
- 结果（`scripts/v4_scene_build_check.py --round 2`，输出 `evidence/v4/scene_build_check_r2/`，随本文件提交；结果：在冻结提交 **7a0a53a**（03:15，master 工作树）上重跑，与 756abc8、6102225 上的结果逐行相同（140 行的 buildable/错误完全一致）；随本文件提交的 `scene_build_check.json` 是 7a0a53a 上的这一次）：140 个场景中 **1 个不可构建：S1 70112**（`ValueError: fillet stiffness too high for mass scaling at 1 ms`，与 r1 的 70007 同一原因：fl_k 接近训练范围上端 + 小缩放）。因此 **S1 每方法 N = 29**；S2、S3、G 全部可构建。
- runner 读取已提交的 `scene_build_check.json` 并跳过其中不可构建的场景（`dualcut.v3.rounds.excluded`）；若运行中某场景在构建阶段意外抛异常（检查文件没列出），runner 记 ERROR，不补种子，写进 DEVIATIONS_r2。

## 4. 场景与指令
- S1/S2/S3/G 的场景定义与 r1 完全相同（`train_overrides`、`s2_overrides`、`s3_overrides`、`g_overrides`；强推标定、触发时间分布、组合类 C1/C2 的定义不变）。
- 指令：halves、I1、I2 的中文原文不变（r1 §3a）。**I3 改为**（理由与数据见附录 R2-A，v4_w2）：
  | id | 指令原文（给规划器的 goal） | English translation (for the paper) | 目标切线（静止长轴，从左/−y 端算的比例） | 块数 | 有效块阈值 |
  |---|---|---|---|---|---|
  | I3_trim_tip_then_halve | 先把薄的那头修掉（从薄的一端切掉全长的 1/4），再把剩下的部分从长度正中间切成两段 | First trim off the thin end (cut off the last quarter of the total length at the thin end), then cut the remaining piece into two halves at the middle of its length. | 0.75 与 0.375 | 3 | 3 %（不变） |
  核对（v4_w7，03:20，`git diff 756abc8 7a0a53a -- src/dualcut/v3/evaluator.py src/dualcut/v3/scenarios.py`）：`evaluator.TASKS['I3_trim_tip_then_halve'] = {'cuts':[.75,.375],'pieces':3,'piece_min':.03}`（只改这一条）；`scenarios.S3_INSTRUCTIONS['I3_trim_tip_then_halve']` = 上表中文原文。集成回归用的 6102225 与冻结提交 7a0a53a 的 `src/` 完全相同（`git diff 6102225 7a0a53a -- src` 为空）。
- 为什么改：r1 的"约五分之一"在 0.8 线处尖端质量 3.65–5.41 %，而在 8 mm 位置容差内偏向尖端时只有 1.82–2.83 %，低于 3 % 有效块阈值——满足位置判据的切割可能不满足块判据（r1 AG 的 I3 有 3/7 个尖端 < 3 %）；且 r1 第二刀目标（平面质心，0.448）既不是"剩下部分长度的一半"（0.40）也不是质量的一半。改法只改目标与指令文字，**阈值和容差都不降**（附录 R2-A）。
- SM 不读指令、DP 不重训：I3 仍做不到，照 r1 记入能力覆盖表。

## 5. 成功判据、指标（与 r1 §4、§5 相同，除 I3 目标）
1. 成功 = 有效块数 == 目标块数 且 额外肉条 == 0 且 每刀误差 ≤ 8 mm，且方法本身没有因看门狗/API/预算/超时失败；AG/SM 未 verify 就 release → `RELEASED_UNVERIFIED`（失败）。统一评估器 `dualcut.v3.evaluator`（冻结提交中的版本；与 r1 相比只改了 I3 的 TASKS 条目（`git diff 756abc8 7a0a53a -- src/dualcut/v3/evaluator.py` 只有这一处））。
2. 指标：每 suite × 方法（S2 按类、S3 按指令、G 按组 × 场景）成功率 + Wilson 95 %；失败原因分布；切线误差；峰值刀力（100 Hz；步长收敛的原始峰值项未通过——A8 诊断：0.125 ms 的单步过程区瞬态，100 Hz 记录的最大值在 ≤ 0.25 ms 时差 3.5 %——仍不以峰值小差异下结论）；接触期间平均刀力；压持力均值/波动；完成时间（仿真时间；AG 另加 GPT 等待）；恢复次数；重切次数（cut 技能执行数 − 指令刀数）；额外肉条数；方法自己 verify 与 oracle 的一致率（每次 verify 的混淆矩阵）；评估器版 posthoc 探测与 oracle 的一致率（每 trial 混淆矩阵，UNDETERMINED 单列）；AG 的 GPT 调用数/延迟/token/估算费用/非法选择/API_ERROR；DP 推理延迟。
3. **评估器版 vision_probe（posthoc）**：方法结束后由评估器调用冻结提交中的同一 `SkillExecutor.vision_probe`（v4_w1 DECISION：A1 改了探测动作，posthoc 对所有方法同样使用新动作，并在 posthoc 输出中记录探测参数；阈值按 A1 在调参种子上的标定，不为正式结果改）重新压持探测，只报告与 oracle 的一致率，不参与成功判定。第 1 轮与第 2 轮的一致率因探测动作不同不可直接比较，论文分开报。
4. 比较（描述性，n 小，不做显著性宣称）：S2 合计与各类 AG vs SM、AG vs DP、SM vs DP；S3 能力覆盖表（不与成功率混算）；S1 对照；G：A vs B、C vs B。两两成功率差报告 Fisher 精确检验双侧 p 仅作参考。所有 trial 都报告，不删失败，不重跑挑结果。
5. 汇总脚本：`scripts/v4_aggregate.py`（`evidence/v4/aggregate/`）与 `scripts/v3_ablation_summary.py --round 2`（`evidence/v4/formal/G/`），只从 result.json/timeseries 计算。

## 6. AG（GPT）第 2 轮
### 6.1 模型与预算
- 模型 **gpt-6-astra**（与 r1 相同；runner 拒绝其他 `OPENAI_MODEL`），API 参数、重试（3 次尝试，1 s/2 s 退避）、非法选择（> 3 次 → ILLEGAL_CHOICES）规则同 r1 附录 A §4。
- **第 2 轮调用上限 3000 次**：按账本中第 2 轮标记的记录计数（含冻结验证 episode、重试、失败请求；不含额度探测请求）。正式 trial 的账本 tag 为 `formal_r2/<suite>/AG/…` 与 `formal_r2/G/C/…`，冻结验证为 `formal_r2_validate/…`；计数实现：`AG_BUDGET_TAG_PREFIX=formal_r2 AG_BUDGET_LIMIT=3000`（v4_w5，对账本中 tag 以 `formal_r2` 开头的行计数；同一账本 `data_v3/gpt_ledger.jsonl`，第 1 轮的 935 行不计入）。到上限即停，不再发新 trial，未运行的 trial 记 `BUDGET_EXHAUSTED` 并写日志。
- 额度为 0 期间**不运行任何 AG trial**，不用 mock 或别的模型代替；对应格子报告为 "pending (API credit)"。

### 6.2 agent 侧 r2 变体的采纳规则（v4_w5 BRIEF §3 第 1 步原文，不许事后改）
> **agent 侧冻结验证**：在开发种子上用真 GPT 跑 3 个 episode（S3 I1、S3 I3、S2 push_occlusion_sync 各 1，种子从 48590 起），代码 = tag `v4-prereg-r2` 的干净 worktree，`AG_PROMPT_VARIANT=r2`。采纳规则（会写进预注册，不许事后改）：3 个中 ≥ 2 成功且 0 非法选择且 0 API 错误 → 第 2 轮 AG 用 r2 变体；否则用 v3 原提示词（开关关）。结果写 `evidence/v4/AG_FREEZE.md`（每 episode 结果、调用数、决定）。

- 规则的精确含义（v4_w5 DECISION，管家 00:27 批准）："0 API 错误" = 3 个 episode 中**任何一次**失败的请求尝试都算（严格）。唯一例外：验证期间出现经探测确认的 HTTP 429 `insufficient_quota` / `credit_balance_exhausted`，该次验证作废（保留在 `evidence/v4/dev/v4_w5/ag_freeze_void/`）并重做——没有额度不是 agent 的属性。
- 这 3 个验证 episode 的调用计入第 2 轮 3000 上限（账本 tag `formal_r2_validate/…`）；`AG_FREEZE.md` 的决定在任何正式 AG trial 之前写定，之后整个第 2 轮不再切换。若冻结代码里没有 r2 变体，决定 = 原提示词（v3）。
- 与 I3 新指令的关系：新 I3 的第二刀是 `align(cut_position=0.375)`，不是 null（null = 可见整块肉的中间）。r2 变体的指令附录写明了 null 的含义（包括切下的块）；**开关关（r1 提示词）时工具说明仍写 null 是"切过中间时用的线"，AG-v3 可能对新 I3 的第二刀选 null**——这是 r1 提示词与新 I3 的已知不匹配，不为它改 r1 提示词（开关关必须与 r1 逐字相同），照实报告（v4_w5 STATUS 00:30）。

### 6.3 运行顺序与轮转
- 优先级 **S3 → S2 → S1 → 消融 C**；每个 suite（G 为每个场景）内按 r1 §7c 轮转（每格先跑第 1 个种子，再第 2 个……），所以任何时刻停止，各格 N 只差 ≤ 1，完成哪些 trial 只由本节顺序决定，与结果无关。随时报告实际 N。
- 入口：`~/Documents/chicken_cutting/v4_ag/`（v4_w5）：`credit_watchdog.sh`（每 10 分钟探测；恢复后先 `validate_r2.py` 冻结验证 → `evidence/v4/AG_FREEZE.md`，再 `run_ag_r2.sh` 按本节顺序运行）、`move_api_error_quota_r2.py`（§6.4）、`status.sh`、`README.md`；代码 = tag 的干净 worktree。

### 6.4 额度中断处理（r1 DEVIATIONS D1 的预先规定）
- 运行中出现 HTTP 429 `insufficient_quota` / `credit_balance_exhausted`：立刻停止发新 trial；受影响的 trial（GPT 决策从未返回，没有方法结果）按 r1 规则先记 `API_ERROR`，然后把其目录整体移到 `evidence/v4/formal_api_error_quota/<同一相对路径>/`（保留，不删），额度再到时**同一种子重跑**。这不是重跑挑结果：额度中断与方法表现无关，且中断的 trial 没有方法结果；移走与重跑的每一个 trial 都列入 DEVIATIONS_r2 与结果表注。
- 其他 API 错误（连接、超时、5xx，3 次尝试后仍失败）照 r1：trial 失败、原因 API_ERROR、单独统计、**不**重跑。

## 7. 回合上限
与 r1 §7 相同：S1/S2 `max_episode_time=120 s`、`max_agent_steps=24`；S3 240 s、48 步；所有方法相同。开发种子上的仿真时间（只是参考，上限不改）：v4_w1 留出 47200–47241 SM，拖动 20 mm：中位 36 s（改前 50 s），超时 1/42（改前 2/42，都是 stiffness_ood / push_occlusion_sync 的反复重切）；v4_w6 留出 final 26 个：中位 44 s、最大 115 s、0 超时；v4_w2 S3 脚本化 75 个：中位 111 s、最大 156 s（上限 240 s）、0 超时。

## 8. 消融 G（第 2 轮）
- 组、场景、固定进刀速度（2.922 mm/s，r1 附录 B §G.2 的标定，不重新标定）、指标与 r1 附录 B 相同；种子见 §3.1；A/B 组今晚与 SM 一起运行，C 组走 §6 的 AG 流程（优先级最后）。
- 技能层改动同时作用于 A/B/C（A 只把右臂进刀换成固定速度），因此 r1 的 G 结果整体标 superseded。

## 9. 运行、输出与续跑
- runner（冻结提交中的版本）：`scripts/v3_formal_skill.py --round 2`（SM/AG）、`scripts/v3_ablation_run.py --round 2`（G）、`scripts/v3_dp_formal.py --round 2`（DP）。round 2 时 runner 拒绝运行，除非：`evidence/v4/PREREGISTRATION_r2.md` 已提交、tag `v4-prereg-r2` 存在且是 HEAD 的祖先、跟踪文件无改动（`git_commit` 不带 `+dirty`）。每个 result.json 记录 `git_commit` 与 `test_round: 2`。
- 输出：`evidence/v4/formal/<S1|S2|S3>/<method>/<kind|instruction>/seed_<seed>/`、`evidence/v4/formal/G/<A|B|C>/<scene>/seed_<seed>/`；视频 `~/Documents/chicken_cutting/data_v4/formal_videos/<同一相对路径>/overview.mp4`（sha256 在 result.json）。所有方法开 overview 10 Hz 视频（r1 §3b：开/关视频得到不同但各自确定的轨迹）。
- 幂等与续跑同 r1 §8：已有 result.json 的 trial 跳过；只有 `.tmp` 的中断 trial 删除后从头重跑（没有结果，不是挑结果）；每个 suite × 方法一个可续跑 job（`v3_jobs/launch.sh`，`~/Documents/chicken_cutting/v4_formal/launch_r2_nongpt.sh` 注册 SM S3/S2/S1 与 G-A/B；DP 的 job 由 v4_w3 注册；AG 由 §6.3 入口）。并行进程数由管家分配，不影响结果（每个 trial 单进程、确定性）。

## 10. 时间不够时的取舍（任何正式 trial 之前写定）
1. 非 GPT 全部跑完：SM（S1 29、S2 40、S3 9）、DP-state 与 DP-image（S1 29、S2 40、S3 9）、消融 A/B（各 40）；附加 DP 变体 DPimage_pert（P2 last@40k，已写入 SELECTED.json）至少 S1 + S2（S1 29、S2 40）。job 内按 §6.3 的轮转顺序，所以中途截止时各格 N 均衡。
2. AG 按 §6.3 优先级轮转，额度不到就是 0；报告每格实际 N，没有数据的格写 "pending (API credit)"。
3. 07:30 的 v2 交付（论文/PPT）用届时已完成的第 2 轮非 GPT 结果 + 第 1 轮 AG 有效 trial 单独一栏；AG 第 2 轮跑完后出 v3 版本并更新汇总。没跑完的格子写实际 N + "in progress"，不外推。

## 11. 已知问题（预注册前已知，照实报告）
- r1 §3b 的各项继续存在（渲染历史影响感知图像→所有方法开视频；共享核心改动；机器负载——墙钟时间不作为方法指标；步长收敛的原始峰值项未通过，A8 只做了诊断、物理未改（`evidence/v4/step_convergence/README.md`））。
- 评估器版探测（与方法的 verify 是同一函数）的开发验证：留出种子 47200–47241 上 SM 的首次探测 TP/FN/FP/TN 32/3/0/4、全部探测 36/6/0/6（改动前 27/8/1/3、33/19/1/3）；r1 为 TP5 FN2 FP0 TN9（46000–46015）。仍有的假阴性：slip_push_weak（压板打滑，真实间隙 8–10 mm 但可见切缝 < 2.5 mm）与撞击落在探测期间的 bump_after_cut（v4_w1 README "Not fixed"）。
- 第 2 轮种子在场景构建阶段的排除：S1 70112（§3.2）。
- GPT 额度：tag 时 OpenAI 额度为 0（12-07 00:05 管家实测 429 credit_balance_exhausted），AG 第 2 轮与消融 C 在额度恢复前不能运行。
- 组织参数是合成的，未用真实鸡肉标定；结论只适用于本仿真。

---
# 附录 R2-A — I3 指令与判据（v4_w2 原文）
## PREREGISTRATION r2 — section A3: I3 instruction and success criterion made consistent (draft, v4_w2)

### What was inconsistent in round 1 (v3)
- Instruction: 先把薄的那头修掉（切掉尖端约 1/5），再从中间切开 ("First trim off the thin end (about one fifth), then cut
  the rest in half through the middle."). Criterion (`evaluator.TASKS`): first line at 0.8 of the rest long-axis length,
  second line at the plan centroid (local y = 0), 3 valid pieces with a valid-piece threshold of 3 % mass, 8 mm line tolerance.
- **Tip mass at 0.8 straddles the 3 % threshold.** The tip mass is a step function of the line position (lumped node
  layers). Ideal straight cut at exactly 0.8 on development scenes 48000–48399: 3.65–5.41 %; the same cut 8 mm toward the
  tip (still inside the position tolerance): 1.82–2.83 %. Round-1 AG cuts 0.6–7.4 mm from 0.8 gave tip pieces of
  2.5–4.4 % (seeds 72300–72306), three of seven below 3 % although the cut was within tolerance — a cut that satisfies the
  position criterion could fail the piece criterion.
  Same on development seeds (v3 code): scripted 0.8 trims on 48000–48004 / 48200–48204 left 1.9–4.6 % tips (cuts 0.6–8.1 mm off),
  and v4_w5's replays of the round-1 AG I3 decisions on 48400+ left 2.0–2.5 % tips on 4 seeds
  (`evidence/v4/dev/v4_w5/replay/README.md`).
- **"Cut the rest in half" was not what the criterion measured.** The second target (plan centroid) is at 0.448 of the
  length for every training mesh and scale; the middle of the remaining 0.8 is 0.40 (≈ 8 mm away). Round-1 pieces
  0.54–0.59 / 0.37–0.43 of the mass: neither equal-length nor equal-mass halves of the rest.

### Choice (DECISION v4_w2): option (a) — explicit length fractions in the instruction; threshold unchanged
- New instruction (goal text given verbatim to the planner; `dualcut.v3.scenarios.S3_INSTRUCTIONS`):
  - 中文原文: **先把薄的那头修掉（从薄的一端切掉全长的 1/4），再把剩下的部分从长度正中间切成两段**
  - English translation (paper): **First trim off the thin end (cut off the last quarter of the total length at the
    thin end), then cut the remaining piece into two halves at the middle of its length.**
- New criterion (`dualcut.v3.evaluator.TASKS['I3_trim_tip_then_halve']`): target lines at **0.75** and **0.375** of the rest
  long-axis extent from the left (−y, thick) end; 3 valid pieces; valid piece ≥ **3 %** mass (unchanged); extra strip =
  component in [1 %, 3 %); every cut within **8 mm** (unchanged); method-verified release (unchanged).
  The thin end is the right (+y) end in every training mesh (top-surface thickness within 15 mm of the end, 400/400
  development scenes: left 13.2 mm vs right 3.7 mm on average); the planner must still infer it from `meat_geometry`.
- Why (a) and not (b) "criterion by length only, piece threshold only against crumbs": (b) would lower the valid-piece
  threshold for I3 below 3 % (the brief forbids lowering a threshold to make a task pass). (a) keeps every threshold and
  changes only the targets, so that the instructed piece is well above the threshold everywhere in the tolerance band.
- Why 1/4: smallest "simple" fraction whose tip is clearly above 3 % across the 3 training meshes × random scale
  (table below: minimum 6.32 % at the line = 2.1× the threshold; minimum 3.69 % even for a cut 8 mm toward the tip, i.e.
  any cut accepted by the position criterion leaves a valid tip under an ideal straight cut). 0.78/0.8 fall below 3 %
  inside the tolerance band; 0.7 ("3/10") has more margin but is a less natural instruction.
- Why 0.375 for the second cut: it is the middle of the remaining 3/4 by length (what the instruction says), and on the
  development scenes it also halves the rest by mass (ideal cuts at 0.75/0.375 on 48000–48029: pieces 46.7–47.6 % /
  44.6–46.6 % / 6.4–8.2 %; smallest piece over every ±8 mm combination of both lines 3.85–5.03 %).
  The v3 target (plan centroid, 0.448) is dropped because it is neither.
- Consequence for planners: the second cut is no longer the default (null) line (that goes through the centre of the
  visible meat ≈ 0.448 of the length); a planner has to request `align(cut_position=0.375)` (fractions refer to the whole
  meat, visible gaps excluded — the tool instructions already say so). SM (never reads the instruction, cuts the default
  line) and DP (not retrained) remain unable to do I3; reported in the capability table as in round 1.
- AG: the instruction text is an AG input; per the v4 plan the AG side is validated on development seeds with real GPT
  when API credit returns (v4_w5 watchdog flow) before the round-2 AG runs. Recommended tool-instruction wording change
  for v4_w5 (agent side, not decided here): "cut_position=null … whenever the cut is meant to go through the middle **of the
  whole meat**" — otherwise "middle of the remaining piece" could be read as null.

### Tip mass vs line position (ideal straight cut; development scenes 48000–48399, scene construction only, no method run)
`scripts/v4/w2_tip_mass_distribution.py`; data `evidence/v4/dev/v4_w2/tip_mass_distribution_48000-48399.json`.
| mesh | N | line (fraction) | tip mass % at the line: min / median / max | min % with the line 8 mm toward the tip | min % 8 mm toward the thick end |
|---|---|---|---|---|---|
| fillet_v1 | 133 | 0.7 | 10.56 / 10.92 / 12.35 | 6.32 | 13.74 |
| fillet_v1 | 133 | 0.72 | 7.96 / 8.34 / 9.65 | 4.90 | 11.84 |
| fillet_v1 | 133 | 0.75 | 6.32 / 6.62 / 7.65 | 3.86 | 9.99 |
| fillet_v1 | 133 | 0.78 | 4.67 / 4.94 / 5.98 | 1.85 | 6.87 |
| fillet_v1 | 133 | 0.8 | 3.86 / 4.10 / 4.89 | 1.82 | 5.97 |
| fillet_s1 | 128 | 0.7 | 10.31 / 10.58 / 11.93 | 6.54 | 13.58 |
| fillet_s1 | 128 | 0.72 | 8.07 / 8.33 / 9.68 | 4.91 | 11.94 |
| fillet_s1 | 128 | 0.75 | 6.54 / 6.80 / 7.98 | 3.69 | 8.61 |
| fillet_s1 | 128 | 0.78 | 4.26 / 4.56 / 5.84 | 2.10 | 6.54 |
| fillet_s1 | 128 | 0.8 | 3.65 / 3.92 / 5.06 | 1.82 | 6.15 |
| fillet_s2 | 139 | 0.7 | 10.75 / 11.25 / 13.06 | 6.82 | 14.23 |
| fillet_s2 | 139 | 0.72 | 7.70 / 8.23 / 10.06 | 4.97 | 11.94 |
| fillet_s2 | 139 | 0.75 | 6.82 / 7.29 / 8.96 | 3.99 | 10.62 |
| fillet_s2 | 139 | 0.78 | 4.33 / 4.74 / 6.00 | 2.11 | 7.16 |
| fillet_s2 | 139 | 0.8 | 3.90 / 4.27 / 5.41 | 1.90 | 6.41 |
| all | 400 | 0.7 | 10.31 / 10.92 / 13.06 | 6.32 | 13.58 |
| all | 400 | 0.72 | 7.70 / 8.30 / 10.06 | 4.90 | 11.84 |
| all | 400 | 0.75 | 6.32 / 6.89 / 8.96 | 3.69 | 8.61 |
| all | 400 | 0.78 | 4.26 / 4.78 / 6.00 | 1.85 | 6.54 |
| all | 400 | 0.8 | 3.65 / 4.10 / 5.41 | 1.82 | 5.97 |

### Reachability with the skill library (scripted sequence, development seeds; not a method)
See `evidence/v4/dev/v4_w2/A2_A3_before_after.md` .

Summary (scripted, development seeds 48000–48004 + held-out 48200–48204, N = 10 each):
| | v3 definition, v3 skills (before) | v4 definition, v4_w2 skills | v4 definition, v4_w2 + v4_w6 A4 skills |
|---|---|---|---|
| success | 2/10 | 4/10 | 1/10 |
| cut geometry OK (pieces, strips, 8 mm) | 2/10 | 6/10 | 7/10 |
| tip piece (mass) | 1.9–6.9 %, 5/10 below 3 % | 4.4–7.2 %, all valid | 4.4–6.9 %, all valid |
| main failure | tip below 3 % / 2nd (default) line 6–13 mm off | slips, FORBIDDEN_CONTACT, 0.375 line ~8.5 mm off (3/10) | vision_probe false negative on the 0.375 cut (8× RELEASED_UNVERIFIED), 0.375 line ~8.5 mm off (3/10) |
The definition change does what it should (the instructed tip is always a valid piece). I3 success stays limited by skill-level
issues not addressed here: verify false negatives (A1; these runs used the 10 mm probe — the integrated 20 mm probe was not
checked on I3 by v4_w2, see STATUS), and an ~8.5 mm offset of the 0.375 line on 3/10 seeds (not diagnosed).

# 附录 R2-B — 方法改动的开发证据（各小兵原文摘录）
以下为各小兵交给预注册的原文（只调整标题级别）。

## A2（`evidence/v4/prereg_r2_sections/A2_multicut_view.md`）

## PREREGISTRATION r2 — section A2: next-cut observe with a clear view (draft, v4_w2)

### Problem (round 1)
S3 I1 (AG): 4 of 7 completed trials failed with the first cut accurate (1.0–1.5 mm) and the second (2/3) line 12.0–14.3 mm
off. After a verified cut the support pad stays pressed on the piece just cut; the next-cut `observe` therefore sees the
meat with the pad (and the retracted knife) over it, the observed long axis starts at the pad (dev 40300: 134 mm seen vs
~159 mm), and every fraction of that length is shifted. The v3 post-freeze candidate (lift the pad 6 cm and slide it 6 cm)
fixed I1@40300 but still left the pad inside the top camera's view of the thick end, which moved the default (null) line
after an I3 tip trim by 14.2 mm (AG I3@40301); it was not used in round 1.

### Change (skill layer, shared by every planner that uses several cuts)
`SkillExecutor.clear_view()`: in the `observe` that starts the NEXT cut (state VERIFIED, fillet model) both tools first
return to their **start poses** (the poses from which the first `observe` of every episode sees the meat unoccluded):
knife up to its start height, then across to its start pose (own +y side); pad straight up to its start height, then across
to its start pose (−y side). The meat is free meanwhile (as during `recover`); `stabilize` re-places the pad as before.
Motions use the normal `move()` (IK + collision preflight of the whole path; failures are faults as before).
- Not touched: the first observe, re-cut passes after NOT separated (they follow the executed line), the default
  single-cut path (S1/S2/G, SM never observes in VERIFIED) — default-path byte identity unaffected.
- Cost: ~7–8 s of simulated time per extra cut (S3 limit 240 s unchanged).

### Development evidence
See `evidence/v4/dev/v4_w2/A2_A3_before_after.md` (scripted sequences on v4_w2 tuning seeds 48000–48004 and held-out
48200–48204, before = same code with the switch off; round-1 AG I1 decision replays on 48100–48106).

## A1（`evidence/v4/dev/v4_w1/README.md`）

## v4 A1 — vision_probe false negatives (v4_w1)

### Change (commit 8b39e46, branch v4/v4_w1)
`fl_probe_drag = 0.020`: the fillet vision_probe drags the support half **20 mm** instead of 10 mm
(`verify_probe_distance`, still used by the box model). Nothing else in the probe changed: same press force (3 N),
same tracking, same thresholds (`verify_follow_ratio` 0.03, `fl_verify_min_kerf` 2.5 mm). Not a threshold change.
Other probe-motion parameters were added for the experiment and are OFF by default (`fl_probe_regrip`,
`fl_probe_frames`, `fl_probe_unload`, `fl_probe_hold`=0.3 s as v3).

### Why (offline analysis of v3 results, `scripts/v4_probe_fn_analysis.py`, `v3_probe_rows.json`)
368 vision_probe calls in v3 formal/dev results: TP 232, FN 114, FP 16, TN 6 (label = graph truth at the probe,
logged for offline evaluation only). Most "FP" are I3 tip trims whose truth flag uses the 15 % piece threshold;
real FPs: stiffness_ood 71504 (broken fraction 0.86) and G resist_high 73205 (0.69): partial cuts, kerf open,
free half did not follow (ratio 0.01-0.03).
FN mechanism (probe lab, ground-truth diagnostics): the pad slides on the soft meat. With a 10 mm pad stroke
the support half near the cut moves only ~1-3 mm (mean node displacement), so the surface kerf of a through-cut
stays closed (< 2.5 mm) in at least one of the three segments while the free half does not follow (ratio ~0).

### Method (development seeds only; formal seeds never run)
`scripts/v4_probe_lab.py`: SM sequence up to the first `verify`, full state snapshot (MuJoCo integration state +
tissue + executor + sim bookkeeping), then every probe variant from the **identical** state (restore checked:
repeated v3 variant bit-identical). Negatives: partial cuts made by stopping the stroke early (`--cut-timeout`
3-9 s) or leaving a bottom hinge (`--bottom-clear` 3/5/8 mm).

#### Tuning seeds 47000-47199 (variant choice) — `lab/r1/`, `lab/r1_confusion.md`
51 probe states (33 separated, 18 partial cuts; S1 normal + partial cuts + S2 slip/bump/stiffness/...):

| variant | TP | FN | FP | TN | min follow ratio over partial cuts |
|---|---|---|---|---|---|
| v3 (10 mm) | 23 | 10 | 0 | 18 | 0.030 (at the threshold) |
| drag 20 mm | 29 | 4 | 0 | 18 | 0.039 |
| regrip 28 mm + drag 20 mm | 29 | 3 | 0 | 18 (1 error) | 0.079 |
| drag 15 / multi-frame max kerf / unload pad before view | 15/2, 13/4, 13/4 (subset) | | 0 | | no or little effect |

Choice: drag 20 mm (same FN reduction as regrip, no extra pad motion). Remaining FN on tuning seeds:
slip_push_weak 47103/47104 — true node gap 8-10 mm but the visible kerf stays < 2.5 mm (support half moves ~4 mm).

#### Held-out seeds 47200-47241 — SM full episodes, paired (`sm_holdout/`)
Same seed, same code, only the probe differs. Before the first verify the runs are identical (0/42 first-probe
states differ in truth), so the first-probe confusion is paired.

| probe | SM success | first probe TP/FN/FP/TN | all probes TP/FN/FP/TN |
|---|---|---|---|
| v3 (10 mm) | 33/42 | 27/8/1/3 | 33/19/1/3 |
| drag 20 mm | **36/42** | 32/3/**0**/4 | 36/6/**0**/6 |

Per class (success v3 -> drag20; full table `sm_holdout/summary.md`): S1 normal 20/20 -> 20/20 (probe FN 7 -> 1,
mean cut strokes 1.40 -> 1.10); slip_push_weak 3/4 -> 4/4 (RELEASED_UNVERIFIED removed); slip_push_strong 4/4 -> 4/4;
bump_after_cut 3/4 -> 3/4; push_occlusion_sync 2/3 -> 3/3; stiffness_ood 1/4 -> 2/4 (v3 FP at 47235: 17 % cut,
kerf open, follow 0.023 -> released uncut; drag 20 mm: follow 0.092 -> NOT separated -> re-cut -> success);
shape_ood 0/3 -> 0/3 (TISSUE_SLIP / RECOVER_RETRACT_PATH_BLOCKED = A4, v4_w6).
#### Held-out partial cuts 47380-47396 — probe lab, paired (`lab/holdout_neg/`, `lab/holdout_neg_confusion.md`)
17 states (the three 3 mm bottom-clearance runs cut through -> 3 separated, 14 partial):

| variant | TP | FN | FP | TN |
|---|---|---|---|---|
| v3 (10 mm) | 0 | 3 | 1 (47387: 52 % cut, follow 0.027) | 13 |
| drag 20 mm | 2 | 1 | 1 (47389: 5 mm bottom hinge, 99 % cut, follow 0.029; v3 there 0.044) | 13 |

**False positives over all held-out data (SM first+later probes and lab): v3 2, drag 20 mm 1** — not more, but
one NEW case (47389) that v3 got right. The FP guard is still the 0.03 follow ratio; a nearly severed piece hinged
at the bottom barely pulls the free half, at either drag distance. Reported as a remaining limitation.

### Not fixed (honest list)
- bump_after_cut 47229 (both probes): the bump lands during the first probe (free half "follows", ratio -6: a
  correct cautious NO); the retry then re-cuts the old executed line although the meat was shoved -> kerf closed,
  RELEASED_UNVERIFIED. Retry-after-disturbance, not probe motion.
- slip_push_weak tuning 47103/47104: real gap but visible kerf closed (pad slides; more drag does not move it).
- The partial-cut negatives are synthetic (early stop / bottom hinge); v3's two real FPs are partial cuts of that
  kind. held-out: one FP each for v3 (47387) and drag 20 mm (47389).

## A4（`evidence/v4/dev/v4_w6/README.md`）

## v4_w6 — A4 hold / recover (dev evidence)
Method change: commit c6af24c (`skills.py` do_cut: lateral seam tracking frozen once the blade reference is
`EMBED_DEPTH` = 4 mm below the observed surface). Mechanism, decisions and all tables: `workers/v4/v4_w6_STATUS.md`.

- `tune/base`, `tune/ER`: tuning seeds 47400–47411 (SM). base = master 756abc8. ER = dev toggle W6_VARIANT=ER
  (WIP commit d28a1f6): the same freeze as c6af24c plus an alternative recover-retract path (R) that was never
  triggered (every recover_log retract_path is the plain straight-up 'confirmed'), so ER behaves as c6af24c.
  ER console.txt contain `W6DIAG` lines: a diagnostic print of the observed shift, the knife lateral reference and the
  simulator-truth node-mean shift (truth printed only, never used by the method).
- `holdout/base`, `holdout/final`: held-out seeds 47600–47609 (SM), final = c6af24c. Reported only, not tuned on.
- Per episode: result.json, config.json, console.txt. timeseries.csv.gz (42 MB) kept outside git in
  `~/Documents/chicken_cutting/data_v4/w6/` (same layout).
- Tables: `scripts/v4_w6_summary.py <root> base,ER` and `scripts/v4_w6_slipdetail.py <root> base,ER <kinds>`
  (the slip-detail script reads simulator truth offline only).

# 附录 R2-C — DP 第 2 轮选择（v4_w3，`evidence/v4/dp/SELECTED.md` @ 7a0a53a 原文）
## DP selection, round 2 (v4) — mechanical application of evidence/v3/dp/SELECTION_RULE.md (scripts/v4_dp_select.py)

Generated 2026-12-07 02:56 EST. Validation rollouts: seeds 30500–30519 (20 scenes), candidates best + last. v3 candidates take part with their v3 validation results (identical code). On equal validation successes the v3 candidate is kept (v4 BRIEF).

### DPstate: SELECTED DPstate_V0 best @ 55000 (v3; validation 17/20, val denoising loss 0.001253)
- checkpoint: `/home/steven/Documents/chicken_cutting/data_v3/dp/full/DPstate_V0/best.pt`
- sha256: `2f8dc90d86d5ffdecb7eae4b3474d1aafa3fb15a6794e4b681472076fccbd1e1`

| rank | run | round | candidate | iter | val successes /20 | val denoise loss |
|---:|---|---|---|---:|---:|---:|
| 1 | DPstate_V0 | v3 | best | 55000 | 17 | 0.001253 |
| 2 | DPstate_V0 | v3 | last | 65000 | 16 | 0.001297 |
| 3 | DPstate_V3 | v4 | best | 61000 | 16 | 0.001191 |
| 4 | DPstate_V3 | v4 | last | 71000 | 11 | 0.001204 |
| 5 | DPstate_V1 | v3 | last | 65000 | 10 | 0.001349 |
| 6 | DPstate_V1 | v3 | best | 55000 | 7 | 0.001338 |

### DPimage: SELECTED DPimage_V2c best @ 116000 (v4; validation 20/20, val denoising loss 0.001154)
- checkpoint: `/home/steven/Documents/chicken_cutting/data_v4/dp/full/DPimage_V2c/best.pt`
- sha256: `ca86f56cf294cf3cff3d6a06f74a1862dd694826af630bac9d1acb891eb37da4`

| rank | run | round | candidate | iter | val successes /20 | val denoise loss |
|---:|---|---|---|---:|---:|---:|
| 1 | DPimage_V2c | v4 | best | 116000 | 20 | 0.001154 |
| 2 | DPimage_V2c | v4 | last | 126000 | 20 | 0.001192 |
| 3 | DPimage_V2 | v3 | best | 69000 | 18 | 0.001463 |
| 4 | DPimage_V0 | v3 | last | 72000 | 5 | 0.001581 |
| 5 | DPimage_V0 | v3 | best | 71000 | 2 | 0.001586 |

### ADDITIONAL variant (does not replace a main baseline) DPimage_P2: last @ 40000 (validation 19/20)
- checkpoint: `/home/steven/Documents/chicken_cutting/data_v4/dp/full/DPimage_P2/final.pt`
- sha256: `714e0ac4d6d3818b287520735d6ffa72e3b029931bf0ec38c1b0b6dd40989042` (SELECTED.json key `DPimage_pert`)

- last @ 40000: 19/20, loss 0.000935
- best @ 36000: 19/20, loss 0.000938
