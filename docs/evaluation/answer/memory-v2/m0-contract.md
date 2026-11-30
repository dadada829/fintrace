# ADR-0079 MV2-M0 开发契约与 V1 基线

2026-11-30（Asia/Shanghai）。开发契约 v1 和离线评分入口已验证，校准和独立题单待冻结。适用范围见 [ADR-0079](../../../adr/0079-memory-v2-hybrid-layered-memory.md) 及 [FinTrace V1.0 G4](../../fintrace-v1-acceptance.md)。

## 现有 V1 路径与接入点

| 现有行为 | V2 接入边界 |
|---|---|
| PostgreSQL 已保存会话和轮次。`last_admitted_turn_seq` 在新轮受理时递增，会话内 `seq` 和请求键各自唯一。 | 沿用原始 `seq`。历史轮次必须能证明属于当前代次。 [会话与轮次模型](../../../../backend/app/db/models/conversations.py) |
| `ConversationContext` 保存一个 `Focus`，带 `pending`、`blocked_reason` 和逐字段来源。`resolve_question` 支持当前焦点追问及绑定轮次和范围版本的澄清回复。 | 普通问题复用 V1。只有识别到历史指代且通过硬约束才进入 V2 分支。活动焦点投影继续符合 V1 schema。 [上下文契约](../../../../backend/app/conversations/schemas.py) · [解析器](../../../../backend/app/conversations/resolver.py) |
| `_admit` 处理请求重放并冻结所选材料，`_claim`、`_guard`、`_publish` 复核来源。`_publish` 在同一事务更新轮次、上下文和版本。 | 沿用这条写入路径。持久化层按会话和代次查历史，消费及发布前复核候选和依赖，随 `_publish` 提交焦点变更。 [轮次服务](../../../../backend/app/conversations/turns.py) |
| `commit_memory` 从解析及核验结果计算上下文。失败、澄清、证据不足有各自的裁决。更换材料或重置会清空上下文。 | 沿用提交资格及字段来源。M1 在改选材料和重置时同步切换代次与清空指针。 [Committer](../../../../backend/app/conversations/committer.py) · [会话服务](../../../../backend/app/conversations/service.py) |

## 开发场景与预期

A、B、C 是测试主体 ID 的别名。除显式标注外，所有场景都使用当前代次及当前选中、获授权的材料，并在独立会话起步。判分检查路由、候选身份、带来源的槽位、公开出口，以及相关状态变化。后续实现可定义内部错误码，表中出口描述的是必须能区分的行为。

| ID | 给定状态和本轮请求 | 预期 |
|---|---|---|
| D01 | A 的 2024 合并营收已确认，问「那同比呢」 | 走 V1，保留 A、营收与适用的口径，构造年度同比并重新取证。 |
| D02 | A 有焦点，最新轮澄清未结束，问「回到第一家公司」 | 要求完成绑定澄清或重述，历史候选读取和外发均为 0。 |
| D03 | A 营收 → B 利润 → A 现金流，问「第一家公司 2023 年营收」 | 选 A，使用本轮的 2023 和营收，不继承 B 或 A 现金流槽位。 |
| D04 | A 营收 → B 利润 → A 现金流，问「上一家公司」 | 选 B，排除当前 A，B 的首次与最近位置保持原序。 |
| D05 | 同 D03，只问「回到第一家公司」，A 有两个无法唯一补全的主题 | 恢复 A 作为澄清约束，询问缺项，不自动采用最新主题。 |
| D06 | seq=1 对 A 仅澄清，seq=2 首次确认 B，seq=3 首次确认 A | 第一家为 B，A 的首次有效 seq=3。 |
| D07 | A 的同一明确主题在 seq=1、4 两次提交；seq=5 的口径未知 | 同键首序 1、最近序 4。未知口径不覆盖已确认口径。 |
| D08 | 第一家 A 的历史依赖换版但仍选中同 doc_id，第二家 B 仍可用 | 第一家不可用，隐藏 A 的失效记录，不返回 B 补位，不触发模型。 |
| D09 | seq=2 为失败，seq=3 为已解析可复用，seq=4 同样成功，问「第三个问题」 | 仅恢复 seq=3 的合格约束，使用当前材料重新取证。 |
| D10 | seq=3 是澄清或失败，seq=4 已解析成功，问「第三个问题」 | 提示重述，不执行 seq=3 或 seq=4，不尝试语义召回。 |
| D11 | 老会话在迁移前已有焦点，迁移后有一条新焦点 | V1 当前焦点可继续使用。无旧主体顺序证明时要求指定主体，旧轮次不参加 V2 指代。 |
| D12 | 把材料 A 改选为 B，再改回 A；另一会话直接 reset | 每次有效操作递增代次并清空活动焦点；旧记录均不可恢复，轮次 `seq` 继续递增。 |
| D13 | 另一用户的会话或同用户另一会话存在匹配历史；当前会话无合法记录 | 公开出口无候选内容或计数，记忆外发为 0。 |
| D14 | 同请求键同参并发，随后复用同键提交异参 | 同参只分配一个轮次、一个 `question_id`、一次上下文推进；异参冲突。 |
| D15 | 历史读取后发生撤权，分别在执行消费前、发布前注入 | 停止使用候选，不发布失权答案或提交新焦点；检查版本、轮次状态和账本。 |
| D16 | 发布事务在写入焦点后、提交前失败 | 答案、焦点和版本推进一并回滚；随后按 V1 失败语义收尾。 |
| D17 | V2 停用期间 V1 提交了至少一轮，之后重新启用 | 先切代次并清空旧活动指针，再接受新的 V2 轮次。 |
| D18 | M2 历史主题有唯一合法事件，另有更相似的失权事件 | 检索集合只含合法事件。召回只提供主题和来源约束，财务结论由本轮证据决定。 |
| D19 | M3 存在两个合法历史候选，模型返回未分配 ID 或改写显式期间 | 校验失败并提示重述，解析模型调用至多一次。无预算时为 0。 |

## 分组和计分

- 开发组包含上述 19 条契约场景及已曝光的 [V1 财报材料](../conversation-v1/references.json)。同一脚本或其改写、共用发行人或报告族的案例必须留在同组。出现交叉时整组一起分配。校准和独立组使用与开发组无交集的脚本族和发行人／材料族。
- 封存题单时登记场景 ID、脚本族、发行人／材料族、来源版本、曝光状态、会话时间线、每检查点的授权集合、预期路由和出口。可答题标记主体、确切轮次、必需槽位及来源。L2 题记录全部合法 gold 事件 ID。揭榜后用于修复的组转开发回归，独立分母由新版本题单补齐。
- 200 条为 ADR-0079 的总量建议，含开发、校准和独立组。G4 各目标组至少 12 个独立可计分场景，分母随版本题单冻结。可答组按结果身份及必需字段计分，超时、拒绝、澄清和跳过均为未命中，另报误澄清。应澄清组独立计分。Recall@5 仅对存在合法 gold 的题做宏平均。无合法候选单独检查零注入。
- 阈值沿用 ADR-0079 和 G4。Fast Path 用同机同库配对的逐请求延迟差计算 P95。隔离 PostgreSQL 另测竞态、回退和账本硬门，观察实际记录身份、记录数、版本和状态。M2/M3 的运行配置及费用上限在正式配对前冻结。D01–D19 的完整产品验证和 G4 正式评分待运行。

## 离线评分入口

[开发题单 v1](m0-development-v1.json) 对应 D01–D19，使用合成主体和材料。规范化题单 SHA-256 为 `04d45a83589d25b334213b0b03c7f93f003232b37353e200f66d16107d37fe0b`。有多个指标的脚本按上表检查，跨用途的正式样本必须先登记归组及分母。

在仓库根目录运行 [评分脚本](../../../../scripts/adr0079_m0_score.py)。省略 `--run` 会校验题单并输出规范化摘要。提供 `--run` 会读取 `adr0079-m0-run-v1` JSON 并输出分组和逐题结果。

```powershell
./backend/.venv/Scripts/python.exe scripts/adr0079_m0_score.py docs/evaluation/answer/memory-v2/m0-development-v1.json
./backend/.venv/Scripts/python.exe scripts/adr0079_m0_score.py docs/evaluation/answer/memory-v2/m0-development-v1.json --run ./receipts.json
```

回执须带题单和候选 SHA-256、分组，以及每题第一次观察。`observed` 保存判分字段，`checkpoints` 保存各阶段的实际记忆 ID，已观测且为空用 `[]`。`v1_ms` 和 `v2_ms` 使用同一题的配对首遍时延。评分保留缺回执和缺观察的场景；非法 ID 或显式安全事件单独计数。正式验收还须归档授权快照、原始请求与响应、检查点及账本证据，以核查回执绑定、数据资格和同环境配对条件。

本次定向实跑 **39/39 通过**，含既有 V1 离线 30 项和评分回归 9 项；23 个集成用例筛除。D01 实际调用了 V1 Resolver 和 Committer 并通过结构化判分。其余评分测试以构造回执覆盖分组泄漏、候选越权、漏跑、误澄清、Recall@5 和配对 P95。CLI 对空批次保留了 19/19 缺回执场景。Ruff 检查及格式校验、两文件 mypy 均通过。后续产品接入依赖当前候选的 G1–G3 证据及 ADR-0077 兼容、安全门。

## 本地离线基线

从 `backend` 执行以下命令。使用当前工作树（HEAD `6ff8a21b`，包括已有的未提交会话改动）。

```powershell
$env:PYTEST_ADDOPTS = ''
./.venv/Scripts/python.exe -m pytest -q -o addopts='' -m 'not integration' tests/test_conversation_resolver.py tests/test_conversation_api_integration.py tests/test_conversation_repository.py tests/test_conversation_answer_integration.py tests/test_conversation_public_reports.py
```

实测 30/30 通过、23 项集成用例筛除、1 条测试客户端弃用警告。未启动服务、未发出模型调用。主要工作树文件的 SHA-256 为 `resolver.py` `cdf454723dcce65dddcbfd6da77a5fcaab41307abe4f3c8ece8de40bb8fb3e11`、`schemas.py` `136a4344355cfe266b02d372621518f9ce011c0a3bc7608f47077cca101bd89a`、`turns.py` `39c5c1fbd003f64210823616e14661e4a604c23dd72e190be42196c8eb8ba557`。真库及公开报告基线见 [ADR-0077 的历史证据](../../../adr/0077-conversation-memory-v1.md)。
