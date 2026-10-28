# ADR-0065 原财务PDF公开日补证及后继登记

已补齐S／RBRK两份原财务PDF的日期依据，并将13缺口后继候选完成真实登记提交和新会话回读。四案业务画像仍未批准。

## 来源与日期

[SentinelOne申报详情](https://investors.sentinelone.com/financial-info/sec-filings/sec-filings-details/default.aspx?FilingId=19268849)和[Rubrik申报详情](https://ir.rubrik.com/financials/sec-filings/sec-filings-details/default.aspx?FilingId=19268700)均在同一条Form 10-K记录内声明2026-03-19，并链接当前选择的原PDF URL。逐项核对本地原PDF字节／SHA后，将该记录作为原件日期凭据；没有借用不同版本的ARS或PDF签署日。页面是本轮取回的发行人日期声明，不是2026-03-19当天取得的历史网页快照。

[Okta年度目录](https://investor.okta.com/financials/annual-reports/default.aspx)确实链接所选原PDF，但没有具体公开日。其协议相对链接`//`已按页面基址规范化，不能因首次匹配遗漏误报未找到；修订结果保留旧快照。年报内信函日期、另一份ARS或第三方转载时间均没有自动写入该PDF日期，Okta继续未知。

## 精确结果

| 范围 | 最终结果 |
| --- | --- |
| 发行人页面 | 3份完整HTML归档，2份有原PDF对应的具体日期，1份只有年度目录链接 |
| 主财报原件公开日 | 由1／4增为3／4；新候选运行缺口15→13：1日期＋4适用性＋4技术资格＋4完整画像复核 |
| 日期／原件绑定检查 | 6通过，0失败／错误／跳过；同记录绑定、错PDF、借用页脚日期及冲突日期均验证 |
| 新候选实际登记 | 36引用／3受限来源环境；真实提交后新会话回读一致，report-v3保留12事实来源状态及13画像缺口，整体degraded |
| 来源账本 | 102文件／51家族，保守排除203主体；CRM／IBM保护交集2不变，未打开旁及主体正文 |
| 金融资格 | 新批准0、新Gold0、模型调用0；原Gold74及统计／M4／M5／生产门保持 |

新增曝光扫描沿用原缓存公司名称与扫描算法，新增`BANNER CORP`保守匹配，命中并不证明读取过该公司金融正文。三份发行人页面沿用各自既有家族；没有新读其他年度PDF或新建家族。

[来源与日期结果](../review/2026-10-29-p5-r10-primary-publication-evidence/issuer-page-results-v2.json)、[后继准备汇总](../review/2026-10-29-p5-r10-primary-publication-evidence/summary.json)、[真实登记回执](../review/2026-10-29-p5-r10-primary-publication-evidence/registration-result.json)、[报告](../review/2026-10-29-p5-r10-primary-publication-evidence/report.json)及[最终测试XML](../review/2026-10-29-p5-r10-primary-publication-evidence/publication-tests-final.xml)分别保存。准备汇总中的`registered=false`是登记前快照，实际提交以独立登记回执为准；此前15缺口候选和51缺口验收输入均不改写。

实际输入SHA为`e6add7fe27e527fb5b04d1cd0d9aa955a374a49ec44459ea41b187ce0e240927`。写入仍使用负责人运行的随机自有schema夹具，提交后回读，结束清理；不是留存业务部署或工程账户下的生产验收。工程画像字段不转为正式业务字段，未签发`human_verified`或自动更新业务白名单。

## 复跑与接续

仓库根执行`backend/.venv/Scripts/python.exe scripts/p5_primary_publication_followup.py --build-candidate`，使用已冻结网页离线核对页面结果、候选、账本及曝光边界；实际一致。定向pytest入口为证据目录`test_publication.py`；脚本及证据测试Ruff／格式通过。核心代码没有变化，复用上一阶段仍有效的业务全量检查。

`scripts/p5_register_publication_candidate.py`是有写入的历史验收入口，已有回执时拒绝重跑。需要后继验收时另建候选及证据目录，不覆盖本轮结果。

接手使用本目录`dataset-with-publication-pages.json`及`exposure-exclusions.json`作为最新来源与曝光边界。继续补Okta所选PDF的直接可得性依据，并整理适用时点及完整画像签收；控制包“通过”和旧四项业务意见保持原范围，不重复询问，也不补签最终集团。真实业务草稿的未知字段不由本轮工程缺口计数替代。
