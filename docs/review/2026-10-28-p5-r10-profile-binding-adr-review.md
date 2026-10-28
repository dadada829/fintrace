# ADR-0065 审查与提案优化

结论：保留方案A，补齐七组实施契约；[ADR-0065](../adr/0065-p5-r10-multisource-profile-binding.md)仍为提议，未实施核心代码。本次“可以优化就优化”授权用于文档修订，不作为采纳或四案业务资格批准。

## 范围与依据

审查基线为核心代码 `8157cdd` 和[原提案快照](2026-10-28-p5-r10-profile-binding-adr-review-evidence/proposal-before-review.md)。对照真实来源登记、现有输入／回执／比较、资源计量、登记加载及报告版本分支；不运行摄取、数据库或供应商调用。当前发现描述的是提案必须处理的新需求及兼容风险，不声称未实现的 v3 已存在运行漏洞。

[只读探针与精确输出](2026-10-28-p5-r10-profile-binding-adr-review-evidence/contract-review.json)验证：现有报告分支对输入 v1／v2／假设中的 v3 分别得到 `false／true／false`；这是提取实际分支表达式的比较结果，**不是 v3 解析或报告验收**。真实归档仍为32来源、14份 `unknown` XML、941字段，完整画像收据未签发。CRWD／OKTA 六条真实事实上的旧协议探针复放一致，外部清单32→31时原输入／比较摘要不变，统计状态为 `policy_unconfigured`，金融批准及新增 Gold 均0。

## 发现与文档修订

下表原稿位置均指不可变快照；“已修订”仅指提案已明确要求，代码验证留给采纳后的实施。

| 发现 | 原稿及实际依据 | 影响／真实输出 | 已修订的契约与后继验证 |
| --- | --- | --- | --- |
| F-01：新版输入可能退回旧报告语义 | [原稿:17](2026-10-28-p5-r10-profile-binding-adr-review-evidence/proposal-before-review.md:17)；[analysis.py:473](../../backend/app/diligence/analysis.py:473) | 当前分支仅精确匹配 v2，假设新增 v3 而不修正时为 `false`，会跳过 `source_validation` 并选择 report-v2 | v1→report-v2，v2／v3→report-v3；保持 `NO_DATA` 降级，旧 JSON／Markdown 逐字回放；纳入阶段1、3 |
| F-02：完整成员及跨库主体绑定不够明确 | [原稿:13](2026-10-28-p5-r10-profile-binding-adr-review-evidence/proposal-before-review.md:13)；[ReportingProfile:38](../../backend/app/diligence/inputs.py:38)、[SourceEnvironment:132](../../backend/app/diligence/contracts.py:132) | 旧画像没有发行人或来源清单字段；真实来源按四案分为4／9／8／11份，且主财务快照与来源库分开。仅 UUID、SHA 或“实际找到的清单”不能界定完整包 | 明确冻结必需范围、主体映射、环境＋doc／job身份及主财务快照对应；合法多用途合并，冲突拒绝；删源不自动缩小范围；纳入阶段1、2 |
| F-03：来源核验不能只发生在准备脚本 | [原稿:18](2026-10-28-p5-r10-profile-binding-adr-review-evidence/proposal-before-review.md:18)；[register_inputs:50](../../backend/app/diligence/store.py:50) | 现登记入口的来源核验分支针对应收款，三个顶层判断是准备者非空、应收政策及加载一致性，没有新画像来源核验。新功能若只发两个哈希，登记链路仍缺实际来源核对 | 一个画像模块集中规则，准备器／登记共用；登记以受限连接回查实际字节和身份；消费冻结内容，不增加独立切换开关或审批框架；纳入阶段2 |
| F-04：计量、合法复用及存储界限需可执行 | [原稿:36](2026-10-28-p5-r10-profile-binding-adr-review-evidence/proposal-before-review.md:36)；[inputs.py:529](../../backend/app/diligence/inputs.py:529)、[store.py:36](../../backend/app/diligence/store.py:36)、[数据库限制:22](../../backend/app/db/models/diligence.py:22) | 当前文档／原件字节只累计财务快照；32附加原件共14,370,549字节，输入内容上限1 MiB，不能把全部原件复制进输入或漏算附加来源 | 新版按来源并集计文档／字节，多用途只算一次；候选财务文档和总文档边界分别明确；最小冻结依据计入文本及输入字节，保留1 MiB限制；纳入阶段2、3 |
| F-05：摘要依赖、撤销与旧身份需一并固定 | [原稿:15](2026-10-28-p5-r10-profile-binding-adr-review-evidence/proposal-before-review.md:15)、[原稿:17](2026-10-28-p5-r10-profile-binding-adr-review-evidence/proposal-before-review.md:17)；[BusinessPolicy:266](../../backend/app/diligence/inputs.py:266)、[FrozenContract:64](../../backend/app/diligence/contracts.py:64) | 白名单属于业务政策摘要；若把完整政策摘要反向放进包，会形成循环依赖。新字段的默认 `null` 也会改变旧画像命题。在线撤权与离线确定性重放不能混为同一机制 | 写明单向摘要依赖、稳定排序、缺省省略；新版本固定新规则，旧输入拒绝新字段；撤销通过后继政策形成新输入，历史回放保留，不承诺动态撤权；纳入阶段1、2 |
| F-06：正常缺项与内容损坏的结果需区分 | [原稿:15](2026-10-28-p5-r10-profile-binding-adr-review-evidence/proposal-before-review.md:15)、[原稿:42](2026-10-28-p5-r10-profile-binding-adr-review-evidence/proposal-before-review.md:42)；[画像字段:38](../../backend/app/diligence/inputs.py:38)、[比较入口:53](../../backend/app/diligence/peers.py:53) | 原稿既要求完整包又统一描述“拒绝”，没有说明未知集团如何避免必填字符串占位。真实登记结果仍 `full_profile_receipt_issued=false` | 缺包／日期／复核为未合格，其他规则继续；错身份／摘要／超限拒绝登记或加载；v3允许显式缺画像，旧候选必填约束保持；日期绑定具体原件及适用时点，不用最大公开日推导集团；纳入阶段1、3、4 |
| F-07：画像可得日被其他规则复用为财报公开日 | [原稿:16](2026-10-28-p5-r10-profile-binding-adr-review-evidence/proposal-before-review.md:16)；[inputs.py:515](../../backend/app/diligence/inputs.py:515)、[ADR-0058](../adr/0058-p5-policy-change-timing.md) | 实际条件为 `context.disclosed_on < self.target_profile.available_on`。多来源方案使画像日期随后续控制材料推迟，直接沿用该条件会改变 R12 财报披露边界 | v3从主财务来源取独立财报公开日，画像日期只表示完整画像可得；缺主财报日期保留对应缺口，不借无画像绕过门；v1／v2保留旧语义；纳入阶段3 |

## 验证及复跑

本次实际执行：只读契约探针及旧协议工程探针复放通过；两个证据脚本 Ruff 检查和格式检查通过。数据库、HTTP及模型调用均0。未改运行代码，未把这些结果记作 v3 实现通过，也未重跑无关业务全量。

从仓库根复放，不需要连接凭据：

```powershell
$env:PYTHONUTF8 = '1'
& backend/.venv/Scripts/python.exe docs/review/2026-10-28-p5-r10-profile-binding-adr-review-evidence/check_contract.py
```

在 `backend` 目录核对两个证据脚本：

```powershell
.venv/Scripts/ruff.exe check ../docs/review/2026-10-28-p5-r10-profile-binding-adr-review-evidence/check_contract.py ../docs/review/2026-10-28-p5-r10-profile-source-contract-evidence/probe_legacy.py
.venv/Scripts/ruff.exe format --check ../docs/review/2026-10-28-p5-r10-profile-binding-adr-review-evidence/check_contract.py ../docs/review/2026-10-28-p5-r10-profile-source-contract-evidence/probe_legacy.py
```

F-07 的只读复现命令（仓库根）：`rg -n 'context.disclosed_on < self.target_profile.available_on' backend/app/diligence/inputs.py`；实际命中第515行。这是现有依赖的检查，不代表尚未实现的 v3 已跑过 R12 用例。

探针拒绝覆盖变化后的历史输出；核心分支或来源证据变化时应建立后继审查快照。文档链接、行号及提交格式检查随本次文档提交核对；后继真实来源日期和完整画像判断仍开放。
