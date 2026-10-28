# Okta完整等价公开日依据及收入角色对齐

已按ADR-0065的明确跨格式证据要求补齐Okta主财报内容公开日2026-05-07，并对齐本批原生合并收入角色；原财务PDF及快照保持，CRWD原完整签收不改写。

## 实际取得与比较

固定[官方ARS原件](https://www.sec.gov/Archives/edgar/data/1660134/000166013426000039/oktainc-2026ars.pdf)本轮首次完整取得，21,021,553字节，SHA为`a95eeb7faa6d1bbb04916771bce588d895577b9a6cf722f9c5e12078b900f9ec`。24MiB上限、单次请求、自动重试0；完整原件存本地private，未将大文件提交Git。此前响应头及工具大小拒绝记录不改写。

| 比较 | 最终结果 |
| --- | --- |
| 页数及页面范围 | 191／191，完整连续页，无删页或抽样 |
| 原始提取文字 | 189／191完全一致；差异仅第1／191页标题多一个空格 |
| 仅规范化空白后的文字 | 191／191一致，不删除数字或修改符号 |
| 72dpi页面像素 | 191／191逐像素一致 |
| 144dpi页面像素 | 191／191逐像素一致，页面尺寸一致 |
| 字节／元数据 | 不同；IR原PDF SHA仍为`460058378ee32af9e4a8a8ee9aa1c102b439aec7cda0caa1220feb3ea9e44cc1` |

官方申报日从原冻结SEC元数据按准确accession `0001660134-26-000039`、ARS类型及文件名取出，并核对元数据归档SHA。用完整文档内容与视觉等价作为ADR-0065要求的明确跨格式依据，绑定**内容公开日**，不声称9MB原文件被SEC同字节归档，也不使用PDF创建／签署日或第三方转载时间。

[逐页144dpi证据](../review/2026-10-29-p5-r10-okta-pdf-equivalence-evidence/comparison-144dpi.json)、[两页文字差异](../review/2026-10-29-p5-r10-okta-pdf-equivalence-evidence/text-differences.json)及[日期证明](../review/2026-10-29-p5-r10-okta-pdf-equivalence-evidence/publication-proof.json)分别保存。原“不同长度不转移日期”的历史结论对应当时未取得正文的状态，本次不是仅凭同名或同年改写该判断。

## 收入角色及后继登记

旧工程候选沿用AAPL夹具的`net_sales`，本批四案原生合并收入却是`total_revenue`。此前其他画像未合格，未实际进入该同行取数路径。新候选从四案每个准确期间唯一真实收入事实绑定`total_revenue`，不改金额、公式口径或统计参数。旧输入和旧报告不重写。

6项定向检查通过：完整191页匹配、缺页／文字／像素／像素摘要异常拒绝，以及真实财务快照的收入角色回归。正向同业比较中的未签收Okta画像仅为明确`qualified_automatic`工程夹具，不登记该夹具、不生成业务批准或Gold。旧角色得到`missing_or_ambiguous_metric`、新角色可取真实值；样本量及IQR依旧未配置。

[新候选](../review/2026-10-29-p5-r10-okta-pdf-equivalence-evidence/registered-candidate/inputs.json)以CRWD为目标，保留其真实签收；四份主财报内容公开日4／4，总画像缺口10→9，其他三案完整签收仍空。36引用／3受限环境实际复核、随机自有schema提交及新会话回读一致，12条事实来源状态保持、report-v3降级；自有schema结束清理，不称留存部署。[登记回执](../review/2026-10-29-p5-r10-okta-pdf-equivalence-evidence/registered-candidate/registration-result.json)的输入SHA为`eb35b28f374e76cfe4a6bf6a849ae18659a9c21029fdb8b102a8514a28dfbd33`。

新增1份官方ARS，最新来源为本目录`dataset-with-official-ars.json`：103文件／51家族；191页文字与既有已曝光原件一致，沿用原内容的203主体保守排除、CRM／IBM保护交集2，不打开旁及主体正文。新Gold、模型调用0。Ruff／格式及定向检查通过，核心未改，复用仍有效的v3业务验收。

复跑比较：`scripts/p5_compare_okta_publication.py --high-resolution`（已有原件缓存时离线比较）；日期及角色准备：`scripts/p5_bind_okta_equivalent_publication.py`和`scripts/p5_register_okta_equivalence.py`不加`--register`。历史登记入口遇已有回执会拒绝重跑。对应6项检查见本证据目录`test_equivalence.py`及`equivalence-tests.xml`。
