# DEVIATIONS from PREREGISTRATION v3（只追加）



## D1（2026-12-06 02:40，管家）OpenAI 额度耗尽
- 02:21:45 起所有 OpenAI 请求返回 HTTP 429 `insufficient_quota` / `credit_balance_exhausted`（管家 02:38 用 1 次探测请求确认；不是并发限流）。夜间无人可充值。
- 处理：停止所有 AG 与 G-C 运行（job w1_S1_AG、w1_S2_AG 加 hold；G 的 C 组剩余 trial 不再运行）。02:21:45 之后的 AG/G-C trial 按预注册 §1 记为失败、原因 API_ERROR，单独统计；报告同时给出"有效 trial（无 API_ERROR）"口径的成功率与 N。没有用别的模型或 mock 代替。
- 影响：AG 的 S1 没有有效正式 trial；S2、S3、G-C 只有部分有效 trial（N 见 aggregate）。非 GPT 方法（SM、G-A/B、DP）不受影响。
- 额度恢复后的续跑方案（需用户决定）：把 insufficient_quota 导致的 API_ERROR trial 目录移到 `formal_api_error_quota/`（保留），同一种子重跑（这些 trial 的 GPT 决策从未返回，没有方法结果），作为 v2 结果并在论文中说明。

## D2（2026-12-06 03:05，管家批准）DP 正式 runner 的提交顺序
- 正式 DP 运行用的代码 = tag `v3-prereg-r1` + 提交 5672e5a（只改 `scripts/v3_dp_formal.py` 的 trial 提交顺序为预注册 §7c 规定的跨格轮转；tag 中的 runner 是逐格顺序，与 §7c 不符）。方法、场景、种子、判据均未改。

## D3（2026-12-06 03:05，管家）S1 种子 70007 的场景无法构建
- `Simulation(Config.load(**train_overrides(70007)))` 在任何方法动手之前抛出 `ValueError: fillet stiffness too high for mass scaling at 1 ms`（fl_k 29.97 + fl_scale_x 0.954 + fillet_v1；确定性，场景构建阶段）。这是场景生成器在训练范围边角上产生的不可构建场景，与方法无关。
- 处理：该种子对**所有方法**排除（S1 每方法 N=29），不补种子（补哪个种子是事后选择）。在结果表中注明。runner 对该种子没有结果目录；job w1_S1_SM 的 exit 1 即由此而来（已加 hold，不再重试）。
- D3 补充（03:45）：DP 正式 runner 在 70007 上抛异常导致整个进程池中断（S1 DP 只跑了 8–9 个）。管家在 DP worktree 分支提交 af7d9d5（只加"跳过 S1 70007"），两个 DP job 以 6 进程重启（幂等，已完成的 trial 跳过）。
