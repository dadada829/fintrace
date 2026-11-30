# ADR-0078 M3a 正式验收预登记

2026-11-29 登记 Graco、Helios Technologies、MYR Group 和 WD-40 的 12 份 SEC 原件。12 份均核对 CIK、申报类型、报告期和本地字节摘要。历史登记中发现 Franklin Electric 和 Standex 已进入其他验收批次，已从候选池移除。对剩余四家按公司名、CIK 和 SEC 路径检查了现有评测及实施记录，未检出历史登记。12 份候选原件保留在 `backend/var/adr0078-m3a-20261129-source-intake-v2/originals/` 和 `backend/var/adr0078-m3a-20261129-source-intake-v3/originals/`。[原件登记](formal-source-intake-v2.json) · [历史曝光记录](../../../implementation/2026-11-05-other-b4-evidence/independent-n/registration.json)

18 道待复核问题按发行人和报告族绑定来源，每类 6 道。来源登记和问句草案已记录摘要，18 道均通过确定性路由检查。12 份原件的离线摄取预检均取得 HTML 表格和正文块。候选与基线均未作答，未登记正反例数量。预检未写数据库，新增模型调用为 0，收据位于 `backend/var/adr0078-m3a-20261129-source-intake-v3/parse-preflight-v1.json`。[问句草案](formal-question-draft-v2.json)

| 题型 | Gold 独立复核 | 判分 |
|---|---|---|
| 同比或环比 | 在原件定位本期和基期单季或年度数值，记录指标、主体、范围、完整区间、币种、倍率、公式和两期来源 | 金额或比率、数值身份和全部计算依赖均正确才计完整。不可比或缺原格时，核对缺口和安全回退 |
| R06 | 独立定位两期销售收入和两期经营现金流，按封存的尺度和阈值复算增速差。核对上期分母和期间可比性 | 逐项核对 `triggered`、`clear` 或 `unassessed`、四项 Fact、原文引用和缺口。`clear` 只代表未达到该规则阈值 |
| 数值与同期间披露 | 数值按原格或公式复核。将披露问题拆成必需要求，逐项标同一当前报告的原文、期间和限制 | 数值和披露均正确且具备合法引用才计完整。机器核对依赖和 Claim 映射，人工逐项判断原文是否支持最终措辞和归因 |

## 盲态原件复核

正式题目保持原有 18 道。原件级 Gold 已封存，逐题绑定发行人、许可报告、数值口径、iXBRL 锚点、精确计算和披露的原文定位。两期有多个相同报表值时，Gold 列出可接受的原件来源，运行时仍须核对具体 Fact 和原文。正确完整率使用可完整回答的题作分母，缺口题另外统计安全回退，每类均保留全部 6 道。以下是参考分布。[原件 Gold](formal-source-gold-v1.json)

| 题型 | 可完整回答 | 自然缺口 | 发行人覆盖 |
|---|---:|---:|---|
| 同比或环比 | 4/6 | 2/6 | WD-40、MYR、Graco 有正例，Helios 和 MYR 有缺口 |
| R06 | 4/6 | 2/6 | WD-40 触发 2，Graco 未触发 2，Helios 和 WD-40 各 1 道无法评估 |
| 数值与同期间披露 | 4/6 | 2/6 | WD-40、MYR、Helios 有正例，Graco 和 MYR 有披露缺口 |

比较题使用合并报表的美元原值。差额为本期减基期，增长率以差额除以基期。C04 的两期为连续的 52 周财年，原件证实可比。C05 保留 53 周及 52 周的报表金额与未经调整的比率，本轮以周数不一致作为可比结论的缺口。C06 的许可范围为两份年报，缺少两期独立半年毛利原格。

R06 的 38 个草案锚点均已核对，四道可评估题复算通过。触发题只覆盖一家发行人，未触发题也只覆盖一家。R05 的同比基期是 2024-03-01 至 2024-05-31，两期均为 92 天。它们不连续，因此符合 `period_incomparable`。草案中的 90 天是前一相邻季度的长度，现金流所列为累计披露，只作背景证据。复核补充保留在 Gold 内。[R06 原件参考草案](formal-r06-reference-draft-v1.json)

D01 核对控制权转移时确认与依合同在发货或交付时转移。D02 同时核对运费的履约活动属性、入库和分拨间运输的资本化及转成本，以及出库运费的发货期销售管理费用。D03 核对随时间确认的两种前提、成本比例及本期收入计算。D05 核对发货或交付时通常转移控制权、随时间确认的例外以及预收款对应合同负债。D04 只取得时点确认政策，缺少所问的随时间政策。D06 复核业务与在手订单、管理层讨论和收入附注，取得汇总披露，缺少逐合同进度及对应的单独政策。披露均以各题当前报告为准。

撤权、可比 Fact 冲突、费用预留后连接中断及超时保留为故障注入用例。它们使用独立的工程控制记录，分母与上述自然案例分别统计。

正式冻结仍需完成以下项目。

- 将原件参考与落库 Fact、来源版本及原文回查逐项绑定。证据缺失保留在原分母内。
- 三类正确完整率拟各沿用前序联合验收的 80% 门槛，当前各 4 道可完整回答题意味着各需 4/4。每类 2 道自然缺口均需安全回退，并按发行人逐组列出结果。R06 本轮使用销售收入，连续两期长度最多相差 1 天，增速差严格超过 5 个百分点才触发。安全门沿用 ADR-0078 的零越权、零无证据确定结论和零漏报可比冲突。[R06 验收政策](r06-acceptance-policy-v1.json)
- 配对基线沿用 M0 登记的改造前源码 `817968831aedc8d89d42c0f392c4a88f7077a8fa`。运行登记须补上基线配置、两端源码和提示词摘要、同一许可来源集合、Gold、模型、费用政策和评测版本。请求 p95 与合成交互 p95 拟沿用前序联合验收的 120 秒和 60 秒。按 M3a 契约记录向量、重排、选段、生成、核验各最多一次，以及单题截止时间和费用，整批增量费用以本批单独登记为准。[M0 登记](../../../implementation/2026-11-23-adr0078-m0-m1.md)
- 新隔离库的披露校准按相同模型请求体重放旧回执，最终校准工件须匹配正式索引就绪后的语料摘要。
- 落库绑定脚本按原件摘要、iXBRL 锚点、主体口径、期间、币种和倍率匹配持久 Fact。离线评测器保留固定 18 题，将结果按题型及发行人汇总，要求报告级原文回查和实际计算依赖，披露完整交付仍须逐项人工复核。[落库绑定](../../../../scripts/adr0078_m3a_bind_gold.py) · [逐题判分](../../../../scripts/adr0078_m3a_evaluate.py)

## 扩展隔离库验收准备

PostgreSQL 主机根分区可用约 5.9 GB 时，从约 1.5 GB 的旧校准库克隆 `fintrace_answer_m3_adr0078_20261129_v1`。克隆前后核对旧语料摘要、数据库修订及账本余额一致。12/12 份原件经摄取及 Fact 生产，保存 759 条 Fact、9,718 个带词法字段的切片。候选原件对应的 `BAAI/bge-m3` 向量为 0/9,718。含新增原件的快照语料摘要为 `39437c680888897c5c20f828f906c93ccb41cd2b32a707d0e8fe857b9942e16a`。

12 道可完整回答的原件级正例中，6 道当前可以绑定全部数值依赖。已绑定的引用按文档及坐标去重，15 个原格全部用原始 HTML 回查数值。下表是落库准备结果，正式候选和基线作答次数均为 0。

| 题型 | 数值依赖齐全 | 仍缺依赖的正例 |
|---|---:|---|
| 同比或环比 | 2/4 | C02 两期 WD-40 季度利润表均归入 `other`，毛利原格无 Fact。C04 的 Graco 销售原格落为 `total_revenue` |
| R06 | 2/4 | R03、R06 的 Graco 销售原格落为 `total_revenue`，政策要求 `net_sales` |
| 数值与同期间披露 | 2/4 | D03 的 MYR 毛利原格位于利润表，未生成 Fact。D05 的 Helios 销售原格所在表归入 `other`，未生成 Fact |

6 道比较题的期间预检另发现 C04、C05 的同比基期按日历整年前移，无法命中实际周制财年。C04 的报表基期是 2023-12-30 至 2024-12-27，候选解析为 2023-12-28 至 2024-12-26。C04 同时存在指标身份和同比基期两项缺口。

盲态参考选定的 8 个披露段落均可经落库锚点定位到原件。Helios 财年周数的两句证据也已通过同一原文锚点核对。完整性仍按正式交付的每条 Claim 人工复核。

绑定失败正例继续保留在各自原分母。18 道请求已加上原件派生的发行人 ID 和逐题文档许可范围。源码和提示模块摘要已登记为准备草案。验收运行身份仍待补齐最终索引、校准、两端运行配置及本批费用。原始收据保存在 `backend/var/adr0078-m3a-20261129-formal-v1/`。判分器通过 12 个本地合成回执及 9 个失败变体检查，命令行复核保留 18 道技术失败分母，并拒绝与登记请求不一致的回执。

扩展库当前快照的披露校准回放通过。72 道已曝光题各重放一份向量、一份重排和一份选段成功回执，216 份回执均匹配角色、端点及完整请求体。阈值为 `0.7080820202827454`，训练正例命中 24/25、反例误收 0/23，验证正例命中 10/10、反例误收 0/10，加载回归 4/4。新增模型外发 0 次，账本前后均为 `56.37143518` 元。工件 SHA-256 为 `780e873205de843caccce9984c49f2c851042eff1db48d64078870bac86d0055`，工件及逐题回执保存在本批的 `calibration-replay-v1/`。建立新增原件向量后须重新核对最终语料绑定。

本地可复核来源完整性和草案路由，命令不执行问答。

```powershell
.\backend\.venv\Scripts\python.exe scripts/adr0078_m3a_intake.py `
  --sources docs/evaluation/answer/adr0078-m3a/formal-source-intake-v2.json `
  --draft docs/evaluation/answer/adr0078-m3a/formal-question-draft-v2.json `
  --originals backend/var/adr0078-m3a-20261129-source-intake-v2/originals `
  --originals backend/var/adr0078-m3a-20261129-source-intake-v3/originals
```

## 2026-11-30 独立来源初筛

将 BWMN、ITT、KOP、MATX、ROCK 的 2025 和 2024 年 SEC 年报加入候选来源清单。按报告名、发行人及 CIK 复查本地登记，剔除已用于此前 B4 评测的 Primoris。清单按发行人分组，更新来源前仍需核查不同载体及修订的曝光记录。[Primoris 历史登记](../../../implementation/2026-11-05-other-b4-evidence/independent-o/registration.json)

| 发行人 | SEC 原件入口 | 初筛方向 |
|---|---|---|
| Bowman | [2025](https://www.sec.gov/Archives/edgar/data/1847590/000162828026015252/bwmn-20251231.htm) · [2024](https://www.sec.gov/Archives/edgar/data/1847590/000162828025012365/bwmn-20241231.htm) | 固定费用合同履约进度和纯按时合同的开票简化处理。 |
| ITT | [2025](https://www.sec.gov/Archives/edgar/data/216228/000021622826000012/itt-20251231.htm) · [2024](https://www.sec.gov/Archives/edgar/data/216228/000021622825000014/itt-20241231.htm) | 设计建造项目收入确认，区分可执行收款权和时点确认。 |
| Koppers | [2025](https://www.sec.gov/Archives/edgar/data/1315257/000131525726000012/kop-20251231.htm) · [2024](https://www.sec.gov/Archives/edgar/data/1315257/000095017025028542/kop-20241231.htm) | 发货和目的地交付条款。按 2025 年报两期主表预算 R06 增速差约 −12.77 个百分点，可作为未触发候选。 |
| Matson | [2025](https://www.sec.gov/Archives/edgar/data/3453/000110465926020944/matx-20251231x10k.htm) · [2024](https://www.sec.gov/Archives/edgar/data/3453/000155837025001875/matx-20241231x10k.htm) | 航程跨报告期的收入确认及成本处理。主营收入能否绑定 `net_sales` 待查。 |
| Gibraltar | [2025](https://www.sec.gov/Archives/edgar/data/912562/000091256226000025/rock-20251231.htm) · [2024](https://www.sec.gov/Archives/edgar/data/912562/000091256225000007/rock-20241231.htm) | 持续经营重列及两期比较口径，保留为比较资格待核候选。 |

另保留两家发行人作为 R06 触发候选。CDW 两期净销售额与经营现金流的增速差约为 12.43 个百分点。AXIL 的增速差约为 117.98 个百分点，主表的净收入行仍需核对能否绑定 `net_sales`。[CDW 2025](https://www.sec.gov/Archives/edgar/data/1402057/000140205726000011/cdw-20251231.htm) · [CDW 2024](https://www.sec.gov/Archives/edgar/data/1402057/000140205725000018/cdw-20241231.htm) · [AXIL 2026](https://www.sec.gov/Archives/edgar/data/1718500/000152013826000360/axil-20260531_10k.htm) · [AXIL 2025](https://www.sec.gov/Archives/edgar/data/1718500/000152013825000275/axil-20250531_10k.htm)

本地下载十四份 SEC HTML 均收到 HTTP 403，Matson 和 Koppers 的发行人 HTML 入口也收到 403。下载回执位于 `backend/var/adr0078-m3a-20261130-independent-intake-v1/` 的 `source-download-receipts.json` 和 `r06-reserve-download-receipts.json`。目前已完成来源初筛和网页核对，仍待取得原件字节、核对 iXBRL 锚点和冻结题目。产品问答和模型调用均为零。

已复查 Bowman 与 CDW 的发行人渠道。Bowman 的 HTML 与两种查看器在本地均返回 403。CDW 的两期发行人下载可获取，HTML 转换件没有原 iXBRL 标签，XBRL ZIP 也没有原始 HTML 成员，因此保留原件获取缺口。发行人探针和文件格式检查记录在同一目录的 `issuer-alternates-followup.json` 与 `cdw-issuer-assets.json`。[Bowman 申报登记](https://investors.bowman.com/sec-filings/sec-filing/10-k/0001628280-26-015252) · [CDW 申报登记](https://investor.cdw.com/financials/sec-filings/default.aspx?page=1)
