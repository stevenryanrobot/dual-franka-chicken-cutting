# DP 选定记录（数据选择记录，按 SELECTION_RULE.md 机械执行；scripts/v3_dp_select.py）

生成时间：2026-12-06 02:56（本机 EST）；候选集合：best + last（时间原因，见 VARIANTS.md / STATUS DECISION）。

## DPstate: 选定 DPstate_V0 best @ 55000（验证成功 17/20，验证去噪损失 0.001253）
- checkpoint：`/home/steven/Documents/chicken_cutting/data_v3/dp/full/DPstate_V0/best.pt`
- sha256：`2f8dc90d86d5ffdecb7eae4b3474d1aafa3fb15a6794e4b681472076fccbd1e1`

| 排名 | 变体 | 候选 | 迭代 | 验证成功 /20 | 验证去噪损失 |
|---:|---|---|---:|---:|---:|
| 1 | V0 | best | 55000 | 17 | 0.001253 |
| 2 | V0 | last | 65000 | 16 | 0.001297 |
| 3 | V1 | last | 65000 | 10 | 0.001349 |
| 4 | V1 | best | 55000 | 7 | 0.001338 |

## DPimage: 选定 DPimage_V2 best @ 69000（验证成功 18/20，验证去噪损失 0.001463）
- checkpoint：`/home/steven/Documents/chicken_cutting/data_v3/dp/full/DPimage_V2/best.pt`
- sha256：`30d924e3f01bffffec393a05dac9f676b41307f930b40392de4af6c7a881be12`

| 排名 | 变体 | 候选 | 迭代 | 验证成功 /20 | 验证去噪损失 |
|---:|---|---|---:|---:|---:|
| 1 | V2 | best | 69000 | 18 | 0.001463 |
| 2 | V0 | last | 72000 | 5 | 0.001581 |
| 3 | V0 | best | 71000 | 2 | 0.001586 |

