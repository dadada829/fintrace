# P3 评测准备产物

2026-10-14 当前采纳政策：[准确性优先协议 v2](./protocol-adopted-v2/protocol.md)，
授权原话及政策摘要见[采纳收据](./protocol-adopted-v2/adoption.json)。全链 13s 为
必须报告的目标，其余质量、校准、可靠性、50ms 和正式资格门保留；正式八项绑定仍缺 8。
公开准确性预验收采用 `scripts/p3_public_accuracy_preaccept.py`，固定 160 正例及
42 负例草案，独立语义复核未完成的负例不冒充正式 Gold；本入口不消费 Holdout。
原 v1、原草案和历史失败保留，旧结果不重判。

当前 Task 0/1 工具与来源/角色准备已交付，Task 2 统一证据覆盖契约及真实来源 golden
已完成，Task 3 已冻结现有引用规范与代码摘要/golden；正式 P3 验收尚未启动。
Task 4 已实现家族切分、私有入口与持久化账本，公开验证通过；[正式密封未齐](../../implementation/2026-10-09-p3-task4-split-seal.md)，
旧 [split 草案](./split-v1.json)保留当时 0/6 的快照；当前 [资格版 split](./holdout-qualification-v1/split-v2.json)为 draft，来源资格声明 6/6，正式隔离仍未齐。
[实施结果](../../implementation/2026-10-06-p3-task01-bootstrap.md)、
[协议草案](./lexical-ab-protocol-v2.md)、[策略提议 ADR](../../adr/0032-p3-eval-policy-proposal.md)。

2026-10-09 核对：[F-01 协议预检已修复](../../implementation/2026-10-09-p3-f01-protocol-fix.md)，
必需字段、验收门和摘要使用严格契约；现有协议仍待采纳/绑定，工具修复不关闭正式验收。
Train/Dev 的部署与实库结果沿用原交付记录。私有空库与 VM 内工程访问已在
[2026-10-09 修复记录](../../implementation/2026-10-09-p3-vm-access-isolation.md)中在线核验，
该结果不替代正式语料、独立 runner/scorer、消费账本或宿主机隔离证明。
后续 [Task 4 负责人运行环境部署包](../../implementation/2026-10-09-p3-task4-owner-runtime.md)
已安装；[公开角色部署验收](../../implementation/2026-10-09-p3-task4-role-pilot-acceptance.md)的源码/镜像核对、实际 UID 权限与消费账本通过。
[50 条指南试点草案](../../implementation/2026-10-09-p3-guideline-pilot-50.md)已完成工程准备和 65/65 来源组核验。
负责人已明确复核通过；当前采用 [冻结指南 v1](./annotation-guide-v1.md)及 [reviewed 收据](./guideline-pilot-50-reviewed-v1/guideline-receipt.json)，[冻结结果](../../implementation/2026-10-09-p3-guideline-freeze.md)已归档。
原 [逐题复核册](./guideline-pilot-50-draft-v1/review.md)及草案 pending 快照保留；[六份来源及资格元数据](../../implementation/2026-10-09-p3-six-holdout-inventory.md)已实测和绑定负责人家族确认，后续为正式 200 题、其余来源、协议采纳及隔离，正式封存仍未齐。

[公开 Train/Dev 160 题草案快照](./public-train-dev-160-draft-v1/guide.md)为 Train 100 / Dev 60，原 50 题保持不变；203/203 必需来源组和 131 个批准财务输入核验通过。[新增 110 题及跨页规则已复核冻结](../../implementation/2026-10-09-p3-public-annotation-freeze.md)，采用[独立复核收据](./public-train-dev-160-reviewed-v1/annotation-review-receipt.json)与[跨页补充](./public-train-dev-160-reviewed-v1/annotation-guide-continuation-v1.md)。原草案 pending 状态保留；运行 binding、Holdout 与负例继续开放。

[42 个公开负例请求草案](./remaining-annotation-plan-v1/public-review.md)与[私有 40 正例/21 负例分配](./remaining-annotation-plan-v1/owner-runbook.md)已准备。随后[VM 辅助标注](../../implementation/2026-10-09-p3-private-annotation-assist.md)实际填入 23 正例/14 负例草案；正式已验证负例及独立复核私有题目均为 0，不能把分配或草案当作正式 Gold。原[准备结果](../../implementation/2026-10-09-p3-remaining-annotation.md)保留历史状态。

当前[来源补齐版 document-split-v3](./public-source-completion-v1/document-split-v3.json)已绑定 30/30 来源摘要，新增四份公开原件的主体/年度核验通过；原 14/10/6 分配、私有资格及公开 160 题保持不变。正式审计仍拒绝未完成私有题目/负例/协议/隔离的输入，见[结果记录](../../implementation/2026-10-09-p3-public-source-completion.md)。

[负责人标注操作入口](./owner-annotation-workspace-v1/guide.md)保留初始化阶段说明；当前[私有复核入口](./private-annotation-assist-v1/guide.md)已更新为 CentOS 的 v2 工作区与 v19 草案：40/40 正例、21/21 负例内容齐全，405/405 原件回读、48/48 来源组及 189 次普通角色拒绝通过。独立复核 0，新增财务附件资格和实库负例前提待完成；[六项补齐结果](../../implementation/2026-10-10-p3-ibm-annotation-completion.md)保留精确证据。原 v1、六份报告和已有 55 项保持原字节，正式隔离仍未成立。

## 公开工具

用户已批准新公开语料重建，[独立目标与空库验收](../../implementation/2026-10-11-p3-public-rebuild-bootstrap.md)完成。显式选择 public-v2-20261011 后仅访问新登记目标；旧库与历史结果保留，当前实际重建及新版 202 请求仍待执行。

[新版 24 份真实生产](../../implementation/2026-10-11-p3-public-reingestion.md)已完成：67,842 切片、2,670 事实；全部新记录，原件和 L1 数量一致，Meta 旧库 21 条缺币种事实拒写及 7 个去重缺口实库核验。向量、新绑定和新版 202 请求待执行；该收据只绑定实际冻结源码，不代签正式验收。

[新版向量与绑定](../../implementation/2026-10-11-p3-public-vector-binding.md)已完成工程核对：58,840 复用向量全部独立审计通过、9,002 真实 API，67,842/67,842 覆盖；157/160 绑定、37/42 负例前提，3 题来源及 5 条语义缺口保持。新绑定原始包见该记录的 raw-data-index；保留原 Gold/旧库/历史结果，下一步运行新版 202 真检索。

新版首轮真实 202 请求发现 3 个非空异步词法降级，[score 映射已修复](../../implementation/2026-10-11-p3-lexical-score-fix.md)：37 定向含 2 真库、2,896 单元通过，三分支 SQL 与 v1 保持。初轮 87/203 来源组与 65/160 完整题独立保留，后续全 202 重跑后再报告修复后最终结果。

[新版最终整轮重测](../../implementation/2026-10-11-p3-public-v2-preaccept.md)已完成：202/202、错误/降级 0、来源 87/203、完整题 65/160、路由/意图 160/160、负例无数值 42/42、期望状态 36/42；4,088 来源范围及完整新库指纹前后保持。新题目/负例分母、旧 Gold/旧库/历史结果保持，正式 P3 业务与私有门继续开放。

[公开 160+42 真实工程预验收](../../implementation/2026-10-10-p3-public-preaccept.md)已完成测量：202/202 请求执行成功，路由 74/160、交付来源组可验证覆盖 27/203、12 条负例错误返回数值。存在业务缺陷，正式 Recall@10、校准、对照及 Holdout 验收未启动。

随后[完成显式数值变换误答修复](../../implementation/2026-10-10-p3-numeric-request-fix.md)：同轮 202/202 请求，原 12 条错误金额全部消除、42/42 负例无数值，期望状态 36/42；路由 74/160、可验证交付来源组 28/203。原基线及独立复核边界保持，后续路由和来源上下文仍开放。

前轮[公开路由及计算交付修复](../../implementation/2026-10-10-p3-routing-fix.md)最终同轮 202/202 请求，意图与路由 160/160、负例无数值 42/42、状态 36/42，计算精确匹配 9/11；463 定向及 2,701 单元通过。来源组 38/203、组合双需求、两条实际 year 精度、其余绑定和正式条件仍开放，历史运行保留。

后续[真实来源上下文与部分定位适配](../../implementation/2026-10-10-p3-source-context-fix.md)同轮 202/202 请求、来源组 77/203、完整来源 59/160，新增 34 条、退步 0；370 定向及 2,720 单元通过。旧期间文字/PDF 字形交付、Calc 适配、组合双需求和原正式条件保持开放，未运行私有 Holdout。

随后[Calc 版本与具名输入来源适配](../../implementation/2026-10-11-p3-calc-adapter-fix.md)对上述旧交付独立重计分：9/9 已交付 Calc 通过资格及 Decimal 重算，计算来源组 8/22；总来源组 85/203、完整来源题 63/160，新增 4、退步 0。107 定向及 2,828 当前工作树单元通过，原公开 corpus 前后保持。当前新版摄入依赖不匹配原生产收据，守卫保持拒绝；本次没有新检索、延迟或模型调用，需完成新版生产对齐后重跑，P3 正式条件仍开放。

[摄入生产收据误签](../../implementation/2026-10-11-p3-ingestion-provenance-fix.md)随后已修复：已有语料不能通过跳过解析改签新版生产者，真实旧库在只读预检阶段拒绝，原 corpus 保持。135 定向、2,856 单元及 9 条摄入/索引实库测试通过，开发库原业务/结构前后保持。新版公开目标的实际生产、独立绑定和 160+42 当前候选重跑仍待完成。

2026-10-10 已完成 [24 份公开报告生产摄入及实库核验](../../implementation/2026-10-10-p3-public-corpus.md)：67,842 个切片全部真实向量化，[新增运行绑定包](./public-live-binding-v1/binding.json)核对全部 160 题，157 题绑定、3 题保留缺口；公开负例前提通过 37/42，独立语义复核 0。正式 P3 未验收关闭。

在项目根目录使用 `backend/.venv/Scripts/python.exe`（下列简称 `python`）：

```powershell
python scripts/p3_validate_gold.py backend/tests/fixtures/p3/public-gold-v1.json --access-manifest backend/tests/fixtures/p3/public-gold-v1.access.json
python scripts/p3_protocol_contract.py docs/evaluation/p3/lexical-ab-gates-v1.json
python scripts/p3_prepare_protocol.py --pilot-result docs/implementation/2026-10-06-p3-task01-bootstrap-evidence/public-pilot-perf.json
python scripts/p3_match_evidence.py backend/tests/fixtures/p3/public-gold-v2.json --access-manifest backend/tests/fixtures/p3/public-gold-v2.access.json --catalog backend/tests/fixtures/p3/match-source-v1.json --candidates backend/tests/fixtures/p3/match-candidates-v1.json
python scripts/p3_quote_contract.py
```

第一条返回 0 表示 5 条真实公开样例的标注契约合法；不是正式验收通过。
第二条按当前草案返回 **2（Protocol Incomplete）**，四项未满足均为采纳/采纳 hash。
第三条重建草案并保留 pending，不改变消费记录。省略 pilot 参数会生成缺性能预算的草案，
不得用它覆盖当前有测量绑定的版本再启动评测。
`--formal --require-bindings` 校验公开样例应返回 2；200 条题集及 live binding 未完成。

Gold schema 为 [gold-v1.schema.json](./gold-v1.schema.json)，
访问 sidecar schema 为 [gold-access-v1.schema.json](./gold-access-v1.schema.json)。
侧写文件绑定 Gold 原始字节 SHA256；engineer 身份在读文件前拒绝 sealed_holdout。
这项软件预检须与实际 VM 文件权限一起使用，不代替 OS/DB 隔离。
UUID/hash 的离线声明不等于真实 corpus 绑定，后续 Task 5/6 必须查实库。

第四条重放 Task 2 公开已见样例，7/7 题、11/11 必需组覆盖；不代表正式验收。
[证据覆盖契约](./evidence-match-v1.md)统一子引文、原格与上下文、Fact 身份和 Calc
全部输入判定；[实现与回归记录](../../implementation/2026-10-09-p3-task2-evidence-match.md)
保留真实来源重放与错标 v1→v2 修订。原 v1 字节保持不变。

第五条校验 [quote-norm-v1 引用契约](./quote-normalization-v1.md)，101 条固定样例
（39 条真实原文、62 条边界变体）、代码/映射/空白规则与 UTF-8 摘要全部一致。
匹配入口强制复用此校验；[Task 3 记录](../../implementation/2026-10-09-p3-task3-quote-contract.md)
说明版本冻结与漂移拒绝。没有新增 NFC/NFKC 或修改生产规范。

[Task 4 契约与复跑](./split-v1.md)提供 metadata-only document plan、Gold 登记、
类型/市场语言/空间及实际 Retrieval 分母；当前 30 文档预登记为 14/10/6、公开 7 题。
`p3_split_gold.py audit --formal` 当前返回 2；不会因为预留六份或传角色参数就宣布
正式密封。`p3_split_seal_probe.py` 的并发账本验证仅为 pilot，实际 Holdout 消费为 0。

## 来源清单

[source-roster-draft-v1.json](./source-roster-draft-v1.json)包含 20 份已见旧 P2 和
10 份新来源候选，9 份已用官方接口核验报告元数据，1 份待核实。
6 份 proposed Holdout 已在 VM 私有目录准备，来源摘要 6/6 一致；未见/许可声明与负责人家族结论已归档，
当前 [完整资格声明](./holdout-qualification-v1/qualification-index.json)为 **6/6**。后续明确使用 [document-split-v2](./holdout-qualification-v1/document-split-v2.json)，原家族切分保留；独立真值与实际隔离仍需完成，资格声明不等于正式冻结。
NVIDIA/Oracle 已因先前工程阅读/搜索摘要登记 seen，只进 Train。
工程侧没有下载这 10 份新报告正文；负责人在 VM 上核验许可、暴露史、家族、
私有下载 hash 及独立 Structured/Calc 真值后，才能冻结实际 split。

## 你的 VM：私有空库启动

负责人由你担任，VM 为 `192.168.100.128`，实际系统为 CentOS 7.6.1810。
私有容器已部署并健康，迁移 revision 为 `20261005_1200_p3_blocks_anchor`，
documents/chunks/facts/embeddings 均为空。普通工程账号为 `fintrace-engineer`；
此前撤销工程 root 密钥并禁用 root SSH；现已按用户要求[恢复原 root SSH 登录](../../implementation/2026-10-09-p3-root-ssh-restore.md)，原密钥已恢复，root 密码认证已开启，密码未修改。
以下启动步骤适用于首次部署；当前容器和卷已存在，脚本会拒绝覆盖。

工程登录：

```powershell
ssh -i ~/.ssh/fintrace_vm fintrace-engineer@192.168.100.128
```

把本目录这四个文件完整复制到 VM 的同一个、仅你可访问的目录：

- `owner-holdout-bootstrap.sh`
- `owner-migrations-src.tar.gz`
- `owner-migrations-requirements.txt`
- `owner-package.sha256`

在 VM 本地 root shell 执行：

```bash
sha256sum -c owner-package.sha256
bash owner-holdout-bootstrap.sh
```

需要 Docker、openssl、sha256sum、tar 和镜像/依赖仓库网络。
启动独立容器 `fintrace-p3-holdout-postgres`、卷 `fintrace_p3_holdout_pgdata`、
数据库 `fintrace_p3_holdout`，host 端口只绑定 `127.0.0.1:15433`。
镜像按项目 registry digest 锁定，在线迁移至 `20261005_1200_p3_blocks_anchor`；
部署包只包含生产代码/迁移和固定版本依赖，不带样本、Gold 或凭证。
已有容器、卷或凭证时停止，不能覆盖/重置旧消费历史。

凭证仅留 `/root/fintrace-p3-holdout`，目录 700、env 600。
`owner.env`/`runner.env`/正文/Gold/逐题输出不发送给工程调参侧；
只返回部署 revision、匿名计数、权限检查和元数据封存收据。
普通 `fintrace-engineer` 账号仍保留独立限制；但相同工程密钥现可登录 root，
当前 VM 内工程管理员隔离不成立。历史拒绝收据保留，不能再作为当前隔离通过证明。
当前 Windows 工程进程仍可取得 VM 配置文件的写权限，用户选择本轮仅修复 VM 内权限；
公开 runner/scorer 角色试点已通过；宿主机隔离与正式消费部署仍未完成。
因此保持 `vm_engineering_isolation_verified=false`、`host_isolation_verified=false`、`task4_formal_ready=false`。

该脚本只建私有空库，不下载/摄入 Holdout，不创建候选消费事件。
若中途失败，保留已建对象与私有日志，核验实际状态后修复；不可删除卷重跑来恢复资格。

## 后续顺序

Task 2/3 契约与 Task 4 工具/公开验证已交付；六份来源资格声明收据已完成，继续补齐 Task 4 的隔离收据、
正式标注及协议采纳，关闭实际 split/seal。工具后续为 Task 5 corpus manifest →
Task 6 live guard → Task 7 ceiling；正式访问须等前置条件齐全。
随后正式 200 条标注/数据冻结、Train 拟合、Dev 配对、校准和一次 sealed 验收。
当前没有 BM25 晋升、正式校准或 Holdout 成绩。

2026-10-10 [私有补标结果](../../implementation/2026-10-10-p3-private-annotation-completion.md)：新增 11 正例和 7 负例，当前 34/40 正例、21/21 负例草案；原 37 项保持原字节，40/40 来源组通过。IBM 六项待补充财务附件的资格及父声明关联，不将来源准备或自动回读计作独立复核。

当前私有草案均已补齐；[前轮 18 项](../../implementation/2026-10-10-p3-private-annotation-completion.md)及后续[IBM 六项](../../implementation/2026-10-10-p3-ibm-annotation-completion.md)各自保留交付时状态。
