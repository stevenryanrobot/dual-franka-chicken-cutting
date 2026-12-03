# Dual Franka Cutting — 明天直接运行

这是已经编写并在本地 MuJoCo 中测试的独立源码工程。最终测试结果见 [VALIDATION.md](VALIDATION.md)，完整方案见 [技术方案](docs/TECHNICAL_PLAN_CN.md)。请保留整个目录，`assets/` 是运行必需资源。

## 选定方案

- **MuJoCo + 两台 Franka Panda**，右臂固定安装刀具，左臂固定安装压板。刀具使用加长连接杆，避开另一个腕部；固定安装由真实机器人上的无关节子 body 实现。
- **合成可变形组织**：126 个动态颗粒、内部弹簧、21 条可损伤切面连接；切割功驱动不可逆损伤。不是高精度鸡肉 FEM，也没有经过真实鸡肉参数标定。
- **实际虚拟力传感器 + 导纳控制**：材料反力真的施加到动态刀具，并进入 MuJoCo 腕部 force/torque sensor；相反力与力矩作用于组织。
- **RGB-D + 有标记切线跟踪**：使用渲染颜色、深度和相机标定；可见标记与切缝之间有已知偏移。另有 `oracle` 开发模式。
- **规则/GPT 两种任务规划器**：GPT 通过受约束工具调用选择技能；底层控制在本地运行，不依赖逐步网络响应。
- **完成判定**：`rgbd` 模式用撤刀后的 RGB-D 拖动探测 `vision_probe`（不读断裂图，混淆矩阵见 VALIDATION C 节）；`oracle` 开发模式仍为 `oracle_graph`。评估器另用断裂图真值判定 `success`。
- **显式 recover 技能**：视觉丢失/滑移/偏线时停刀、预检撤离路径、撤刀、重新观察、重新压持；碰撞/超载只允许 abort。
- 规模实验：`python scripts/formal_experiment.py`；视觉判定混淆矩阵：`scripts/verify_confusion.py`；恢复扰动：`scripts/recover_scenarios.py`；演示视频：`scripts/make_video.py`。

## 1. 安装

推荐 Linux + Python 3.12。MuJoCo 动力学使用 CPU；图像需要 EGL、GLFW 或 OSMesa 环境。

```bash
cd dual_franka_cutting
bash scripts/setup_linux.sh
source .venv/bin/activate
dualcut doctor
```

脚本创建项目内 `.venv` 并执行 editable install，不会安装系统驱动，也不会改现有机器人工作区。源码包已经包含固定版本 Panda 资源，不需要再 clone Menagerie。依赖首次安装需要网络。项目当前以完整源码目录运行，未承诺独立 wheel 分发。

如果已有合适环境：`python -m pip install -e '.[all]'`。绘图额外使用 `python -m pip install matplotlib`。

## 2. 先跑最小检查

```bash
bash scripts/run_smoke.sh
```

这个命令依次检查环境、运行不依赖渲染的测试，再跑一个 `oracle` 场景。完整测试：

```bash
MUJOCO_GL=egl python -m pytest -q
```

失败退出码是 2；不要把失败当作成功演示。具体异常在运行目录的 `summary.json`、`error.txt`（若有）和 CSV 中。

更新（DexLab 2026-12-02）：步长收敛问题已修复（显式过程区抖振 → 一致状态分步 + 弹塑性过程区），`acceptance.py --full` 12/12 且两个步长门通过、退出码 0。见 `VALIDATION.md` B 节。

## 3. 图像和可视化

```bash
MUJOCO_GL=egl dualcut run --vision rgbd --video --out runs/my_rgbd
python scripts/plot_run.py runs/my_rgbd
```

输出 `episode.mp4`、`final.png`、`metrics.png` / `metrics.pdf`、CSV、JSON、最终状态 NPZ。视频展示的是实际动态仿真，不是预设动画。播放速度由相机采样率决定，不要求运行墙钟时间等于仿真时间。

有 Linux 桌面时：

```bash
MUJOCO_GL=glfw dualcut run --viewer --vision oracle --out runs/my_viewer
```

若 EGL 无法创建上下文，先用 `--vision oracle` 且不加 `--video` 检查动力学；之后检查系统 OpenGL/驱动。`MUJOCO_GL=osmesa` 仅在系统已安装 OSMesa 时有效。不要同时更改控制参数和显示环境。

## 4. 接入真实 GPT

```bash
export OPENAI_API_KEY='在本机设置你的密钥'
export OPENAI_MODEL='你账号可以调用且支持工具调用的模型名'
MUJOCO_GL=egl dualcut run --planner gpt --vision rgbd --video --out runs/my_gpt
```

密钥不写进配置和日志。本工程不会自动读取 `.env`。未配置 API 时明确标记 `BLOCKED`，不会偷偷用规则规划器替代。SDK 调用和 JSON 工具协议已实现，真实服务调用必须在配置账户后验证。

GPT 输入是视觉模块算出的结构化状态和技能结果，**当前不直接发送相机图像给 VLM**。`verify` 的图验证结果会作为工具结果进入上层，因此目前不是无特权的视觉 Agent 实验。网络调用发生在技能边界，等待时仿真时钟暂停。

## 5. 实验与验收

```bash
MUJOCO_GL=egl python scripts/acceptance.py --out runs/my_acceptance
MUJOCO_GL=egl python scripts/acceptance.py --full --out runs/my_full_acceptance
MUJOCO_GL=egl dualcut batch --seeds 10 --vision rgbd --out runs/my_batch
dualcut report runs/my_batch
```

默认比较同一材料上的固定进刀速度与力反馈；位置扰动使用确定的随机种子。完整验收增加材料参数、位置扰动及力噪声，保留所有失败。`REPORT.md` 汇总结果；`ACCEPTANCE.json` 记录是否达到本地验收线。课程正式实验的 30 次 nominal / 30 次扰动目标见技术方案，不能把几次 smoke 成功说成已完成统计评估。

## 6. 目录

| 文件 | 用途 |
|---|---|
| `docs/TECHNICAL_PLAN_CN.md` | 建模、控制、Agent、实验与验收设计 |
| `CLAUDE_START_HERE.md` | 给 Claude 的接手指令和明天的排错顺序 |
| `VALIDATION.md` | 此次实际验证结果与尚未完成的阶段 |
| `configs/default.json` | 明确记录全部默认参数 |
| `src/dualcut/scene.py` | 两台 Panda、工具、碰撞、相机、材料装配 |
| `src/dualcut/tissue.py` | 弹簧、阻力、断裂功和损伤 |
| `src/dualcut/simulation.py` | 力注入、传感器、动力学、日志 |
| `src/dualcut/control.py` | IK、关节伺服与导纳 |
| `src/dualcut/vision.py` | RGB-D 反投影和切线估计 |
| `src/dualcut/skills.py` | 有边界的机器人技能与守卫 |
| `src/dualcut/agent.py` | 规则和 GPT 任务规划器 |
| `src/dualcut/run.py` | 实验、失败记录和报告 |
| `tests/` | 单元、传感器、动力学、视觉和 API 协议测试 |
| `evidence/` | 本次实际产生的代表性结果 |

## 7. 当前边界

刀刃与组织之间使用预设切面上的自定义过程区阻力；没有任意位置的完整刀面—软体碰撞、组织自接触或材料体积约束。表面由两个独立 skin 构成，断裂发生在连接刚度/拓扑层；可能看不到夸张的两块分开动画。没有隐藏位置固定约束，也不通过改 mesh 或计时器伪造断裂。

规划为局部航点 + IK + 碰撞预检，不能称为通用 OMPL/RRT 避障。小幅切线移动（含偏航）由视觉更新；失去视觉、明显滑移、偏线会停刀并可走 recover；超载/碰撞后不做自动恢复，只能中止。

Isaac Sim 移植接口和测试步骤见 `docs/ISAAC_PORT.md`；此包没有经过验证的 Isaac 后端。当前所有可运行入口使用 MuJoCo。
