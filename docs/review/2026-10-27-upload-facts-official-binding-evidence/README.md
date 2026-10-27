# 上传事实本地官方参考接线与同源验收

2026-10-27，承接用户“做下一步”。**接线已实现并完成本阶段验收**：两份真实原件经完整应用上传，自动识别主体2/2，新写入191条事实，受限reader逐格回查191/191；106条match、85条no_data、0条mismatch／rounding_diff，覆盖106/191＝55.50%。这是已登记开发样本的可验证覆盖，不是全部财务事实的准确率或P2/P5正式退出成绩。

实现提交`425adc0`；唯一app摘要`232b93c265ce0cfa718908d4dd200336a7be6b31b963a24bb849010c60f982cd`。最终实例`fintrace_upload_facts_bea4f49cdfcb`，writer为`ft_upload_app_bea4f49cdfcb`，reader为`ft_upload_ro_bea4f49cdfcb`（SELECT-only）。本候选86项定向单元、26项真库检查全部通过，失败／错误／跳过均0；六个受影响模块mypy及完整强制实现提交门禁通过。保留既有Starlette/httpx TestClient弃用告警。

| 原件 | 当前有效事实 | match | no_data |
| --- | ---: | ---: | ---: |
| Chevron HTML，accession 0000093410-26-000078 | 113 | 54 | 59 |
| Rubrik PDF，accession 0001943896-26-000013 | 78 | 52 | 26 |
| 合计 | 191 | 106 | 85 |

## 最终行为

部署方显式配置本地参考清单及SHA。上传只按原件SHA命中已登记申报版本，把清单摘要、CIK、accession、响应SHA和观察值一起冻结进事实作业输入；清单摘要参与作业处理身份，状态查询、指定历史补产、重复上传、确认和恢复沿用同一身份。执行及恢复只读取冻结观察值，缓存文件移走仍可续跑；新作业登记时响应丢失／摘要变化则报错。未登记原件仍为no_data，不凭公司身份去联网补齐。

沿用既有概念映射、期间／币种／合并范围、唯一Committer及mismatch读侧策略。候选校验计数和当前有效事实计数分别返回；旧事实因幂等门保留no_data时，不会把候选match冒充当前事实状态。不同配置不能续跑旧作业，恢复器不自动认领其他配置／处理摘要的作业。错误官方主体导致事实事务全部回滚。

本批旧十一项财务检查保持，Rubrik既有三指标快照3/3一致。85条no_data仍沿用上阶段缺口分类：55未登记指标映射、4原格概念不符、6仅其他accession可比、20绑定版本没有精确记录；不为覆盖率修改映射或挑选刚好相等的值。Company Facts是同一发行人申报的另一官方表示，不是第二份独立审计意见；申报版本与原件资格依据见[前阶段绑定与收据](../2026-10-27-upload-facts-second-source-evidence/README.md)。

## 启用边界与复做

默认配置保持auto_facts_enabled=false。本地参考只在登记的新独立开发实例启用，不能直接把本批配置复制到保护库。配置项为ingest.official_reference_manifest_file及official_reference_manifest_sha256，路径与64位摘要必须同时提供；清单示例见[manifest](official-reference-manifest.json)，摘要为`67da078f78d7e25d088ababf1801bb2c4b1ebd6eae62d228cac9fd1ebe2b1d5c`。参考响应路径限定清单目录，解压体积有上界，HTTP用户不能提供任意观察值或本地路径。

本阶段新下载0、模型调用0、Gold增量0，Gold保持74（36正／38负）；旧冻结库和旧作业不回写，生产关闭。完整上线报告链、其他上传原件的覆盖与85条缺口仍是后继工作，不能据本批自动放行。前一格式候选和测试输入缺概念导致的no_data反例保留在initial-candidate及initial-controlled-fixture-tests.xml；最终数字只取本页同一候选。代码格式变化后的候选重新建库实跑，未混用前一候选证据。

[最终汇总](summary.json)、[完整应用回执](application-results.json)、[reader原格与状态](reader-results.json)、[逐条校验状态191/191](individual-validation-replay.json)、[旧十一项检查](financial-checks.json)、[单元JUnit](unit-tests.xml)、[真库JUnit](integration-tests.xml)、[曝光边界](exposure-receipt.json)、[命令](commands.txt)。文件SHA由evidence-manifest.json冻结；凭据只在私有resources.json。复做须用登记的新库与新输出目录；run.py遇到已封存输出只复核同一候选并保留原回执，处理摘要不同则拒绝覆盖。
