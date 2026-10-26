# P5 R10 四案画像准备及申报元数据

日期 2026-10-26，基线 `b866ea7`。六原则及 A 政策采纳后，已汇合四案真实规模归属、14 项业务／成本来源命题及 14 项控制上下文，生成四份逐公司画像准备材料。没有把政策批准迁移为公司画像批准，也没有构造缺少集团／复核字段的运行 `ReportingProfile`。

| 范围 | 最终结果 |
| --- | --- |
| 画像准备 | 4 份；各自绑定政策摘要、收入事实、原件及业务／控制来源，明确阻断原因 |
| 官方元数据 | SentinelOne／Rubrik 新取 2 份 SEC submissions；CrowdStrike／Okta 复用 2 份已冻结快照；4 项固定年报唯一匹配，4 项截止日前 DEF14A 候选唯一定位 |
| 年报申报日 | SentinelOne、Rubrik 为 2026-03-19；CrowdStrike、Okta 为 2026-03-05 |
| 代理候选申报日 | SentinelOne 2026-05-13、Rubrik 2026-04-15、CrowdStrike 2026-05-05、Okta 2026-05-07；均早于固定截止 2026-10-18 |
| 检查 | 15 通过，失败／错误／跳过各 0；四脚本 Ruff／格式检查通过 |
| 资格及增量 | 运行画像／画像回执／业务同业准入／经济集团批准各 0；新 Gold／来源家族／写库／模型 0，Gold 74（36 正／38 负）保持 |

官方元数据：[SentinelOne](https://data.sec.gov/submissions/CIK0001583708.json)、[Rubrik](https://data.sec.gov/submissions/CIK0001943896.json)、[CrowdStrike](https://data.sec.gov/submissions/CIK0001535527.json)、[Okta](https://data.sec.gov/submissions/CIK0001660134.json)。本批只用固定年度、申报号、表单和截止日前记录；新取得的多期间快照不是截止日当天的缓存，其他期间未用于补值。浏览入口对 SentinelOne 未返回可读内容，固定 HTTPS 字节读取通道取得两份 JSON；没有换主体或读取新代理正文。

SEC DEF14A 的 `reportDate` 不自动作为财年末或持股基准日，例如 CrowdStrike 候选的该字段为 2026-06-17，而申报日为 2026-05-05。画像 `available_on` 仍为空：年报申报日、持股时点与完整画像所用原件的可得性需要分别绑定，不能将元数据日期直接填入完整画像。

Rubrik 共同 SaaS 画像继续依已采纳原则暂缓；SentinelOne 本年度服务／库存影响仍未独立量化；Okta／CrowdStrike 跨类别与服务成本映射仍须适用复核。四案最终控制集团均未核验，实际意见与完整命题回执尚缺；规模带相同不关闭这些门。

结果及复跑见[证据说明](../review/2026-10-26-p5-r10-profile-preparation-evidence/README.md)与[汇总](../review/2026-10-26-p5-r10-profile-preparation-evidence/summary.json)。台账字段名误用造成的一次正文读取前门禁失败已修正，失败源码及日志保留 private；实际新元数据两次获取均成功，缓存重放不发网络。没有改产品／依赖／迁移或重复全量后端门禁。下一阶段自动按唯一候选补代理来源，再核验控制时点与画像证据；不重复询问已采纳政策。仅本地提交，未 push，并行修改保留。
