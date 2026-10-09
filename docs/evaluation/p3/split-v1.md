# P3 Task 4：文档家族切分与密封访问契约

Task 4 的工具、schema、公开重放与持久化账本已实现。当前
[split-v1.json](./split-v1.json) 是 **draft_inputs_pending**，正式密封尚未关闭：
合格未见文档为 0，正式题集/控制集、协议采纳与私有环境证明尚未齐。
完整结果见 [阶段记录](../../implementation/2026-10-09-p3-task4-split-seal.md)。
本页执行既有 [ADR-0031 D2/D3](../../adr/0031-p3-eval-corpus-and-freeze-strategy.md)，
不增加 A/B 门槛、不修改 P2 或历史消费记录。

## 文档先分、题目后登记

[split-roster-v1.json](./split-roster-v1.json) 是来源元数据的独立版本快照，绑定上游
草案原始字节 hash；不包含报告正文、路径或题目。它保留负责人未见声明，但没有
把声明/许可文字自动转成完整资格。`qualification` 须由独立负责人补齐来源、许可、
暴露与家族审查收据；私有 OS/DB 隔离还须另行实际核验。

`p3_split_gold.py plan` 只读元数据，生成
[document-split-v1.json](./document-split-v1.json)。同主体/市场/年度的 HTML、PDF、
镜像和扫描副本按同报告计一份；相同原始字节、家族标识及显式关联边也归入同组。
跨文档题的关联报告须在出题前登记；不同年度的关联报告仍分别计文档分母。
同字节被声明为不同主体/年份时拒绝，不能借去重掩盖错标。

家族整组分配，预登记 split 冲突即失败，不拆组、不多数表决。无预登记的家族按
seed 的稳定 SHA256 次序映射到 Train/Dev；Holdout 必须显式预留，不能出题后凑数。
标识符匹配可 casefold，引用和问题文本不改变。列表换序、关联边反向/重复不改变
canonical plan；没有时间戳参与稳定 hash。当前 seed 为 20261009。

`audit` 在 plan 校验之后读取 Gold；工程入口强制 `load_gold(..., operator="engineer")`，
sealed sidecar 在正文打开前拒绝。Gold 的文档/来源身份和 split 必须与 plan 一致；
题目所需文档必须已归同一家族，允许搜索范围也不能跨 split。query family 相同或
由显式近重复关联边相连时不能跨 split；未知关联目标保持 incomplete。

登记 gold_id、query family、类型、必需证据空间及源 Gold hash，保留全部正题和独立
控制分母，不读取候选/抽取成功情况，不删除失败题。组数量与实际 Retrieval 题数
分别统计，`R_dev/R_holdout` 取有 Table/Narrative 需求的实际题，不能用 60/40 替代。
100/60/40 为目标配额；200 与 60/50/50/40、各类/市场语言覆盖仍按既有要求核验。
文档下限按同一去重 roster 算 `ceil(N/5)`；30 份需 6 份，31 份需 7 份。
所有预留 Holdout 都须完成资格审查，不能以其中六份合格掩盖额外未审查文档。

## 公开复跑

项目根目录，`python` 为 `backend/.venv/Scripts/python.exe`。输出须用新目录/文件：

```powershell
python scripts/p3_split_gold.py plan --roster docs/evaluation/p3/split-roster-v1.json --output backend/var/p3-task4-replay/document-plan.json
python scripts/p3_split_gold.py audit --plan backend/var/p3-task4-replay/document-plan.json --gold backend/tests/fixtures/p3/public-gold-v2.json --access-manifest backend/tests/fixtures/p3/public-gold-v2.access.json --formal --output backend/var/p3-task4-replay/split.json
python scripts/p3_split_seal_probe.py --output-dir backend/var/p3-task4-probe-new
```

第一条返回 0，仅登记文档计划；第二条当前返回 **2（Input Incomplete）**。
无 `--formal` 返回 0 只表示合法草案已生成。第三条返回 0 验证公开 golden、临时
SQLite 并发与工程入口拒绝；其中 `purpose=pilot`，没有真实 Holdout 消费。
写入使用 O_EXCL 并拒绝已有文件，不能覆盖旧版本或输入来重置历史。

schema： [roster](./split-roster-v1.schema.json)、
[document plan](./document-split-v1.schema.json)、[split artifact](./split-v1.schema.json)。
工程侧草案始终 `task4_formal_ready=false`、`formal_acceptance=false`；自改审计数字、
删除 incomplete、重算自身摘要或传 `--formal` 都不能升格。

## 独立私有入口与持久化顺序

负责人在 Linux 私有环境使用 `p3_seal_holdout.py`；没有通过 OS 身份与权限核验时，
不能用命令行角色字符串冒充。Windows 工程入口直接拒绝。UID 0 独立准备/broker、
候选、评分及工程 UID 必须分开；runner/scorer/engineer 须是实际存在的不同账号。
sudo、Docker、宿主机及凭证的工程管理权限还须独立核验，UID/mode 检查不替代此证明。
当前 Linux/VM 私有权限未实测，软件不发布“隔离已完成”的结论。

```text
公开元数据 -> 文档 plan -> 公开 Gold 登记 -> 公开 split 草案

独立负责人元数据预检
  -> preparation_access 持久化 -> 读取私有 Gold -> inputs_sealed
  -> 冻结候选/程序 + 实库 guard -> candidate_consumed 持久化
  -> 读取请求并交付 runner -> outputs_sealed
  -> scoring_access 持久化 -> 读取 Gold + 同批封存输出并交付 scorer
```

私有准备需要已采纳协议、完整资格收据、50 条 Train/Dev 指南试点收据和完整
200 题/控制/切片登记。准备不执行 ranker、不把 Gold 注入 Facts、不回流私有题或标签。
candidate 请求 schema 只有 ID、query、allowed document IDs；答案、充分性、源引用、
控制类别均不得进入候选输入，额外字段严格拒绝。私有 ID 不用答案/金额等内容命名。

共用一个负责人全局 SQLite 账本，跨批次保留历史；不能为每个批次另建空账本。
账本使用 `BEGIN IMMEDIATE`、`synchronous=FULL`、append-only SQL trigger、逐事件
SHA256 链；消费提交失败则不读请求、不交付权限。失败保持已消费/失效状态，换
batch ID、配置或快照也不能再次消费同一稳定报告。连接明确关闭，拒绝损坏账本、
自动重建、覆盖及 SQL update/delete。账户管理员仍是信任边界，须外部保存匿名链头
收据；校验历史前缀允许合法追加，删尾/回滚不能恢复资格。

同一次运行的输出必须先封存副本与 hash；评分读取 Gold 和该副本，验证封存事件
hash，不能读取可变 runner 输出。准备、消费、评分分账；`evaluation_invalid`
不删除旧日志。仅复制私有角色所需输入，控制目录 700/文件 600，路径/链接旁路拒绝。
正式 candidate/score 还要求协议全部生产 binding 与 Task 6 只读实库 guard 收据；
缺失时不开放正文。Task 4 不声称已实现或验证 Task 6 的实库检查。

协议**政策 hash**排除数据 artifact 的 `_sha256` 与 `bindings`，另绑定采纳记录和
准备时完整文件 hash；后续填数据 binding 不反向形成 `seal -> protocol -> seal`
自引用。政策/预算变更仍拒绝，运行 binding 与 guard 摘要单独冻结。

schema： [boundary](./private-boundary-v1.schema.json)、
[事件](./private-access-event-v1.schema.json)、[运行绑定](./private-run-binding-v1.schema.json)、
[指南试点](./guideline-pilot-receipt-v1.schema.json)、
[候选输入](./private-candidate-input-v1.schema.json)、
[Task 6 收据接口](./private-live-guard-receipt-v1.schema.json)。收据接口不是现成实库证明。

## 负责人执行顺序

使用本阶段代码与锁定依赖，在独立 Linux 目录配置真实账号与 boundary；专用根放
可供独立角色穿越的父路径（例如 `/srv`），负责人预建为 700，不能用不可穿越的
`/root` 父路径让 runner 名义就绪却实际不可读。不要向工程侧发送任何 env/凭证、
正文、Gold、候选逐题输出；只返回匿名收据与准备状态。

`init --root ... --boundary ...` 只创建一次全局账本；已有目录/账本即停止。
`seal` 使用新的固定 `--batch-id`，绑定 `--plan`、私有 `--gold/--access-manifest`、
`--guideline-receipt`、对应公开 `--public-gold/--public-access` 和 `--protocol`。
每次动作均提供此前对外保存的 `--expected-head`，它是合法历史前缀而非永远不变
的整文件 hash。补齐这些真实输入前不能用样例 hash 或虚构计数启动。

Task 5/6 和冻结候选就绪后，`candidate/outputs/score` 再绑定负责人保护的
`--run-binding/--guard-receipt`；candidate 提交消费后才交付请求，score 提交后才交付
Gold/封存输出。库/凭证同样须由独立 broker 在消费之后交付，禁止提前发 DSN；
本工具不自动分发数据库凭证或运行候选。调用失败先取 `receipt` 并用 `fail --reason`
登记故障，保留对象与链头；不删目录或账本重跑恢复“未见”。
