# I1～I3：用户授权采用的助手复核

日期：2026-10-19。用户原话：“你帮我复核一下就可以了可以计入我的复核”。三项由助手完成原件核对和独立重算，用户授权采用；不记作用户亲自独立核对。

| 案例 | 收入增速 | 经营现金流增速 | 是否出现收入增速更高 |
|---|---:|---:|---|
| I1：Oracle FY2023 | 17.70% | 79.95% | 未出现 |
| I2：Oracle FY2024 | 6.02% | 8.79% | 未出现 |
| I3：Walmart FY2024 | 6.07% | 23.87% | 未出现 |

三条负例结论计入用户授权采用的复核记录。实际核对者为 `codex`，采用者为 `user`；与候选准备来自同一助手，不满足独立 gold 要求。原年报 SHA、对应金额行、原候选和展示材料 SHA 均绑定在 [review.json](review.json)。不改冻结展示材料、运行期间政策或业务阈值。

[本轮完成时的统计快照](summary.json)：共 59 项有复核记录，其中 56 项独立复核、3 项助手复核并获用户采用；133 项尚无任何复核。独立 gold 仍为 52 条（14 正/38 负），其余 140 项尚无独立规则 gold。三条助手负例单列，不增加五正五负质量门计数。后续累计值见[J 批](../../../batches/r07-r08-turnover-v1/README.md)。

离线复核命令：

```powershell
backend/.venv/Scripts/python.exe scripts/p5_record_assisted_direction_review.py --verify-only
```

核验会重新读取已登记的 seen Train/Dev 原件、检查 SHA 和对应金额行并重算增速；不访问未见集或模型服务。独立复核的累计核验仍使用原有 `reviews/verify.py`。

本次验证：原件重算及保存记录核验通过；独立 gold 原核验通过，仍为 14 正/38 负。两项定向测试通过（拒绝冒记用户为实际复核者、拒绝反转方向标签），Ruff 通过。仅验证新增记录及责任边界，未跑全量测试；测试环境仍有既有 Starlette/httpx 弃用提示。

定向测试从仓库根目录运行：

```powershell
backend/.venv/Scripts/python.exe -m pytest backend/tests/test_p5_assisted_direction_review.py -q
```
