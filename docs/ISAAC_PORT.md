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

## v2：knife_6 + 鸡胸 FilletTissue（cut_w3，Isaac Sim 5.1.0）

2026-12-02/03，cut_w3 执行，方案 A。代码 `src/dualcut/isaac/{v2_model.py, mjc2usd.py, backend_v2.py}`，脚本/结果 `isaac/v2_*.py`、`isaac/results/v2_*`，运行说明 `isaac/README.md` 的 v2 节。最终结果都在同一源码状态（8c10813 之后，`git status src` 干净；每个 JSON 记录了 skills/vision/control/fillet_tissue/agent/tools/meatrender/scene/config 的 sha256，e/f 表逐行核对 Isaac 与 MuJoCo 源码一致）。

### 实现

- **场景 = 编译后的 MuJoCo v2 场景**：`build_scene(cfg, tissue)` 去掉 334 个节点 body 得到“规划模型”（MjModel），USD 逐 body/geom 由它生成：link 质量/质心/主轴惯量、关节限位/驱动增益/力限/armature、刀具安装坐标系（固定关节子坐标系 = MuJoCo `<side>_wrist` 站点 = A50 法兰点）、全部 geom（盒/球/胶囊/圆柱/平面/网格，网格带法向和纹理坐标）、MuJoCo 材质→UsdPreviewSurface（纹理/emission/specular→roughness）。contype=conaffinity=0 的 geom 只做视觉 → **knife_6 网格没有 collider**，刀的碰撞就是 MuJoCo 的 3 段薄刃盒 + 刀柄/支架/夹块盒；group≥3 碰撞体不可见。PhysX 碰撞组由 (contype, conaffinity) 规则 `(ct1&ca2)|(ct2&ca1)` 生成。FK 与 MuJoCo 差 ≤1.1 µm（`v2_probe_scene.json`）。
- **规划模型同时是 `sim.model/sim.data`**：qpos/qvel/ctrl/time 每步从 PhysX 镜像（MuJoCo 从不积分它），所以 `control.Arm` IK、`SkillExecutor.move`（从 `data.ctrl` 规划、`mj_forward(plan_data)`）、`check_pose`（对假设构型做完整 MuJoCo 碰撞查询，与 MuJoCo 后端同一函数）、感知相机标定都原样复用。
- **材料**：`from dualcut.fillet_tissue import FilletTissue`（未复制）。334 个 PhysX 球（r = `fl_node_radius`，锁转动，质量 = `tissue.node_mass[i]`，线阻尼 = MuJoCo slide 阻尼/m）。每个物理步：`elastic_forces + cutting_forces` 加到节点；等大反向的刀力（在 TCP）和 `last_knife_torque` 加到刀 link；材料用位移速度 (x_{n+1}−x_n)/dt。
- **传感器**：刀具 link incoming joint force，扣静态偏置（= 刀具重量：右 3.6297 N、左 2.2563 N，与 MuJoCo 相同）。
- **鸡肉渲染**：`MeatMesh` 持有 `dualcut.meatrender.MeatRenderer`（规划模型上），每帧 `refresh(p)`，用它的 `last`（skin/cut 顶点、面、法向）和 `skin_uv/cut_uv`，拓扑 `version` 变化时重写 USD `faceVertexCounts/Indices` 与 uv，每帧写 points/normals/extent。两个 `UsdGeom.Mesh`：外表面 = 鸡肉表皮纹理材质，切面 = 内部肉材质（都来自 MuJoCo 材质）。meatrender 尚无 `render_mesh(tissue, p)`，按任务书用其内部数据，没有复制逻辑。
- **光照**：`v2_probe_light.py` 选定 sun 500 / fill 150 / dome 150，使未改动的无标记分割在 Isaac 图像上给出与 MuJoCo rgbd 相同的切线（中心差 0.4 mm、方向差 0.1°）。

### 实测结果（同一源码状态，名义 dt 0.5 ms = 管家 8c10813 的鸡胸默认值；0.25 ms 为步长减半，1 ms 仅参考）

| 阶段 | 结果 | 证据 | 要点 |
|---|---|---|---|
| 1 场景同步 | PASS | `v2_probe_scene.json` + png | FK/TCP 与 MuJoCo 差 ≤1.1 µm；knife_6 网格无 collider；砧板木纹/压板/支架外观来自同一 MuJoCo 材质与纹理 |
| 2a 静置 5 s | PASS（1 / 0.5 ms） | `v2_a_rest_dt*.json` | xy 漂移 14–18 µm；平均下沉 0.23 mm（MuJoCo 0.32 mm）；无损伤；内力合力 2e-16 N |
| 2b 已知载荷/偏置 | PASS | `v2_b_load.json` | 偏置 = 新刀具重量（右 3.6297 N、左 2.2563 N）；TCP ±x/y/z、刀尖、刀跟、压板、压板角 8 种载荷：力误差 <1e-5，力矩误差 ≤0.3 mN·m，符号全对，卸载回零 |
| 2c 单刀关节驱动切割 | PASS（1 / 0.5 / 0.25 ms） | `v2_c_single_cut_dt*.json` | `SkillExecutor` observe→align→下到局部最高节点上方 0.5 mm（13–14 根连接在过程区内）静止 2 s、切割开启：断裂功 **0**；`do_cut` 完全分离 52/48 %；每步能量增量 = 记录的断裂功（误差 ≤1.4e-17 J）；关切割时 0 损伤步；所有损伤步刀-材料相对速度 ≥4.5 mm/s；峰值 2.63 / 2.56 / 2.20 N |
| 2d 双臂完整任务 oracle | PASS（1 / 0.5 / 0.25 ms） | `v2_d_oracle_dt*_seed0.json` | observe→stabilize→align→cut→retract→verify→release；0.5 ms：25.0 s 完成，切割开始后 7.57 s 全断，峰值刀力 2.80 N，切割期压板 Fz 1.003±0.016 N，无禁止接触（PhysX contact report 每步） |
| 2d 双臂完整任务 rgbd + vision_probe | PASS（0.5 ms，代码 d097b03） | `v2_d_rgbd_dt0.0005_seed0.json`（b1e3032 上的旧运行在 `results/superseded_pre_retry_fix/`） | 无标记 RGB-D 切线；第一次 vision_probe：自由半块不跟随（比值 0.004）但最窄切缝 1.9 mm < 2.5 mm → 判“未分离”（图真值已全断 = 视觉假阴性）→ 按管家 a3bf086/d097b03 的修复**沿已执行切线**重新 stabilize/align/cut → 第二次切缝 2.8 mm → 判分离 → release，49.7 s 完成；最终正好两块 62/38 %（MuJoCo 同源码一刀 56/44 %，切缝 3.1 mm，31.4 s）。旧代码（b1e3032）上重切沿新估计的切线、多切出 11 % 肉条，已由 a3bf086 修复 |
| 2e 步长减半 | PASS | `v2_ef_compare.{md,json}` | 峰值腕力（每个物理步，无滤波，门限 15 %）：双臂 0.5→0.25 ms 7.6 %，1→0.5 ms 4.8 %；单刀 0.5→0.25 ms 14.4 %，1→0.5 ms 2.6 %；任务时长差 ≤5.9 % |
| 2f 与 MuJoCo 同配置 | 都成功；定量差异见下 | `v2_ef_compare.md` | 逐文件 sha256 核对两引擎源码一致 |
| 3 鸡胸动态网格 | PASS | `v2_d_rgbd_dt0.0005_seed0.json` `meat_mesh_check` | 最终（拉开后）状态：表皮 8902 面、切面 1282 面，**0** 个三角形的顶点权重跨两个连通分量；USD 读回 = MeatRenderer 输出（1.5e-8 m） |
| 4 视频 | 完成 | `~/Documents/chicken_cutting/videos/v2/isaac_knife6_chicken_full_cut_two_views.mp4` + `.txt` | 见下 |

**Isaac − MuJoCo（oracle，同源码）**：两引擎都成功；峰值刀力 +3.5 % / +8.3 % / +7.0 %（1 / 0.5 / 0.25 ms）；切割期压板 Fz 均值差 ≤0.006 N；**切割开始到全断 Isaac 快 4–6 s**（0.5 ms：7.57 vs 13.58 s）。时间序列（`v2_d_oracle_dt0.0005_seed0.csv` vs `v2_mujoco/oracle_dt0.0005/timeseries.csv`）：前 ~5 s 两引擎刀深/力几乎相同，之后 MuJoCo 刀力升到 1.5–1.8 N、导纳进给变慢且鸡胸在砧板上滑移 2–3 mm，Isaac 刀力约 1 N、鸡胸滑移 ≤0.2 mm。单刀阶段（无压板）MuJoCo 1 ms 和 0.5 ms 都因 TISSUE_SLIP（滑移 >12 mm）中止，Isaac 不滑。两引擎摩擦系数相同（0.8，combine max），差别在接触模型：MuJoCo 金字塔摩擦锥 + 软约束（solref 6 ms、impratio 1、无 noslip）在持续切向载荷下会蠕滑，PhysX 有静摩擦。这是最可能的原因，未做专门实验验证，也没有做标定对齐。MuJoCo 1 ms oracle 还出现一次 TISSUE_SLIP→重切（54.9 s 完成）。rgbd 行的“压板 |F| 峰值”包含 vision_probe 下压/拖动（3.0–4.6 N），不是切割期间的力；rgbd 行 Isaac 仿真时长 49.7 s vs MuJoCo 31.4 s 是因为上面的重切。（rgbd 行在 d097b03 上两引擎都重跑过，源码一致；oracle 行在 8c10813 之后的源码上，它们不经过 a3bf086/d097b03 改动的重试/探测代码。）

### v2 简化 / 差异（如实列出）

- 镜头遮挡扰动（`lens_occluder`）未移植；只移植了 `dist_knife_push`。
- articulation 自碰撞关闭（与 v1 相同）；臂-臂、臂-砧板由 PhysX contact report 看门狗检查。
- 接触模型差异见上（PhysX 硬接触/静摩擦 vs MuJoCo 软约束）；节点是锁转动的 PhysX 球，半径 `fl_node_radius`，与 MuJoCo 节点几何相同。
- meatrender 没有公开的 `render_mesh`，用 `MeatRenderer` 内部数据（未复制逻辑）。
- RTX：AA 关闭，感知帧在新物理状态下渲染 12 次、视频帧 4 次再读；视频中可能有轻微运动模糊。
- 视频近景相机 `v2_edge` 几乎在切割平面内（Isaac 视频专用；`v2_close` 与 MuJoCo 视频同位姿，保留）。
- 展示步骤（COMPLETE 之后）直接调用 `scripts/make_video_v2.present_spread`（与 MuJoCo 视频同一函数）：压板在最后保持位姿重新压住、刀沿已执行的切线重新插入且**新断裂关闭**、用刀面把自由半块推开 30 mm；不属于任务和成功判据，失败不改变结论。
- 过程中发现并交给管家的问题：1 ms 时刀静止在过程区会做断裂功（Isaac 1.86 mJ、MuJoCo 1.91 mJ 同样复现；0.5/0.25 ms 为 0）→ 管家 8c10813 加过程区刚度稳定上限并把鸡胸默认 dt 改为 0.5 ms。之前的结果在 `isaac/results/superseded_pre_process_cap/`。
- vision_probe 的切缝阈值 2.5 mm 在 Isaac 上出现一次假阴性（1.75 mm，图真值已断），MuJoCo 同配置为 3.1 mm；推测同样是接触模型差异（PhysX 静摩擦让两半不自行张开），代价是一次多余的重切（d097b03 起沿已执行切线重切，不再多切肉条；阈值按管家要求未改）。

### 视频

`~/Documents/chicken_cutting/videos/v2/isaac_knife6_chicken_full_cut_two_views.mp4`（H.264 yuv420p，1280×720，25 fps，70 s，1 视频秒 = 1 仿真秒）+ 同名 `.txt`。上左斜视总览、上右近景（`v2_edge`，刃几乎侧对镜头，可看到刃口进入肉和切缝张开），下左机器人最后使用的感知帧，下右实时刀/压板腕部 |F|（扣偏置）和评估器切割进度。内容就是上表 rgbd 0.5 ms 运行（d097b03，70 s，含视觉假阴性后沿原切线的重切）；COMPLETE 之后有标明 “presentation (after COMPLETE, no new fracture)” 的展示步骤，两半最小间隙 2.7→31 mm。由 `isaac/v2_run_all.sh video:rgbd:0.0005` 生成。
