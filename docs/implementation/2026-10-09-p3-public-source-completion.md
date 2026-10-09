# P3 全部预登记来源摘要补齐

已补齐四份预登记 Train/Dev 原件：NVIDIA 2024、Oracle 2024、工商银行 2023、隆基绿能 2023。当前 30/30 来源均绑定字节摘要；原家族分配 14 Train / 10 Dev / 6 Holdout、已有 26 条来源记录及公开已复核 160 题保持不变。正式 Task 4 继续开放。

| 最终验证 | 结果 |
|---|---:|
| 新增官方原文件下载及主体/年度身份核验 | 4 / 4 |
| 新增原文件总字节数 | 22,429,961 |
| 预登记来源摘要绑定 | 30 / 30 |
| 原来源记录与私有资格保持 | 26 / 26 |
| 家族分配 / 资格声明 | 14 / 10 / 6；合格 Holdout 声明 6 / 6 |
| 原 160 题 Gold 字节摘要保持 | 1 / 1 |
| 新旧定向回归 | 25 通过；失败 0 |
| 完整单元测试 | 2,408 通过；失败/错误/跳过均为 0；105 集成排除 |
| 格式 / mypy / Ruff / 锁 | 364 文件 / 230 源文件 / 通过 / 通过 |
| 新包逐字重建 | 6 / 6 |
| 正式入口检查 | 退出 2；来源缺口移除，其余真实缺口保留 |

SEC 通过原 DOM 的 DEI 主体、申报类型、财年和精确报告日验证，未使用生产财务抽取值。两份 PDF 通过原封面的公司名、股票代码及完整年度报告标题验证，并实际查看页图：工商银行 394 页、隆基 320 页。原件依据[SEC NVIDIA](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000029/nvda-20240128.htm)、[SEC Oracle](https://www.sec.gov/Archives/edgar/data/1341439/000095017024075605/orcl-20240531.htm)、[巨潮工商银行](https://static.cninfo.com.cn/finalpage/2024-03-28/1219429144.PDF)及[隆基发行人原报告](https://static.longi.com/601012_2024_04_30_2023_13dd4a776c.pdf)。

旧 `html-new/nvda-10k.htm` 原文 DEI 证明实际财年为 2026、期末 2026-01-25，因此拒绝作为 NVIDIA 2024 使用；实际错误缓存变为[固定回归证据](./2026-10-09-p3-public-source-completion-evidence/rejected-nvidia-cache.json)。拒绝另一主体同年度报告、精确日期错配、另一公司 PDF 封面和年度报告摘要替代，亦有来源回归。

新增[文档计划 v3](../evaluation/p3/public-source-completion-v1/document-split-v3.json)摘要为 `61a634c027426c99283e6b0f57db817047cbede9c44b76c42d7a10bc2d334508`。[来源快照](../evaluation/p3/public-source-completion-v1/source-roster-snapshot-v2.json)、[四份原件身份记录](../evaluation/p3/public-source-completion-v1/source-records.json)及[登记 split](../evaluation/p3/public-source-completion-v1/split-v3.json)单独版本化。原文仅放忽略的公开缓存，不将整份报告纳入 Git；用户原来源清单及未提交修改未覆盖。两份新 Dev 来源实际已读，记录为 seen；四份许可审核仍保留 owner_pending，未替负责人签字。

剩余真实缺口包括私有 40 题与 21 负例、公开 42 负例的语义/完整 corpus 前提、协议采纳和隔离收据。本文不把文件身份验证当作新事实标注、检索成绩或完整密封；root SSH 按用户要求保持，本轮未读取 Holdout 正文或私有 Gold。

精确结果见[质量门](./2026-10-09-p3-public-source-completion-evidence/quality/quality.json)和[重建/正式拒绝/历史保护](./2026-10-09-p3-public-source-completion-evidence/verified/verification.json)。保留既有 Starlette/httpx 弃用警告。复跑（输出必须使用新路径）：

```powershell
backend/.venv/Scripts/python.exe scripts/p3_complete_public_sources.py --cache-dir backend/var/samples/p3-public-source-completion-v1 --output-dir backend/var/public-source-completion-rebuild-new
backend/.venv/Scripts/python.exe docs/implementation/2026-10-09-p3-public-source-completion-evidence/verify.py backend/var/public-source-completion-verification-new
```
