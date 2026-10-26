# R10 四案控制及合并范围上下文

4 份既有 PDF、14 项助手来源命题、15 个版面块／11 原页；11 项检查通过。合并范围可定位，最终控制集团及独立业务画像仍未获批准，不签收据或增加白名单。Gold 74、网络下载／写库／模型增量均为 0。

[阶段记录](../../implementation/2026-10-26-p5-r10-control-context.md)、[短锚点及精确原块定位](source-records.json)、[视觉核对记录](visual-review.json)、[汇总](summary.json)。完整原块和 11 个 Poppler PNG 留在 `backend/var/p5-r10-control-20261026/`，源 PDF 保持不变，短锚点只折叠空白，不冒称运行原文片段或 UUID。

在仓库根离线回放（只读取已登记固定原件及渲染图，不连数据库／网络）：

```powershell
& backend/.venv/Scripts/python.exe -B docs/review/2026-10-26-p5-r10-control-evidence/verify.py
& backend/.venv/Scripts/python.exe -B docs/review/2026-10-26-p5-r10-control-evidence/record_result.py
```

日期、发行人与投资机构的控制关系指向、实益所有权与登记持有人、集体票权与单一控制主体分别保留。年度来源及对应保护主体先核验才读取，不恢复任何未见资格。新画像与规模政策须依实际决定及适用复核接续。
