# DEVIATIONS from PREREGISTRATION v3（只追加）



## D1（2026-12-06 02:40，管家）OpenAI 额度耗尽
- 02:21:45 起所有 OpenAI 请求返回 HTTP 429 `insufficient_quota` / `credit_balance_exhausted`（管家 02:38 用 1 次探测请求确认；不是并发限流）。夜间无人可充值。
- 处理：停止所有 AG 与 G-C 运行（job w1_S1_AG、w1_S2_AG 加 hold；G 的 C 组剩余 trial 不再运行）。02:21:45 之后的 AG/G-C trial 按预注册 §1 记为失败、原因 API_ERROR，单独统计；报告同时给出"有效 trial（无 API_ERROR）"口径的成功率与 N。没有用别的模型或 mock 代替。
- 影响：AG 的 S1 没有有效正式 trial；S2、S3、G-C 只有部分有效 trial（N 见 aggregate）。非 GPT 方法（SM、G-A/B、DP）不受影响。
- 额度恢复后的续跑方案（需用户决定）：把 insufficient_quota 导致的 API_ERROR trial 目录移到 `formal_api_error_quota/`（保留），同一种子重跑（这些 trial 的 GPT 决策从未返回，没有方法结果），作为 v2 结果并在论文中说明。
