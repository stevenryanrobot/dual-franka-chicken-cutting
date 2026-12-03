# v2 验证 — knife_6 法兰安装 + 鸡胸肉组织（路径 A）（2026-12-02）

默认配置：`tissue_model=fillet`、`knife_model=knife6`、dt 0.5 ms。所有材料参数是合成值，没有真实鸡肉标定。进度与完整问题记录：`~/Documents/chicken_cutting/STATUS_v2.md`。

## v2-A 模型
- 刀：RoboCasa knife_6（CC BY 4.0）×0.30 仅显示；ISO 9409-1-A50 法兰 + 斜支架 + 夹块刚性安装；碰撞 3 段 2.8 mm 薄刃盒 + 刀柄/支架盒；TCP = 刃口工作直段中点。腕部偏置 = 工具重量（误差 <1e-4 N），IK 875 位姿 100% 可达。
- 鸡胸：程序化（UTA 数据集下载被拒）16.5×8.0×2.3 cm，334 节点 / 1618 四面体 / 2121 条可损伤连接，体积项，纤维各向异性（k×2、Gc×3），刀刃面扫掠过程区（无预设切面），刀侧面接触，连通分量分离判定（≥2 块且各 ≥15% 质量）。
- 过程区刚度按节点显式稳定界限封顶；1 ms 对该模型过粗（静止刀抖振做功 / 切割行为与细步长不一致），故默认 0.5 ms。

## v2-B 自动测试
`MUJOCO_GL=egl python -m pytest -q`：75 passed。鸡胸专项（tests/test_fillet.py，16 项）：力/力矩平衡、阻尼耗散、零运动不损伤（运动学 + 动态 1 ms/0.5 ms）、刀不经过不损伤、切口跟随刀（偏 1 cm、斜 10°）、各向异性、体积保持/反转、连通分量（含未切透与小碎块负例）、静置 5 s、压板遮挡不偏切线、'未分离'后重切沿已执行切线。

## v2-C 端到端（evidence/v2/）
| 套件 | 结果 |
|---|---|
| acceptance_fillet（13 场景 + 步长） | 13/13 成功（oracle/rgbd 名义、固定速度、力噪声、5 个位置扰动、Gc 10/22）。步长门槛 15%：0.5↔0.25 ms 峰值 6.5%、时长 5.2% **PASS**；0.25↔0.125 ms 峰值 21.6% **FAIL** → ACCEPTANCE.json `passed: false` |
| 任务书 1/0.5/0.25 ms | 峰值 2.587 / 2.590 / 2.421 N（0.1% / 6.5%）；1 ms 时长 54.9 s vs 30.4 s（+80%，切割中滑移→recover→重切），信息性 |
| acceptance_legacy_box | 旧方块回归 PASS |
| verify_confusion_fillet（26 次，评估种子 500–543） | TP 12 / FP 0 / FN 0 / TN 14（完整切割 12、短切 8、高韧 2、底部留铰链 4） |
| recover_fillet（8 场景） | 7/8 符合预期：遮挡 2.5 s/6 s → recover → 完成；持续遮挡 → 安全中止；推动 2.5 N early/late 完成；3.5 N 推出工作区 → 安全中止；刀超载 → 只中止。**slip_push_2.5N_seed501 未完成**：推动后两半已分离但被压合（可见切缝 0.3–0.4 mm），vision_probe 三次都保守地判'未分离'（沿原切线重切，无额外肉条）→ TASK_NOT_COMPLETED |
| 连续阻力 | 刀在肉内的切割样本中材料阻力 <0.1 N 的占 0%（中位 1.3–1.5 N） |
| 峰值刀腕力 | 名义 2.4–2.6 N（全部为材料力；之前 5 N 的无接触惯性尖峰已查明并修复） |

失败与限制（照实）：
- 0.25↔0.125 ms 峰值不收敛：0.125 ms 时有 0.375 ms 长的连接屈服/断裂瞬态（材料力 1.7→2.86 N），0.25 ms 分辨不出；100 Hz 记录的力相差 3.6%。见 evidence/v2/step_convergence/。
- vision_probe 的切缝判据对'已分离但两半被压合'看不见：MuJoCo recover seed501 由此 TASK_NOT_COMPLETED；Isaac（PhysX 静摩擦，两半不自行张开，切缝 1.1–1.75 mm）名义 rgbd 回合第一次 probe 也是假阴性。阈值 2.5 mm 只在 MuJoCo 调参种子上选定，没有为评估集或 Isaac 改动。假阴性的代价是沿原切线重切或任务未完成，不会误报成功。
- 在修这类重切的过程中发现并修复了 4 个技能层问题（重切重新估计出新切线、已执行切线取自漂移的观测、probe 未压实就拖且回程把支撑块推过切线、重新压持时压着横移），否则重切会多切出肉条；详见 STATUS_v2 问题 10、11。
- 被替代 / 作废的评测都保留并附说明：evidence/v2/INVALID_ran_legacy_box（默认值没切换成功，实际跑的是方块）、superseded_pre_perception_fix、superseded_pre_kerf_cue、superseded_pre_dt_fix、superseded_pre_retry_fix、superseded_pre_probe_regrasp_fix。最终结果由提交 d097b03 的源码产生（evidence 提交 02baf5f）。
- 没有组织自接触；参数未标定；鸡胸外形是程序化的。

## v2-D Isaac Sim
由 cut_w3 完成（Isaac Sim 5.1.0，PhysX CPU；详细见 docs/ISAAC_PORT.md v2 节、isaac/results/v2_ef_compare.md）。同一 dualcut 源码（FilletTissue 力注入到 334 个刚体颗粒），USD 场景由编译后的 MuJoCo v2 场景逐 body/geom 生成。
| 项 | 结果 |
|---|---|
| 场景同步 | FK/TCP 与 MuJoCo 差 ≤1.1 µm；knife_6 视觉网格无 collider，碰撞同 MuJoCo |
| 静置 5 s | PASS（1/0.5 ms），漂移 ≤18 µm，无损伤 |
| 已知载荷/偏置 | PASS：偏置 3.6297/2.2563 N 与 MuJoCo 相同，力误差 <1e-5 N |
| 单刀切割 | PASS（1/0.5/0.25 ms）：静止刀在过程区 2 s 断裂功 0；损伤增量=断裂功；峰值 2.63/2.56/2.20 N |
| 双臂完整任务 | oracle 1/0.5/0.25 ms 全 PASS（0.5 ms：25.0 s，峰值 2.80 N，压板 Fz 1.003±0.016 N）；**rgbd 0.5 ms（d097b03）PASS**：第一次 probe 假阴性（切缝 1.9 mm）→ 沿原切线重切 → 第二次 2.8 mm 判分离，49.7 s，正好两块 62/38 % |
| 步长减半（15 % 门槛） | PASS：双臂 0.5→0.25 ms 7.6 %、1→0.5 ms 4.8 %；单刀 14.4 %、2.6 % |
| 与 MuJoCo 对比 | oracle 峰值刀力 Isaac +3.5/+8.3/+7.0 %；压板 Fz 差 ≤6 mN；Isaac 切穿快 4–6 s（PhysX 静摩擦 vs MuJoCo 软接触蠕滑，未标定） |
| 外观 | 动态鸡胸网格（表皮/切面两材质）写入 USD，与 MeatRenderer 差 1.5e-8 m；无跨块橡皮筋三角形 |

限制：同配置两次 rgbd 运行不逐位一致（RTX 感知帧）；lens_occluder 扰动未移植；articulation 自碰撞关闭；切缝判据在 PhysX 下偏保守（两半不自行张开）。

## v2-E 视频（~/Documents/chicken_cutting/videos/v2/，每个都有 .txt）
- `mujoco_knife6_chicken_rgbd_force_full_cut_two_views.mp4`：MuJoCo 完整切割，斜视全景 + 刀入肉近景。
- `mujoco_knife6_chicken_recover_slip_push_then_full_cut.mp4`：推动扰动 → recover → 完成。
- `isaac_knife6_chicken_full_cut_two_views.mp4`：Isaac 完整任务（d097b03），斜视全景 + 刃口入肉近景，含第一次 probe 假阴性后的沿原线重切。
- `mujoco_vs_isaac_knife6_chicken_side_by_side.mp4`：两引擎并排（独立运行、按开始时刻对齐）。
- `PREVIEW_mujoco_knife6_chicken_breast_appearance.mp4`：早期外观预览（已被取代）。

---

# 实际验证记录 — DexLab 复现与修复（2026-12-02）

本节是在 DexLab（Linux 6.11, Python 3.12.3, MuJoCo 4.1.0, RTX 4090 EGL, 32 核）上的实测结果。原 CodeX 环境的记录保留在文末「附录：原始记录」，未删改。

## A. 基线复现（修改源码前，commit 8fe8772）

| 命令 | 结果 |
|---|---|
| `dualcut doctor` | OK（无 OPENAI_API_KEY） |
| `bash scripts/run_smoke.sh` | 29 passed（非渲染）+ oracle 任务成功，峰值 2.2077 N |
| `MUJOCO_GL=egl python -m pytest -q` | 30 passed |
| oracle episode，dt=0.5 ms | 成功，峰值 1.7458 N（与原记录逐位一致） |
| `dualcut run --vision rgbd --video` | 成功，峰值 2.059 N（原记录 1.851 N；混沌敏感，见 B） |

证据：`evidence/dexlab_baseline/`。

## B. 物理步长收敛：已修复

**根因（已用逐物理步记录证实）**：刀-组织过程区阻力是速度方向型（刚塑性、与速率无关）定律，被显式地施加到质量 1.6 g 的节点上。一步的冲量就让节点对的相对速度反号，下一步阻力消失，于是出现周期 2·dt 的开/关抖振；记录到的峰值是"开"那一拍的采样，随 dt 改变。另一个次要问题：刀速取上一拍位置差分，节点速度取积分后的 qvel，两者不在同一时刻。

**修复（未改阈值、未滤峰值）**：
1. `Simulation.step` 改为 `mj_step1` → 同一时刻读节点位置/速度、刀 TCP 位置与 TCP 处真实速度（`mj_objectVelocity`）→ 算力写入 `xfrc_applied` → `mj_step2`。
2. `Tissue.cutting_forces` 改为弹塑性回映过程区：缩放坐标下 τ=(f_x/√s, f_z)，η=(√s·dx, dz)，弹性 τ=−k·η，屈服 |τ|≤M，单侧（只阻挡向下）。稳态滑移时与原定律完全相同，k→∞ 时回到原刚塑性定律；断裂能只计塑性耗散，过程区弹性能可恢复（`process_zone_energy()`）。新配置项 `process_stiffness = 1000 N/m`（弹性滑移 ≈ 0.3 mm）。两个能量契约单元测试相应加严为"刀做功 = 断裂能 + 过程区储能 + 非负 O(dt) 数值耗散（<1%）"。

| 物理步长 | 修复前 峰值 N / 完成 s | 修复后 峰值 N / 完成 s |
|---|---|---|
| 1.00 ms | 2.2077 / 24.66 | 2.2829 / 25.71 |
| 0.50 ms | 1.7458 / 25.39 | 2.2910 / 25.71 |
| 0.25 ms | 2.0810 / 25.29 | 2.2952 / 25.70 |
| 1 vs 0.5 ms 峰值差 | **20.9 %（FAIL）** | **0.35 %（PASS）** |

三种步长的力曲线逐拍重合，断裂发生在同一时刻（图 `evidence/dt_convergence/convergence_before_after.png`）。完整验收重跑：`evidence/acceptance_v2`（仅修复后）与 `evidence/acceptance_v3`（含 C/D 全部改动的最终代码）均 12/12 + 两个步长门 PASS，`acceptance.py --full` 退出码 0。修复后位置扰动 100–104 的峰值几乎相同（1.965–1.970 N），因为过程不再混沌；原记录中 1.68–2.27 N 的离散主要来自抖振。

## C. 撤刀后 RGB-D 视觉分离判定（vision_probe）

rgbd 模式下 `verify` 不再读断裂图：刀撤离后，压板把它压住的那半块按 3 N 压紧、沿切面法向拖开 10 mm 再放回；感知相机 RGB-D 在拖动前后提取另一半上的青色标记点（两次稳健直线拟合去掉杂散像素），沿切线分 3 个等点数段，取最大 |跟随比|（标记法向位移 / 压板位移）。< 0.03 判为分离。只用相机输出、标定与机器人自身状态。阈值只用开发种子 0 选定。上层工具结果只含视觉判断，断裂图真值仅写入 `verify_log` 供离线评估。oracle 模式仍为 `oracle_graph`，并如实标注。

混淆矩阵（`scripts/verify_confusion.py`，评估种子 500–550，每次 max_recoveries=0 只判一次）：

| | 真值：已分离 | 真值：未分离 |
|---|---:|---:|
| 视觉：分离 | TP 13 | FP 0 |
| 视觉：未分离 | FN 0 | TN 16 |

负例全部是物理产生的"未切透"：提前停刀（0/33/67 % 断开）、材料过硬（Gc 60/80）、刀刃过短（端部 6 条连接完好）、关闭偏航对齐的消融（只剩一端 3 条连接，断开 86 %）。正例最大跟随比 0.021，负例最小 0.106；正例余量不大，需在更多场景下继续观察。证据 `evidence/verify_confusion_v2/CONFUSION.md`。

开发中发现并修复：滑移后组织转了约 5°，旧代码只沿世界 x 锯切，导致一端未切透，且旧的中值判据出现假阳性。现在 stabilize/align/cut 按视觉观测的切线方向对齐（刀与压板绕 z 转），视觉标记偏移沿切面法向扣除，并改为分段判据。消融 `align_yaw=0` 保留用来生成负例。另修复切割开始时参考点可能跳变（重新观测中心被刀遮挡偏移 2 cm → 惯性尖峰 11.5 N）：xy 参考限速 60 mm/s。

## D. 显式 recover 技能

故障时立即停止进刀（过程区关闭、退出切割循环）。只对 `OBSERVATION_UNCERTAIN / TISSUE_SLIP / LATERAL_DEVIATION` 提供 `recover`，且受 `max_recoveries` 预算限制。流程：沿竖直方向撤离路径逐点 IK + 碰撞预检（被挡则拒绝移动）→ 撤刀并停放到 +y 侧 → RGB-D 重新观测（最多 6 次，每次间隔 1 s，压板持续压持）→ 压板抬起，按新观测位置/偏航重新压持（力闭环）→ STABILIZED，由规划器继续 align/cut。碰撞、超载、关节限位、非有限状态、规划失败只允许 `abort`，abort 不做盲目撤退。扰动注入通过配置声明（`dist_*`，默认关闭）。

| 场景 | 期望 | 结果 |
|---|---|---|
| 标记遮挡 2.5 s / 6 s | recover → 完成 | 完成，vision_verified |
| 侧推 3.5 N（t=13 s、16 s、seed 501 带偏航） | recover → 完成 | 完成，vision_verified |
| 持续遮挡 | recover 安全失败 → 中止 | ABORT：RECOVER_FAILED |
| 侧推 5 N（组织被推出工作区） | recover 安全失败 → 中止 | ABORT：RECOVER_FAILED |
| 刀具外力 15 N 超载 | 不提供 recover → 中止 | ABORT：KNIFE_OVERLOAD |

证据 `evidence/recover_scenarios/RECOVER.md`。新增测试 `tests/test_recover_verify.py`（恢复门控、预算、偏航、稳健拟合、参考限速、遮挡恢复端到端）；全量 `pytest` **42 passed**。

## E. 视频

`~/Documents/chicken_cutting/videos/`（H.264 1280×720，25 fps，视频 1 秒 = 仿真 1 秒，每个视频旁有一行 .txt 说明和 .json 运行摘要）：
- `mujoco_rgbd_force_full_cut_vision_verified.mp4`：RGB-D + 力反馈完整切割，vision_verified；最后 ~8 s 是 COMPLETE 之后的展示步骤（压板把它那半块拉开 30 mm）。
- `mujoco_recover_slip_push_then_full_cut.mp4`：滑移 → recover → 切透。
- `mujoco_recover_marker_occlusion_then_full_cut.mp4`：标记遮挡 → recover → 切透。
- `isaac_dual_arm_cut_rgbd_vision_probe.mp4`：Isaac 后端，见 G 节。
展示视角里两半颜色不同只是为了看得清，感知相机不变；画面上的断裂比例来自评估器，不进入控制。

## F. 规模实验（§13）

`python scripts/formal_experiment.py`：全部 RGB-D、规则规划器，同一材料、力限幅、视觉输入和种子；所有组共用同一安全 watchdog。nominal = seeds 200–229（位置抖动 4 mm）；扰动 = seeds 300–329（位置 4 mm、偏航 ±0.08 rad、力噪声 0.05 N、Gc ∈ [8,18]，并在 t∈[12,17] s 注入一次扰动：标记遮挡 2–4 s 或 3.5 N 侧推 0.4 s，按种子确定）。A=固定进刀 + 规则顺序（不恢复），B=力反馈 + 规则顺序（不恢复），C=力反馈 + 规则 + recover（≤2 次），D=力反馈 + GPT → **BLOCKED**（未运行，未替代）。失败全部保留。

**v1（预先冻结，主结果）** `evidence/formal_v1/`：

| 组 | nominal | 扰动 |
|---|---:|---:|
| A 固定速度 | 30/30 | 5/30 |
| B 力反馈 | 30/30 | 0/30 |
| C 力反馈 + recover | 30/30 | **23/30（目标 ≥24，未达到）** |

C 的 7 次失败全部是侧推之后 RECOVER_FAILED（标记无法重新获取）；15 次遮挡扰动全部恢复成功。

**v2（事后版本，同一批种子，需如实看待）** `evidence/formal_v2/`：只用调参种子 1000–1009 诊断（`evidence/tuning_push/`）。侧推失败有两类：组织被推下砧板（无法恢复，中止是正确的），以及组织转过 18–25°，超过视觉模块 ±11.5° 的方向限制。这个限制是为"只沿世界 x 锯切"设计的，现在刀和压板已按观测偏航对齐，所以放宽到 ±27°；同时把 recover 的刀停放位置再挪远一些，给重新压持留出空间（原位置被双臂碰撞预检拒绝，属于安全拒绝）。改动之后重跑：A/B/C nominal 30/30；扰动 A 5/30、B 0/30、**C 25/30**。C 剩下 5 次是组织被推出工作区或推下砧板，属于安全中止。由于 v2 在看过 v1 结果之后才修改并复用同一批测试种子，**不能把 v2 当作无偏统计**；预注册结论仍以 v1 为准。

所有 360 次（v1+v2）均无非有限状态、无允许集合之外的工具调用（REJECTED = 0）、无不允许的碰撞（forbidden_contact_events = 0）。nominal 力峰值均值：固定速度 2.36 N，力反馈 1.97 N（同一材料、同一视觉）。

## G. Isaac Sim 后端

由小兵 cut_w1 实现，管家核对。代码在 `src/dualcut/isaac/`，脚本与结果在 `isaac/`；详细记录见 `docs/ISAAC_PORT.md` 末尾「实测结果（Isaac Sim 5.1.0）」。Isaac Sim 5.1.0 独立版，headless，PhysX CPU TGS，dt = 1 ms。

方案 A：两台 Panda 是关节驱动的 PhysX articulation（从同一 Menagerie MJCF 直接用 USD/PhysX schema 构建，因为自带 MJCF 导入器在这些网格上崩溃）。126 个组织节点是 PhysX 刚体。每个物理步调用同一个 `dualcut.tissue.Tissue.elastic_forces / cutting_forces`，节点力和等大反向的刀具力/力矩通过 `apply_forces_and_torques_at_position` 施加。腕部力/力矩读 `get_link_incoming_joint_force`。SkillExecutor、RulePlanner、导纳控制和视觉代码不改直接运行。`set_dof_positions` 只用于初始化。

| ISAAC_PORT 阶段 | 结果 |
|---|---|
| 1 空场景 + 单 Panda 运动 | PASS |
| 2 刀具已知载荷：偏置、力符号、偏心力矩 | PASS |
| 3 试块静置 5 s、力平衡、零运动不损伤、步长减半 | PASS |
| 4 关节驱动单刀动态切割 | PASS（1 / 0.5 ms 峰值力差 0.65 %） |
| 5 双臂完整任务（压持闭环 1.00 N，完全切开） | PASS |
| 6 RTX RGB-D 横向误差 0.8 mm；遮挡、超载、预检、PhysX 碰撞看门狗 | PASS |
| 7 与 MuJoCo 同配置对比（default / half_step / noisy / stiffer / rgbd+vision_probe） | 两引擎都完成切割；峰值刀力相差 −19 %~+14 %，分离时间相差 −3 %~−5 %，压板力均值一致。是定性一致，没有对接触模型做标定对齐 |

与管家指令不一致的地方（有证据，`isaac/results/probe_velocity.json`）：PhysX 报告的求解后速度不等于它积分位置时用的速度，静止刀具会报告 ~0.7 mm/s，导致过程区产生虚假断裂功（0.5 ms 下 FAIL）。因此节点和刀具都改用同一时刻的位移速度 (x_{n+1}−x_n)/dt。PhysX 速度版本的结果作为证据保留。Isaac 压板峰值力对步长更敏感（半步时 +30 %），尚未深究。

**Mac 端验收意见「Isaac 视频刀力只有 0.00~0.08 N」的结论**：反力确实施加到刀 link，并被腕部传感器读到。腕部 Fz 与材料反力逐样本一致（相关 0.9997，最大偏差 0.025 N）；偏置只扣了刀具重量 1.7658 N。切割期两引擎的力谱相同：MuJoCo 峰值 2.13 N、均值 0.38 N、59 % 样本 < 0.1 N；Isaac 峰值 1.85 N、均值 0.33 N、62 % 样本 < 0.1 N（`evidence/force_audit/`、`isaac/results/force_audit.json`）。低值来自材料模型：过程区半宽 8 mm 小于连接行距 15 mm，行与行之间几乎没有阻力，所以只有 3 个力峰；全部断开后力为 0 是正确的。v1 视频的帧大多落在力峰之间，且叠加只显示 Fz。v2 视频改为显示 |F|，加了实时力曲线和沿切缝方向的视角。

视频：`videos/isaac_dual_arm_cut_rgbd_vision_probe.mp4`（v2：RGB-D + vision_probe；最后是标明"仅展示"的拖开步骤）；`videos/isaac_dual_arm_cut_oracle.mp4`（v1，已被取代）。简化：颗粒之间、刀与组织之间没有几何接触，刀只通过过程区模型作用；皮肤网格只用于渲染。

## H. 阶段状态

| 阶段 | 状态 |
|---|---|
| 环境、机器人资源、源码、启动脚本 | DexLab PASS |
| 材料基本力学与稳定性 | PASS；**步长力峰值收敛 PASS**（0.35 %） |
| 双臂 IK、固定工具、动态执行与碰撞守卫 | 已测试场景 PASS；局部航点+IK+预检，不是通用全局避障 |
| 腕部传感器、力反馈与完整切割 | PASS |
| RGB-D 有标记定位/跟踪（含切线偏航） | 已测试场景 PASS；任意肉块无标记识别未实现 |
| 视觉独立完成判定 | **IMPLEMENTED + 评估**：vision_probe，29 次混淆矩阵 0 误判；oracle 模式仍为 oracle_graph |
| GPT 结构化工具调用代码 | IMPLEMENTED；协议使用 mock 测试 |
| 真实 GPT 服务调用 | **BLOCKED**：DexLab 无 OPENAI_API_KEY；未用 mock 或其他模型冒充 |
| 未切透后的有限重试 | IMPLEMENTED |
| 视觉丢失/滑移后的自动恢复 | **IMPLEMENTED + 扰动场景 8/8 符合预期**；碰撞/超载后保持中止 |
| 30 次 nominal + 30 次扰动正式实验 | **RUN**：v1 nominal 3×30/30，C 扰动 23/30（未达 24）；事后 v2 C 25/30（非无偏）；GPT 组 BLOCKED |
| Isaac Sim 后端 | **IMPLEMENTED（方案 A）**：ISAAC_PORT 阶段 1–7 PASS（阶段 7 为定性一致，峰值力相差 −19%~+14%） |

## I. 仍不能宣称

材料模型的过程区不是连续的（行间几乎无阻力，切割力集中为 3 个峰）、真实鸡肉参数、任意三维软体切割/FEM 精度、组织体积与自接触、刀面-组织全接触（刀刃仍是预设切面的过程区模型）、无标记视觉、真实 GPT 验收。vision_probe 依赖可见标记和一次主动拖动探测，不是被动图像分割。

---

# 附录：原始记录（CodeX 环境）

## 原始记录 — 2026-12-02

**工程可以完成端到端演示；完整实验验收尚未全部通过。** 30 项自动测试通过；12 个集成任务全部完成切割；力峰值的物理步长收敛检查未通过。真实 GPT 服务和目标电脑尚未验证。

本次环境：Linux x86_64，Python 3.12.16，MuJoCo 4.1.0，EGL 无窗口渲染。精确直接依赖版本见 `requirements-tested.txt`。Panda 资源固定 commit 见 `assets/MENAGERIE_COMMIT`。

## 1. 通过的自动测试

`MUJOCO_GL=egl python -m pytest -q`：**30 passed**（记录墙钟约 7.5 秒）。证据：`evidence/pytest_final.txt`。

覆盖：弹簧静态与作用反作用、阻尼耗散、刀具与组织的力/力矩平衡、切割功、损伤单调与面积缩放、无运动/离开材料不损伤、重置、导纳方向/限速、NaN/错误配置、180°姿态误差、严格工具参数、有限重试、mock API 协议、缺少密钥明确阻塞、双臂动态静置、5 秒材料稳定、已知外力、旋转腕部传感器及偏心力矩、IK 不改变执行状态、不可达目标拒绝、非法技能拒绝、RGB-D 定位、注入砧板碰撞停止、超载停止、未断裂不能声称完成。

Mock API 测试不代表真实 OpenAI 服务已经调用。RGB-D 测试使用真实渲染图像和深度，标记本身是已知的实验辅助条件。

## 2. 实际端到端任务

执行 `python scripts/acceptance.py --full --out runs/acceptance_v1`。以下每次都使用真实 MuJoCo 动态执行，末态断裂比例为 1，执行了撤刀和释放。完成验证使用 **oracle_graph**，不可称为 vision_verified。

| 场景 | 感知 | 控制 | 任务完成 | 仿真秒数 | 刀具力范数峰值 N |
|---|---|---|---|---:|---:|
| fixed_speed | oracle | fixed | PASS | 23.97 | 2.120 |
| half_step | oracle | force | PASS | 25.39 | 1.746 |
| material_18.0 | oracle | force | PASS | 24.85 | 2.621 |
| material_8.0 | oracle | force | PASS | 24.71 | 1.403 |
| noise | oracle | force | PASS | 24.67 | 2.197 |
| oracle_nominal | oracle | force | PASS | 24.66 | 2.208 |
| position_100 | rgbd | force | PASS | 25.37 | 1.678 |
| position_101 | rgbd | force | PASS | 25.34 | 1.751 |
| position_102 | rgbd | force | PASS | 25.37 | 1.690 |
| position_103 | rgbd | force | PASS | 25.38 | 1.685 |
| position_104 | rgbd | force | PASS | 25.56 | 2.268 |
| rgbd_nominal | rgbd | force | PASS | 25.45 | 1.851 |

12/12 是小规模回归结果，包含开发 seed 0 和位置扰动 seed 100–104，不是预注册的 30/30 正式统计实验。所有配置、随机种子、日志和成功/失败状态都在 `evidence/acceptance_v1/`，报告未删除失败验收项。

## 3. 未通过的步长检查

| 物理步长 | 完成时间 s | 刀具力范数峰值 N | 完成切割 |
|---|---:|---:|---|
| 1.00 ms | 24.66 | 2.2077 | 是 |
| 0.50 ms | 25.39 | 1.7458 | 是 |
| 0.25 ms（追加诊断） | 25.29 | 2.0810 | 是 |

1 ms 与 0.5 ms 峰值差异为 **20.9%**，高于预设 15% 阈值；完成时间差异在阈值以内。0.25 ms 的补测显示峰值变化不是简单单调趋势，不能靠把默认步长改小就宣称已修复。`ACCEPTANCE.json` 的 `passed` 因而为 false，完整验收命令退出码是 2。

已证实的是任务可执行和检测逻辑有效；尚未证明力峰值数值收敛。显式弹簧/损伤更新、接触积分和锯切相位的耦合是待排查方向，**不是已确认的根因**。在解决之前，不应将力峰值的差异当成可靠的算法优势。

## 4. 演示文件

`evidence/demo/episode.mp4` 为单独执行的 RGB-D + 力反馈流程，仿真时长 25.45 s，真实运行墙钟约 94.6 s。该次刀具力范数峰值 1.851 N，压持力峰值 1.360 N，切割期最大视觉切线横向跟踪误差约 0.60 mm，记录到的不允许碰撞次数为 0。

视频文字中的断裂比例来自评估器；该文字不进入感知相机。`metrics.png` 和 `metrics.pdf` 从实际 CSV 生成。图表力曲线采样 100 Hz；JSON 中力范数峰值取每个物理步，默认 1,000 Hz，未用低通滤波隐藏峰值。

## 5. 阶段状态

| 阶段 | 状态 |
|---|---|
| 环境、机器人资源、源码、启动脚本 | 当前环境 PASS；用户电脑待复现 |
| 材料基本力学与稳定性 | 基础测试 PASS；步长力峰值收敛 FAIL |
| 双臂 IK、固定工具、动态执行与碰撞守卫 | 已测试场景 PASS；不是通用全局避障 |
| 腕部传感器、力反馈与完整切割 | 已测试场景 PASS |
| RGB-D 有标记定位/跟踪 | 已测试场景 PASS；任意肉块视觉识别未实现 |
| 视觉独立完成判定 | NOT_IMPLEMENTED；当前为 oracle_graph |
| GPT 结构化工具调用代码 | IMPLEMENTED；协议使用 mock 测试 |
| 真实 GPT 服务调用 | BLOCKED：无 API key/model；证据在 evidence/api_blocked |
| 未切透后的有限重试 | IMPLEMENTED；上限有单元测试；扰动任务中的复杂恢复未验证 |
| 视觉丢失/明显滑移/碰撞后的自动恢复 | 未实现；当前安全停止 |
| 30 次 nominal + 30 次扰动正式实验 | NOT_RUN |
| Isaac Sim 后端 | NOT_IMPLEMENTED；已提供移植设计 |

## 6. 其他检查

Python 源码与脚本完成 compileall；两个 shell 脚本通过 `bash -n`。`export_scene.py` 生成的 MJCF 在本地重新编译成功：392 自由度、147 bodies。模型通过静态初始化后均使用 ctrl + mj_step 执行；执行路径不使用 qpos 瞬移。

安装脚本需要在用户 Linux 的独立 venv 中再次实际安装；本次依赖安装使用隔离的本地包目录。API 密钥未写入源码和证据。

## 7. 不能宣称的结果

不能声称使用了真实鸡肉辨识参数、任意三维软体切割、FEM 精度、组织体积/自接触完整模型、真实 GPT 已验收、Isaac 已跑通、视觉独立证明切开，或力学性能已经收敛。此版本是可执行的课程研究原型，有明确且可复现的下一步问题。

## 8. 压缩包搬迁检查

压缩包解压到新的目录后，全部 196 个原始文件的 SHA256 与 ZIP CRC 校验通过；使用新目录里的源码和模型重新运行 oracle 完整任务成功（约 24.66 秒仿真时间）。这验证了项目自身没有依赖原始绝对资产路径；Python 依赖仍需在目标电脑安装。最终包另附此次搬迁检查的 JSON，清单随最终文件重新生成。
