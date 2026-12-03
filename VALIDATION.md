# 实际验证记录 — 2026-12-02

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
