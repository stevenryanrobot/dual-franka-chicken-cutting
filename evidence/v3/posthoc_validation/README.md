# 评估器版 vision_probe（`dualcut.v3.posthoc`）开发验证 — cut_w3，2026-12-05

- 种子：开发区间 **46000–46015**（cut_w3 选定；`train_overrides(seed)`，46014 为 `s2_overrides('slip_push',46014)`），全部 `knife_contact_always=1`。正式种子未使用。
- 阈值全部沿用 v2（`verify_follow_ratio=0.03`、`fl_verify_min_kerf=2.5 mm`、探测力 3 N、拖动 10 mm），**未调**。探测流程在看到这些结果之后**没有改动**（本表即该流程的验证结果，不是调参集）。
- 复现：`.venv/bin/python scripts/v3_posthoc_validate.py --jobs 4`（已有 result.json 的 case 跳过）；每个 case 的完整记录在 `<case>/result.json`，汇总在 `confusion.json`。

## 回合结束状态（交给 probe_after 的状态）
| 类型 | 说明 | 代表哪种方法的结束状态 |
|---|---|---|
| sm_full | SM 全流程：切、抬刀、自己 verify、release | AG / SM |
| slip_full | 同上，场景加 2.5 N 推动（该种子实际触发 TISSUE_SLIP → recover，鸡胸被推移约 34 mm） | AG / SM + 滑移 |
| knife_in | observe/stabilize/align/cut 后直接结束：刀停在切缝底部（肉里），压板仍压着 | DP（"刀停在肉里"） |
| partial_in_T | 同上但 `cut_timeout=T` s（中途停刀，T=0 即刚接触），刀在肉里 | DP 提前结束 |
| partial_rel_T | 中途停刀后抬刀、抬压板（不 verify） | 未切透就结束的 AG/SM |
| dp | 预览 DP-state checkpoint（备份在 data_v3/w3_posthoc/）的真实 rollout | DP |

## 混淆矩阵（oracle = `graph_separated_2x15`）
16 个 case：切透 7、未切透 9。**TP 5、FN 2、FP 0、TN 9、UNDETERMINED 0**（一致率 14/16 = 88%）。

| case | oracle 分离 | 状态 | vision 分离 | 格 | 最大跟随比 | 最窄切缝 mm | 滑移补偿 mm |
|---|---|---|---|---|---|---|---|
| dp_46012 | False | OK | False | TN | 0.108 | 0.2 | 2.1 |
| dp_46013 | False | OK | False | TN | 0.133 | 0.2 | 0.9 |
| knife_in_46003 | True | OK | False | **FN** | 0.000 | 0.9 | 0.2 |
| knife_in_46004 | True | OK | False | **FN** | 0.000 | 0.3 | 3.8 |
| knife_in_46005 | True | OK | True | TP | 0.000 | 4.3 | 6.4 |
| partial_in_46006_T3 | False | OK | False | TN | 0.089 | 0.3 | -0.1 |
| partial_in_46007_T5 | False | OK | False | TN | 0.058 | 0.2 | 5.8 |
| partial_in_46008_T7 | False | OK | False | TN | 0.095 | 0.2 | 0.3 |
| partial_in_46015_T0 | False | OK | False | TN | 0.097 | 0.2 | -0.1 |
| partial_rel_46009_T4 | False | OK | False | TN | 0.100 | 0.2 | -0.1 |
| partial_rel_46010_T6 | False | OK | False | TN | 0.068 | 0.3 | -0.6 |
| partial_rel_46011_T8 | False | OK | False | TN | 0.064 | 0.2 | 3.2 |
| slip_full_46014 | True | OK | True | TP | 0.000 | 10.6 | 33.6 |
| sm_full_46000 | True | OK | True | TP | 0.000 | 4.2 | -7.5 |
| sm_full_46001 | True | OK | True | TP | 0.000 | 5.0 | 0.8 |
| sm_full_46002 | True | OK | True | TP | 0.000 | 4.9 | 2.1 |

- 所有 case 抬刀都成功（刀在肉里的 6 个 + DP 2 个），没有看门狗触发，探测前后 oracle 都没变（`graph_changed_by_probe=false`）。
- **2 个 FN 不是评估器流程造成的**：对照 `control_sm_own_verify/`——同种子 46003、46004 上让 SM 自己在回合内跑 verify（压板没抬过、原位拖动），同样判"未分离"（最窄切缝 1.2 mm、1.0 mm < 2.5 mm；图真值已分离）。即 v2 的切缝判据在这两个随机场景上偏保守（与 STATUS_v2 问题 7/10/11 记录的"已分离但切缝被压合 → 保守假阴性"一致）。阈值不改，照实报告。
- 偏差提醒：AG/SM 正常结束前自己的 verify 已经把支撑半块拖开约 10 mm，评估器再拖一次时切缝更宽（sm_full 最窄 4.2–5.0 mm），而 DP 没有自己的 verify。所以评估器探测对"AG/SM 的切透"比对"DP 的切透"更容易判对；正式结果里一致率应按方法分开报。

## 评估器探测流程（`probe_after`）
1. 两臂指令设为实测关节角；2. 刀沿竖直、IK+碰撞预检过的路径抬到砧板上 0.11 m，再停到起始位（+y 侧）；压板抬起停到起始位（−y 侧）；3. 静置 1 s，无遮挡 RGB-D；把 `capture_pre` 的切线沿法向平移"可见鸡胸质心的位移"（补偿回合中的滑移），表面/压板处高度用新图；4. `SkillExecutor.do_stabilize()` 在切线支撑侧（−n）重新压持，然后 `SkillExecutor.vision_probe()`（与技能库同一函数）。任何看门狗/IK/感知失败 → `UNDETERMINED`（原因写进 `reason`）。探测期间暂停预定扰动（推动/遮挡），结束后恢复；`sim.rows` 与峰值力记录恢复到探测前，探测自己的样本只在返回值 `probe_samples` 里汇总。

## capture_pre 不影响方法（cut_w1 发现额外渲染可能改变后续 RGB-D 输入，因此专门核对）
`pre_no_effect/`：SM（无视频）在 40100、46001 上分别"先 capture_pre 再跑"与"不调用"——`sim.rows` 的 sha256 完全相同（8ee469882fdf / 03429cc3fd91），断链数、时长一致。capture_pre 在 t=0（尚无断链）只渲染一次 top 相机，不改变方法回合。
