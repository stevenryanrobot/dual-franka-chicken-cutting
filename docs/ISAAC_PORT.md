# Isaac Sim 移植设计（未实现/未执行）

当前可运行后端只有 MuJoCo。这个文件定义移植工作，不是一个伪装成可运行后端的空类。

## 为什么先交付 MuJoCo

MuJoCo 在当前环境可安装并实际验证动力学、相机、力传感器和回归测试。Isaac 的具体发行版、GPU、驱动、Python 入口及资产路径需要在目标 Linux 上确认。不能把普通 deformable body 的支持等同于现成的任意软组织切割。

## 两种移植范围

**A：保持相同材料替代模型。** 在 Isaac 内构建两个 Panda、工具、相机、接触地面和组织颗粒；每个颗粒平动，禁止旋转或保持对应的自由度约束。Python/扩展逐物理步计算与 MuJoCo 相同的内部弹簧、切割功和不可逆损伤，并将等大反向的力/力矩施加到实际 actor。优先保证同一材料模型、同一控制器和同一测试，适合比较引擎差异。

**B：换成 FEM/可变形体 + 连接失效。** 两个软体区域通过可释放的连接表示切面，必须确认当前 PhysX/Isaac 版本是否支持所需连接粒度、运行时释放和传感器归因。此路线是新的材料模型，不能直接沿用 MuJoCo 的标定或性能结论。任意拓扑切割还需要额外算法/引擎能力。

## 适配器应覆盖的契约

| 当前职责 | Isaac 实现必须提供的行为 |
|---|---|
| scene | 两个关节驱动 articulation、刚性工具、相机和碰撞过滤 |
| step | 固定物理步长、清零/累加外力、动态积分、失败报告 |
| nodes | 实际颗粒位置/速度，只有材料计算和 evaluator 可访问 |
| sensor | 腕部六维 wrench、局部到世界旋转、静态偏置扣除 |
| arm | FK、Jacobian 或等价 IK、关节范围、位置目标接口 |
| render | RGB、米为单位的深度、相机内参和位姿 |
| safety | 真实碰撞事件、力上限、非有限状态、超时 |
| logging | 与当前 CSV/JSON 一致的坐标、单位、种子和指标定义 |

MuJoCo 的 `xfrc_applied`、`MjData`、`mj_jacSite` 不能机械翻译成一个名称相似的 Isaac API。先用安装版本自带的示例核实 articulation 外力、关节传感器、相机深度和回调生命周期；不要在导入 `SimulationApp` 前提前初始化依赖渲染的扩展。

## 验收顺序

1. 空场景和单 Panda 无碰撞运动；检查控制接口输入单位。
2. 刀具根部施加已知世界方向载荷；验证静态偏置、力符号和偏心力矩。
3. 单材料试块静置 5 秒；弹簧力/力矩平衡、零运动不损伤、步长减半。
4. 单刀具真实动态切割，不得由目标位置驱动损伤。
5. 双臂完整轨迹预检、压持力闭环、切割和撤离。
6. RGB-D 坐标误差、标记遮挡、安全停止。
7. 使用与 MuJoCo 相同的配置集合跑实验，单独记录 Isaac 版本和差异。

通过以上步骤前，报告里将 Isaac 一栏保持 `NOT_IMPLEMENTED / NOT_TESTED`。

## 实测结果（Isaac Sim 5.1.0）

2026-12-02，cut_w1 执行。Isaac Sim `5.1.0-rc.19+release.26219`（~/isaacsim 独立版，headless，PhysX 5 CPU、TGS、dt=1 ms），RTX 4090，Python 3.11.13。实现为**方案 A**：代码在 `src/dualcut/isaac/`（`usd_build.py` 场景、`kinematics.py`、`backend.py` 适配器），脚本/结果在 `isaac/`，运行说明见 `isaac/README.md`。材料直接 `from dualcut.tissue import Tissue`（含管家 6556e02 的弹塑性过程区），控制/技能/视觉直接用 `dualcut.skills.SkillExecutor`、`dualcut.agent.RulePlanner`、`dualcut.control.Admittance`、`dualcut.vision`，未复制。

| 阶段 | 结果 | 证据 | 要点 |
|---|---|---|---|
| 1 空场景 + 单 Panda | PASS | `isaac/results/stage1.json` | 两台 Panda 是 USD/PhysX articulation（7 个 revolute 驱动 + 固定刀具 link），由同一 Menagerie MJCF 构建；PhysX link 位姿与 MJCF 运动学模型差 <1 µm；关节目标单位 rad；重力补偿保持漂移 0；笛卡尔移动终点误差 0.23 mm；无禁止接触 |
| 2 已知载荷 / 腕部传感器 | PASS | `isaac/results/stage2.json` | 传感器 API：`omni.physics.tensors ArticulationView.get_link_incoming_joint_force()` 的刀具 link 行（固定安装关节子坐标系放在腕部法兰、刀具朝向），转世界系、扣静态偏置，contact = bias − measured。静态偏置 = 刀具重量 1.7658 N；±z/x/y 载荷误差 <1e-5，符号全对；偏心力矩误差 ≤0.3 mN·m；卸载回零。载荷施加：`ArticulationView.apply_forces_and_torques_at_position` |
| 3 材料试块静置 5 s | PASS | `isaac/results/stage3.json` | 126 个 PhysX 刚体球（锁转动）；1 s 后质心漂移 2 nm，下沉 0.27 mm，无断裂；内力合力/合力矩 ~1e-16；静止虚拟刀在过程区内启用切割→零损伤；步长减半最终节点位置差 4 µm |
| 4 单刀真实动态切割 | PASS | `isaac/results/stage4.json` | 刀只由关节位置目标驱动（IK 伺服 + 力导纳进给 + 锯切）；1/0.5 ms 都完全切开，峰值腕力 2.220/2.235 N（差 0.65%），分离时间 5.51/5.51 s；刀静止在过程区 2 s 断裂功 0；所有损伤增量步都有断裂功和 ≥3 mm/s 刀速 |
| 5 双臂完整轨迹 | PASS | `isaac/results/stage5_oracle_dt0.001_seed0.json` | observe→stabilize→align→cut→retract→verify→release 全部 OK；左臂读自己腕部传感器做导纳压持，切割期间压板力 1.000 N；完全切开；峰值刀力 1.85 N |
| 6 RGB-D / 遮挡 / 安全停止 | PASS | `isaac/results/stage6.json` + png | RTX 相机（与 MuJoCo `top` 同位姿/fovy）rgb + distance_to_image_plane 经原 `dualcut.vision`：切线横向误差 0.8 mm，表面高度 1.1 mm，砧板深度中位误差 0.3 µm；标记遮挡→OBSERVATION_UNCERTAIN；切割中 15 N 外力→KNIFE_OVERLOAD 停止进给；预检拒绝砧板以下目标；绕过规划把刀压向砧板→PhysX contact report 触发 FORBIDDEN_CONTACT（穿透 <1 µm） |
| 7 与 MuJoCo 同配置对比 | PASS（定性一致，定量有差异） | `isaac/results/stage7.json`, `stage7.md` | configs/default、half_step、noisy、stiffer（oracle）+ default RGB-D（vision_probe 验证）两引擎全部完成切割且结果一致。Isaac − MuJoCo：峰值刀力 −19%（default/half/noisy）、+8%（stiffer）、+14%（rgbd）；切割期刀 Fz 均值 −12%；完全分离时间 −3%~−5%；压板力均值 0%；压板峰值力在 Isaac 对步长敏感（半步 +30%） |

视频：`~/Documents/chicken_cutting/videos/isaac_dual_arm_cut_oracle.mp4`（v1，oracle；叠加只显示瞬时 Fz，视角被压板挡住切口，已由 v2 取代）、`isaac_dual_arm_cut_rgbd_vision_probe.mp4`（v2，RGB-D + vision_probe 验证；沿切缝从 +x 端斜上方看；叠加 knife |F|、Fz、pad |F| 与实时力曲线；COMPLETE 之后有标明“仅展示”的压板拖开步骤：压板目标侧移 30 mm，两半顶部相对间隙 2→33 mm、底部 2→13 mm；抬起后被拖半块弹性回弹，因压板与砧板对组织摩擦相同（combine max 0.8），底部被砧板摩擦拖住、半块主要是剪切），均为真实动态仿真。v2 运行本身 `isaac/results/stage5_rgbd_video_dt0.001_seed0.json` PASS。

### 力审计（管家更新 3，Mac 端验收意见）

问题：v1 视频切割阶段 knife Fz 只有 0.00~0.08 N。证据 `isaac/results/force_audit.json`（脚本 `isaac/force_audit.py`，与 MuJoCo `evidence/acceptance_v2/oracle_nominal/timeseries.csv` 对比，切割阶段）：

| 量 | MuJoCo oracle_nominal | Isaac oracle (v1 同一运行) | Isaac rgbd (v2) |
|---|---|---|---|
| wrist |F| 均值 / 最大 (N) | 0.376 / 2.131 | 0.332 / 1.851 | 0.345 / 2.135 |
| wrist Fz 均值 / 最大 (N) | 0.312 / 2.130 | 0.273 / 1.843 | 0.285 / 2.134 |
| |F|<0.1 N 样本占比 | 59% | 62% | 61% |
| wrist Fz − material Fz 最大偏差 (N) / 相关 | 0.044 / 0.9989 | 0.025 / 0.9997 | 0.024 / 0.9997 |
| 全断后 wrist |F| 均值 (N) | 0.046 | 0.035 | 0.036 |
| 主要力峰 (>1.3 N) | 3 | 3 | 3 |

结论：过程区反力确实施加到刀 link 并被腕部传感器读到（逐样本跟随材料模型力；v2 分量最大值 |Fx|（沿切缝/锯切方向）0.73 N、|Fy|（垂直切缝）0.03 N、|Fz| 2.13 N，|F|−|Fz| ≤0.28 N；静态偏置只有刀具重量 1.7658 N，v2 运行 JSON 记录了偏置向量）。低值是共享材料模型的性质，两引擎一致：过程区半宽 8 mm < 节点行距 15 mm，行间几乎无阻力，只有几次短力峰；全断后无材料可切 ≈0。v1 叠加只显示帧时刻的 Fz，多数帧落在峰之间。

### 与 MuJoCo 的实现差异 / 简化（如实列出）

- **Panda 导入**：Isaac MJCF 导入器在 Menagerie 网格上崩溃（`Failed to open layer .../link1_tmp/link1.tmp.usd`，并往 assets/ 写临时目录，已清理），因此用 USD Physics/PhysX schema 直接从同一 MJCF 建 articulation：质量/惯量（主轴分解）、关节范围、Menagerie 执行器 kp/kv（+关节阻尼）、力限、armature 0.1；碰撞网格 convexHull。
- **材料用速度**：采用 `velocity_source='displacement'`，即节点和刀 TCP 的 (x_{n+1}−x_n)/dt（PhysX 实际积分的速度，同一时刻）。按管家指令先用了 PhysX 报告速度：切割能收敛，但受载静止的刀具报告 0.5–1.5 mm/s 速度、静置节点报告 0.76 mm/s（位移为 0；`isaac/results/probe_velocity.json`），0.5 ms 下“刀静止在过程区”产生 2.3e-4 J 断裂功（`stage4_physxvel_dt0.0005.json` FAIL）。两种模式都保留可切换。
- **碰撞**：碰撞组复刻 contype/conaffinity（组织不自碰、不碰刀片；刀只通过过程区模型作用于组织）。运行时看门狗是真实 PhysX contact report；规划预检 `check_pose` 只是运动学代理（刀具低于砧板面、两臂远端 link 距离 <6 cm），不是完整碰撞查询。
- **重力补偿**：`get_gravity_compensation_forces + get_coriolis_and_centrifugal_compensation_forces` 写关节驱动力（不经传感器路径）。
- **相机**：RTX 默认 DLSS 时间累积，场景变化约 20 帧才收敛（`isaac/probe/probe_occl_aa0.log`）；关闭 AA，感知帧在新物理状态下渲染 12 次再读（渲染不推进物理）。视频帧只渲染 3 次，有轻微运动模糊。
- **接触模型**：PhysX 硬接触（friction combine max）vs MuJoCo 软约束 solref .006，这是两引擎峰值力差异的主要候选原因之一，未做标定对齐。
- **环境**：本机 ~/isaacsim 的 torch/psutil/typing_extensions 已被移除，通过 `isaac/run_isaac.sh` 私有 overlay 提供（未修改共享安装）。
