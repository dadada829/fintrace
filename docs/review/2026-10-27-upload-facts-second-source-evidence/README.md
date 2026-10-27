# 上传事实独立SEC第二来源首批实测

日期：2026-10-27，依据用户“做下一步”。本阶段已完成官方来源盘点、固定申报版本绑定、191条事实的独立表示比对和缺口分类。**106条match、85条no_data、0条mismatch／rounding_diff；可验证覆盖106/191＝55.50%。** 不把106/106匹配率当作191条事实的总体准确率，也不据此关闭P2／P5正式门。

对象为实现8dbd7ed及复验d6fd192的同一app摘要`a10fcdc77ac62d309973ad2256c7ef14d2f97c675f95baeb2ab2ed0e8f3deccd`及隔离库`fintrace_upload_facts_4995d76e7b5c`。当前191条源格和旧十一项金融检查重新只读回查，与冻结结果一致；产品代码未改，复用有效391定向／20真库和完整实现提交门禁。本批证据与边界测试12通过，失败／错误／跳过0，无外部依赖告警。

## 最终结果

| 来源 | 原事实数 | match | no_data | mismatch | 已验证覆盖 |
| --- | --- | --- | --- | --- | --- |
| Chevron FY2025 | 113 | 54 | 59 | 0 | 54/113＝47.79% |
| Rubrik FY2026 | 78 | 52 | 26 | 0 | 52/78＝66.67% |
| 合计 | 191 | 106 | 85 | 0 | 106/191＝55.50% |

实际结果均为Decimal金额乘来源倍率后比较；按公司、已绑定accession、指标映射、概念（原格有时）、scope、币种、期间类型及完整起止过滤。191条的旧xbrl_agreement均保持no_data，本次结果是独立校验记录，**没有回写旧事实或旧事实作业，没有启用上传自动外联，也没有声称上传接口已经展示106条match**。

### 85条未验证的原因

| 分类 | CVX | RBRK | 合计 | 处理 |
| --- | --- | --- | --- | --- |
| 指标没有已登记SEC概念映射 | 31 | 24 | 55 | 保留no_data；包括新递延收入分层等，不能只为提高覆盖率添加未经核对的映射 |
| 原格概念与已有指标映射不一致 | 4 | 0 | 4 | CVX现金、长期债务各2条；保留原格概念限定，不借其他概念数值相近放行 |
| 仅其他accession存在可比记录 | 6 | 0 | 6 | CVX两年各前三季所得税；不借其他报告版本，也不在本批改算Q4或重述 |
| 绑定版没有相同概念／币种／完整期间记录 | 18 | 2 | 20 | 保留no_data；不按frame／fy／fp的近似年份补齐 |

“其他accession有可比记录”只说明能形成比较候选，不保证那个版本的金额一致。无数据不是0、不是通过，也不等于抽取错误。本批没有真实mismatch，因此未编造重述／舍入／来源冲突／抽取错误的差异分类；负向测试中故意破坏倍率得到的mismatch不计入真实成绩。

## 来源及版本

| 公司 | SEC accession | Form／报告期末 | 披露日 | 独立官方响应 |
| --- | --- | --- | --- | --- |
| Chevron | 0000093410-26-000078 | 10-K／2025-12-31 | 2026-02-24 | Company Facts，HTTP200，4810683字节 |
| Rubrik | 0001943896-26-000013 | 10-K／2026-01-31 | 2026-03-19 | Company Facts，HTTP200，576280字节 |

已有缓存包括两家submissions元数据、Chevron SEC原件版本证据及Rubrik发行人IR原件／XBRL ZIP；没有发现这两家的Company Facts JSON缓存。本批仅新增两次免费官方Company Facts数据GET，各一次、重试0；复用仓库既有声明式User-Agent，不伪装浏览器。原始响应按解压后的HTTP实体字节保存，并以确定性gzip归档，解压SHA与下载收据逐一核验。未下载新年报、未读取保护正文、未新增公司或恢复未见资格。

CVX沿用原SEC filing index与原件变体证明。RBRK由已登记CIK／发行人PDF链接、Form10-K封面、2026-01-31期末、物理121页2026-03-19签字日期和缓存submissions唯一10-K行绑定；发行人索引原始字节SHA与既有下载收据一致。本批不声称发行人PDF与SEC HTML字节相同，也不以金额碰巧匹配来选择accession。两份JSON均通过CIK核验，所选accession原始记录的form／filed与绑定一致。

SEC说明Company Facts聚合标准taxonomy、适用于整个申报实体的数据，frames则按近似日历期间组织；本批按完整日期和accession过滤，不借frame近似匹配。它是从SEC API另取的官方表示，与上传原件有独立的获取和处理链；仍来自同一发行人的同一申报，**不是第二份独立审计意见**。[SEC API文档](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)、[公平访问说明](https://www.sec.gov/about/developer-resources)（核对日期2026-10-27）。

## 有效的边界证据

12项离线证据检查覆盖：两份原始响应身份／SHA／accession；全部191条结果重放；每个真实match在源概念限定后仅有一个合格概念；错CIK、错申报版本、错币种、错发生额起点均no_data；故意错倍率为mismatch；同期间总净利润与归母净利润异值不能挑一个相等值；其他accession不能混入；旧191事实和默认生产状态保持。

特别是CVX年度净利润原格概念ProfitLoss，2025值12485百万USD；同报告NetIncomeLoss为归母12299百万USD。保留原格概念时匹配12485；去掉概念限定后出现异值并返回no_data，未选取“刚好相等”的值。实际106条match均只有一个合格概念，不靠这种数值选择。

来源登记及比较没有改变原提取／冲突／计算规则，没有新增付费或模型调用；Gold仍74（36正／38负），旧冻结库和保护库未写。正式金标准分母、画像和生产门均未关闭。本批106个可比较项不直接计入原P2冻结成绩或金融Gold。

## 后继接线

下一阶段应将已冻结官方快照作为**新事实作业**的明确输入，以原件SHA＋CIK＋accession＋官方响应SHA绑定，版本不一致则拒绝续跑；使用本地快照、不让普通上传默认联网，缺映射或缺快照继续no_data，差异沿用既有mismatch资格策略。旧作业不回写，新run单独验收。该自动作业输入绑定本阶段尚未开发，不能用本批报告替代它或完整上线端到端验收。

## 复跑及证据

仓库根用backend/.venv/Scripts/python.exe -B运行本目录fetch.py、compare.py；已有收据／缓存复用，不新增请求，冻结结果不同即拒绝覆盖。运行本目录test_evidence.py可离线复现12项检查。完整命令见[commands.txt](commands.txt)。

[最终汇总](summary.json)、[191条比较](comparisons.json)、[绑定版本](version-bindings.json)、[下载收据](download-receipts.json)、[原始响应归档索引](source-archives.json)、[实际适配观察值](official-observations.json)、[旧事实状态](facts-before-validation.json)、[12项JUnit](evidence-tests.xml)。149条适配观察值含一对多指标映射，不作为独立金融事件计数。文件SHA及来源曝光记录见evidence-manifest.json和exposure-receipt.json；完整HTTP实体保存在两份json.gz中，凭据仅在私有resources.json。
