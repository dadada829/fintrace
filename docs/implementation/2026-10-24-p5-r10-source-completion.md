# P5 R10 原件后继、完整期间补证与 PDF 输入诊断

- 日期：2026-10-24（Asia/Shanghai）。
- 承接：[R10 固定候选研究](2026-10-24-p5-r10-peer-admission-research.md)、推进方案工作包 A/E。
- 状态：本轮原件/期间补证与输入诊断完成；同业业务准入和 P2 合格后继输入仍开放。

## 1. 本轮结果

[离线摘要](../review/2026-10-24-p5-r10-source-completion/summary.json)：新增 **1 份完整年报、2 份 XBRL 附件包**。Rubrik 新增 3 个 PDF 源格、1 条毛利算式核验通过；Rubrik、SentinelOne 共 **2 个完整年度期间及 6 个 PDF/XBRL 金额匹配**通过。两种格式来自同一次申报，是同源确认，不是独立第三方或交易所交叉校验。

现有原流程对 Rubrik 完整 PDF 解析出 **191 张表、0 条解析告警**，收入/成本/毛利各有 8 个跨期间候选，但 **准确年度候选为 0**。单页诊断的 9 个候选均只有 `year` 精度。来源核验通过没有被冒记为运行输入准入。

有完整原件摘要的曝光后继为 **56 文件/47 家族**；CrowdStrike 仍为 1 个仅网页曝光家族，合计仍是 **48 个曝光家族**。同业准入 0、新增 Gold 0、累计开发 Gold 69；模型发送、数据库写入和保护主体重叠均为 0。

## 2. 来源和期间证据

| 项目 | 本轮证据 | 结论 |
| --- | --- | --- |
| Rubrik FY2026 完整原件 | [发行人申报入口](https://ir.rubrik.com/financials/sec-filings/sec-filings-details/default.aspx?FilingId=19268700)链接的 127 页 PDF，1,287,649 字节；第 84 页合并利润表已渲染核对 | 3 个源格、年度列、千美元量级和毛利算式通过；原件本地保存、摘要冻结 |
| Rubrik FY2026 XBRL | 同一入口链接的附件包，330,293 字节；实例 `rbrk-20260131_htm.xml` | CIK 1943896、无分部/场景维度的年度上下文、USD 及主表三项金额一致 |
| SentinelOne FY2026 XBRL | 上轮已保存的发行人 10-K 入口链接的附件包，331,691 字节；实例 `s-20260131_htm.xml` | CIK 1583708、年度上下文、USD 及上轮 PDF 主表三项金额一致 |
| CrowdStrike FY2026 | 本轮官方 IR 年报及申报入口、发行人 GCS 镜像均返回 403 | 完整可重放原件缺口继续保留，固定名单未替换；已曝光资格保留 |

两案准确期间均为 **2025-02-01 至 2026-01-31，365 天**；发行人入口显示申报日期 2026-03-19，早于本批截止 2026-10-18。核对实例中所有同概念、同合并年度的重复披露，金额冲突会拒绝，不将重复出现次数累加成额外事实或独立样本。

完整原件、链接、字节/hash 见 [sources.json](../review/2026-10-24-p5-r10-source-completion/sources.json)；ZIP 内实例摘要、概念、上下文及重复事实 ID 见 [xbrl-confirmation.json](../review/2026-10-24-p5-r10-source-completion/xbrl-confirmation.json)。包内成员作为同源附件保存，不把每个 XML 文件虚增成新的独立年报。

## 3. 业务可比性的实质缺口

本轮完整核对 Rubrik PDF 第 68～69、89～91 页的收入确认、成本和会计政策。原文披露：期限许可证含提前确认收入，SaaS 收入按期间确认；客户重大权利的行使/放弃影响收入；其他收入和成本含设备与服务，转向 SaaS 还会改变托管成本。

因此，本轮助手建议是 **暂缓把 Rubrik 放入共同 SaaS 画像**，先补产品组合、收入确认及成本分类对毛利的影响。该建议是输入可比性判断，既不是 R10“值得提醒”的人工标签，也不是已批准的行业排除政策。SentinelOne、Okta 的业务差异与规模/集团独立性复核也仍需完成。

Rubrik 的准确期间已获来源证据，但仅期间相同不足以批准同业。画像收据、资格白名单、规模带、最少 peers 数及 IQR 参数均未改动。

## 4. P2 原流程诊断及下一步

[完整原件探针](../review/2026-10-24-p5-r10-source-completion/native-probe.json)实测了现有 `parse_document → extract_facts`。这是解析/抽取检查，没有调用 Committer、写 facts 或创建开发快照；0 解析告警不能代替输入资格检查。

[单页定位](../review/2026-10-24-p5-r10-source-completion/period-diagnosis.json)仅在内存中复制原件第 84 页：2026/2025/2024 年的收入、成本、毛利均有数值候选，但 `period_start=null`、`period_precision=year`，`period_end` 是对应年份的 12-31 占位。这没有声称真实财年为 12 月结束；它也不足以承接 XBRL 已证实的准确年度。

下一步先定位 PDF 月日标题与年度列的解析关联，评估能否在现有年度抽取契约内补产；若需要把外部 XBRL 附件作为期间权威，则先形成明确的来源绑定和版本方案。不能直接改写候选起止日或旧冻结事实，也不能用临时单页副本代替完整原件投入生产。补产后按真实原件回归，再走既有摄取/版本流程。

其他保留事项：Okta 精确起止期间的结构化来源、CrowdStrike 原件、四案业务/成本/规模画像及独立参考标签。D2～D3-B 继续开放，三份 M4 目标及旧报告保持。

## 5. 复跑与验证范围

```powershell
# 快速离线核验来源、金额、期间、曝光后继及已运行探针的代码绑定
backend/.venv/Scripts/python.exe docs/review/2026-10-24-p5-r10-source-completion/verify.py --check

# 需要重新测量原流程时显式运行；完整 PDF 探针比快速复核慢
backend/.venv/Scripts/python.exe docs/review/2026-10-24-p5-r10-source-completion/probe_native.py --run
backend/.venv/Scripts/python.exe docs/review/2026-10-24-p5-r10-source-completion/diagnose_period.py --run
```

本次实际完成完整 PDF 探针、单页定位、源格/期间离线重放、三个脚本的 Ruff 检查和格式检查。快速复核重算来源证据并校验已有探针的来源/源码绑定，不冒称再次运行了完整 PDF 探针。未修改运行代码，不重复无关全量单元或集成测试。
