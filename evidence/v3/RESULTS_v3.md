# RESULTS v3 — 正式实验结果（第 1 轮测试种子，v3-prereg-r1）

生成：2026-12-06 03:49 EST，管家。数字全部来自 `evidence/v3/formal/**/result.json`（表格由脚本从 result.json 直接生成；完整汇总见 `evidence/v3/aggregate/summary.md`，消融见 `evidence/v3/formal/G/SUMMARY.md`）。所有失败 trial 保留并计入；偏离见 `DEVIATIONS.md`（D1 额度耗尽、D2 DP runner 顺序、D3 S1 种子 70007 不可构建）。

## 0. 完成情况（每格 N）
- SM、DP-state、DP-image：预注册 trial 全部完成（S1 各 29 = 30 − D3 排除的 70007；S2 各 40；S3 各 9）。
- 消融 G：A、B 各 40/40 完成；C（GPT）有效 6、API_ERROR 10、其余 24 未运行（D1）。
- AG（gpt-6-astra）：**OpenAI 账户额度 02:21:45 耗尽**（429 insufficient_quota），之后的 trial 记 API_ERROR，剩余未运行。S1 9 个全部 API_ERROR（无有效 trial）；S2 20/40 运行（有效 13）；S3 30/30 运行（有效 20）。
- "有效" = 去掉 API_ERROR 的 trial。API_ERROR 的发生只取决于运行时间（额度耗尽时刻），与方法表现无关；但有效 trial 只覆盖每格前 1–3 个种子（预注册轮转顺序），不是全部 5 个。

### S1（每格：成功/全部 [Wilson 95%]；AG 另给 有效 = 去掉 API_ERROR）

| 类 | SM | AG | DPstate | DPimage |
|---|---|---|---|---|
| normal | 26/29 [74, 96] | 0/9 [0, 30]; 有效 0/0 –; API_ERROR 9 | 20/29 [51, 83] | 26/29 [74, 96] |
| **合计** | 26/29 [74, 96] | 0/9 [0, 30]; 有效 0/0 –; API_ERROR 9 | 20/29 [51, 83] | 26/29 [74, 96] |

### S2（每格：成功/全部 [Wilson 95%]；AG 另给 有效 = 去掉 API_ERROR）

| 类 | SM | AG | DPstate | DPimage |
|---|---|---|---|---|
| bump_after_cut | 1/5 [4, 62] | 0/2 [0, 66]; 有效 0/1 [0, 79]; API_ERROR 1 | 5/5 [57, 100] | 4/5 [38, 96] |
| lateral_offset | 4/5 [38, 96] | 2/3 [21, 94]; 有效 2/2 [34, 100]; API_ERROR 1 | 0/5 [0, 43] | 1/5 [4, 62] |
| lens_occlusion | 5/5 [57, 100] | 2/3 [21, 94]; 有效 2/2 [34, 100]; API_ERROR 1 | 5/5 [57, 100] | 4/5 [38, 96] |
| push_occlusion_sync | 5/5 [57, 100] | 1/2 [9, 91]; 有效 1/1 [21, 100]; API_ERROR 1 | 1/5 [4, 62] | 0/5 [0, 43] |
| shape_ood | 2/5 [12, 77] | 0/2 [0, 66] | 0/5 [0, 43] | 0/5 [0, 43] |
| slip_push_strong | 4/5 [38, 96] | 2/3 [21, 94]; 有效 2/2 [34, 100]; API_ERROR 1 | 1/5 [4, 62] | 1/5 [4, 62] |
| slip_push_weak | 3/5 [23, 88] | 1/3 [6, 79]; 有效 1/2 [9, 91]; API_ERROR 1 | 3/5 [23, 88] | 1/5 [4, 62] |
| stiffness_ood | 2/5 [12, 77] | 1/2 [9, 91]; 有效 1/1 [21, 100]; API_ERROR 1 | 1/5 [4, 62] | 4/5 [38, 96] |
| **合计** | 26/40 [50, 78] | 9/20 [26, 66]; 有效 9/13 [42, 87]; API_ERROR 7 | 16/40 [26, 55] | 15/40 [24, 53] |

### S3 能力覆盖（不与成功率混算）

| 指令 | SM | AG | DPstate | DPimage |
|---|---|---|---|---|
| I1_three_pieces | 0/3 | 3/10（有效 3/7，API_ERROR 3） | 0/3 | 0/3 |
| I2_cut_at_third | 0/3 | 5/10（有效 5/7，API_ERROR 3） | 0/3 | 0/3 |
| I3_trim_tip_then_halve | 0/3 | 3/10（有效 3/6，API_ERROR 4） | 0/3 | 0/3 |

### 配对比较：只看 AG 有效 trial 所在的同一批种子（同场景）
- S2（13 个种子）：AG 9/13，SM 9/13，DP-state 5/13，DP-image 4/13。
- S3（AG 有效 20 个；SM/DP 只在每指令前 3 个种子上运行）：AG 11/20；SM、DP-state、DP-image 在其运行的 9 个种子上均 0/9。

## 消融 G（每格 N=10；C 组因额度只有部分）
| Group | Scene | n | API_ERROR | Success | Wilson 95% | Overload ABORT | Other failures | Peak F median / max (N) | Mean contact F (N) | Sim time (s) | Task time (s) | GPT calls |
|---|---|---:|---:|---:|---|---:|---|---|---:|---:|---:|---:|
| A | **all scenes** | 40 | 0 | 36/40 | 0.77–0.96 | 4 | – | 4.28 / 12.06 | 1.29 | 37.0 | 37.0 | – |
| B | **all scenes** | 40 | 0 | 37/40 | 0.80–0.97 | 0 | RELEASED_UNVERIFIED ×1, EPISODE_TIMEOUT ×1, EVAL_FAILED_AFTER_METHOD_COMPLETE ×1 | 2.49 / 2.81 | 1.38 | 37.4 | 37.4 | – |
| C | **all scenes** | 6 | 10 | 5/6 | 0.44–0.97 | 0 | METHOD_ABORTED ×1 | 2.44 / 2.63 | 1.24 | 42.7 | 61.0 | 63 |
| A | G_resist_high | 10 | 0 | 6/10 | 0.31–0.83 | 4 | – | 9.25 / 12.06 | 2.41 | 36.7 | 36.7 | – |
| B | G_resist_high | 10 | 0 | 8/10 | 0.49–0.94 | 0 | EPISODE_TIMEOUT ×1, EVAL_FAILED_AFTER_METHOD_COMPLETE ×1 | 2.59 / 2.81 | 1.76 | 60.7 | 60.7 | – |
| C | G_resist_high (stopped: 1/10, GPT credit exhausted) | 1 | 3 | 1/1 | 0.21–1.00 | 0 | – | 2.61 / 2.61 | 1.65 | 62.1 | 78.8 | 10 |

## 开销
GPT（aggregate 口径：trials 与中位数含 API_ERROR trial，S1 一行全是 API_ERROR、没有意义；token 与费用只含成功返回的调用，按官方价表估算）：
| suite | trials | calls/task median | GPT wait s/task median | wait share | tokens in/cached/out | cost USD | illegal | API_ERROR |
|---|---|---|---|---|---|---|---|---|
| S1 | 9 | 3 [3–3] | 0.8 [0.8–0.9] | 67% | 0/0/0 | 0.000 | 0 | 9 |
| S2 | 20 | 10 [6–11] | 16.5 [8.6–19.3] | 27% | 825054/699784/7564 | 2.331 | 0 | 7 |
| S3 | 30 | 13 [6–15] | 23.0 [6.4–28.5] | 25% | 1863793/1619474/14186 | 4.772 | 0 | 10 |

DP 推理：
| group | trials | latency ms mean (median [IQR]) | p95 ms (max) | achievable inference Hz (median) | ended by |
|---|---|---|---|---|---|
| S1/DPimage/ALL | 29 | 30.9 [28.4–31.9] | 52.8 | 32.4 | {'end_flag': 29} |
| S1/DPstate/ALL | 29 | 29.1 [28.3–29.7] | 37.0 | 34.4 | {'end_flag': 29} |
| S2/DPimage/ALL | 40 | 29.8 [29.0–31.1] | 70.5 | 33.5 | {'end_flag': 36, 'timeout': 4} |
| S2/DPstate/ALL | 40 | 28.2 [27.7–28.9] | 39.1 | 35.5 | {'end_flag': 40} |
| S3/DPimage/ALL | 9 | 32.9 [32.3–37.7] | 66.6 | 30.4 | {'end_flag': 9} |
| S3/DPstate/ALL | 9 | 31.9 [30.7–32.2] | 50.3 | 31.4 | {'end_flag': 9} |

## 结论（只写数据支持的）
1. **新指令（S3）是 agentic 方法唯一明确占优的地方**：不改代码/不重训时，SM、DP-state、DP-image 在三条新指令上全部 0/9；AG 完成 11/20 有效 trial（I1 3/7、I2 5/7、I3 3/6）。AG 的 S3 失败主要是切完后评估不合格（EVAL_FAILED_AFTER_METHOD_COMPLETE 6）和方法自己中止（3）。
2. **扰动/分布外（S2）上 AG 与 SM 没有可见差别**：同一批 13 个种子上两者都是 9/13；按全部 trial 计 AG 9/20（含 7 个 API_ERROR）。不能宣称 AG 更鲁棒。
3. **正常场景（S1）**：SM 26/29、DP-image 26/29、DP-state 20/29；AG 没有有效 trial（额度耗尽），无法比较。预览阶段（gpt-6.2-sol，开发种子）AG 与 SM 选择的技能序列相同。
4. **DP 在分布内接近 SM（DP-image），在 S2 明显变差**（DP-state 16/40、DP-image 15/40 vs SM 26/40），尤其是 lateral_offset、shape_ood、push_occlusion_sync、slip_push_strong；但 DP 在 bump_after_cut 上反而更好（5/5、4/5 vs SM 1/5），因为 DP 不做 verify，切完后的碰撞不触发重切。
5. **力反馈（消融 G）**：高阻力场景固定进刀 6/10（4 次过载 ABORT），力反馈导纳 8/10（0 次过载），平均接触力 2.41 N vs 1.76 N；其他三个场景两者都 ≥ 9/10。步长收敛检查的峰值力项未通过（21.6% > 15%），峰值力的小差异不作结论。
6. **GPT 开销**（只算有效 trial：S2 13 个、S3 20 个）：每任务中位 10 / 13 次调用，GPT 等待中位 18.7 s / 24.8 s，占任务时间中位 26% / 24%；成功返回调用的估算费用 S2 $2.33、S3 $4.77（官方价表）。

## 局限
- 组织参数是合成的，未用真实鸡肉标定；结论只适用于本仿真。
- N 小（每格 2–40），区间很宽；不做显著性宣称。
- AG 只有部分有效 trial（D1），S1 没有；额度恢复后的补跑方案见 D1（需用户决定）。
- vision_probe 与 oracle 的一致率只有约 60%（主要是 FN），完成判定依赖 oracle 断裂图真值。
- gpt-5.5 补充对比（`formal_extra/gpt55`，6 个 trial，其中 4 个 API_ERROR）不进主表。
