# P4 API、独立 worker 与真实全链准备

承接 [P4 交接](2026-10-17-p4-handoff.md)，本轮完成隔离环境中的 API/独立 worker 零模型接线验收，并准备完整检索的不可执行试验草案。真实供应商能力及收费全链仍未验收，P4-A/OQ9、P4-B 最终门保持开放；未 commit、未 push、未启用生产。

机器结果见 [summary.json](../review/2026-10-17-p4-api-worker/summary.json)。当前候选为 main 的未提交工作树，HEAD 仍为 `8dce8ffd00b4556fb46b493cdd1e258f5f3b391c`；以本轮 [源码冻结](../review/2026-10-17-p4-api-worker/source-manifest.json)和运行配置为准。

## 接线修复

| 发现 | 修复与实际回归 |
|---|---|
| F-01：独立 worker 忽略所选配置路径，固定读取仓库 config.yaml | 改用与 API 相同的 EnvSettings → ConfigManager；隔离配置路径、扫描间隔、重试配置由入口回归检查，并由两个独立进程实测消费同一 manifest |
| F-02：worker 退出或装配失败时没有释放主写连接池 | 在同一事件循环中构造并释放引擎；装配失败也执行 finally。新增失败路径回归，正常独立 worker 关闭退出码为 0；Windows Ctrl+Break 停止扫描并等待在途任务 |
| F-03：内核已有取消意图协议，HTTP 缺少入口，返回 404 | 增加 POST /runs/{id}/cancel，返回 202 后交由 worker 收敛；不存在为 404、终态冲突为 409。未决调用仍为 unknown，10 token 预留保持，不因取消释放 |

[修复前 worker 回归](../review/2026-10-17-p4-api-worker/worker-before.xml)为 2 failed；[取消入口回归](../review/2026-10-17-p4-api-worker/cancel-before.xml)为 1 failed。最终成绩只采用下列有效运行，原失败记录保留。

## 本轮实际验证

验收复用登记的 `fintrace_p4_reader_8282849ba7694a60` 和专用读角色。账本在 5432/postgres 上使用随机自有 schema，并另建临时受限写角色；API 和 worker 通过真实进程入口启动，角色默认 search_path 将写入限定到本次 schema，没有替换全局 .env 或迁移共享 public。

```text
HTTP 创建（API 不启用 inline worker）
  -> 独立 worker 扫描 PG、领取 lease
  -> p3.retrieve@1 -> 独立副本中的真实 facts
  -> 持久结果、预算与 SSE 事件
  -> 进程重启后继续读取、恢复和重放
```

| 验证 | 最终结果 |
|---|---|
| 聚焦单元 | 58 passed；0 failed/errors/skipped |
| API 与隔离迁移 PG 集成 | 10 passed；0 failed/errors/skipped |
| 实际 HTTP 创建/查询 | pending 由独立 worker 执行成 succeeded；原事实 UUID 与精确 Decimal 匹配 |
| SSE | 1 次运行中真实 TCP 断流续传无缺失；20/20 终态游标重放与持久事件序号一致；Last-Event-ID 优先于 after |
| 取消 | API 登记后 worker 收敛 canceled；未开始的步骤保持 pending；终态取消返回 409；unknown 取消回归保留预留 |
| worker 终止恢复 | 在首个真实 facts 步骤提交后硬退出；重启按自然租约接管，fencing 从 1 到 2；首步结果保持、step_started 仅 1 次，第二步成功 |
| API 重启 | 已完成 run 视图和全部事件重放保持 |
| readiness/清理 | 最终 readiness=ok；两个 API 均完成 lifespan 关闭，三个正常 worker 退出 0，故障 worker 按注入退出 9；自有 schema/角色/连接剩余均为 0 |
| 模型与预算 | 本地禁止转发的 HTTP 观察器收到 0 次模型请求；真实供应商调用 0；三次 run 的三维 spent/reserved 均为 0 |
| 检查范围 | 7 文件 Ruff/格式通过；2 个运行模块聚焦 mypy 通过；3 个工具使用 follow-imports=silent、允许缺省函数注解并检查函数体的 mypy 通过 |

证据：[独立进程验收](../review/2026-10-17-p4-api-worker/acceptance-verified/acceptance.json)、[SSE](../review/2026-10-17-p4-api-worker/acceptance-verified/sse.json)、[恢复](../review/2026-10-17-p4-api-worker/acceptance-verified/recovery.json)、[清理](../review/2026-10-17-p4-api-worker/acceptance-verified/cleanup-final.json)、[单元 XML](../review/2026-10-17-p4-api-worker/unit-valid.xml)、[集成 XML](../review/2026-10-17-p4-api-worker/integration-final.xml)。

API 使用 Uvicorn 的 Windows Ctrl+Break 关闭，先执行应用资源释放，再重触发信号而退出 3；判据同时要求关闭日志完整及 PG 连接清理，不能将任意退出 3 当作成功。早期工具对关闭码的误判、目录未准备导致的 readiness=degraded 均保留原证据；最终采用上述单轮。

本轮未重跑旧四窗口、OQ9 24 次、50 轮 lease、1,000 预算周期或 1,000 事件规模门。20 次终态重放也不替代活动长流的规模验收。账本装置使用 ORM create_all；另由隔离迁移集成验证 P4-A→B 升降级及保护，未对共享库执行 upgrade head。测试仍有第三方 Starlette/httpx 弃用告警；没有声称全项目 mypy 或完整 P4-B 业务验收通过。

## 源库、副本与候选保护

P3 v4 使用既有只读身份与白名单容器元数据助手独立核验。最终有效前后审计覆盖 17 表、1,531,974 行，表内容、schema、依赖及容器身份一致；历史 13 表和 7 组依赖仍匹配。[前审计](../review/2026-10-17-p4-api-worker/source-before/manifest.json)、[后审计](../review/2026-10-17-p4-api-worker/source-after-verified/manifest.json)。

副本在每轮实际接线前后重新验证绑定，全表指纹保持。旧冻结的 188 文件中 186 份保持，2 份变化正是本轮 API 路由和 worker 入口。运行时源码在最终进程验收前冻结、交付时复核；验收驱动的执行原文另存 driver-source.py，执行后仅作等价的列表展开 lint 修正，摘要分别登记，不把该差异隐去。

公共证据和交付说明按三份实际凭据文件进行精确值扫描，未发现泄露；[检查结果](../review/2026-10-17-p4-api-worker/delivery-checks.json)。没有复制私有 DSN、密码或模型密钥到交付目录。

## 官方能力复核及完整试验草案

重新取得 8 份官方公开页面，原文、URL、抓取时间及 SHA-256 保存于 [官方审计](../review/2026-10-17-p4-api-worker/official/audit.json)。另核对搜索结果及已有官方模型材料，没有发送客服消息或模型请求。

| 问题 | 本轮能证明什么；仍缺什么 |
|---|---|
| 模型单价 | [官方价格](https://www.siliconflow.cn/pricing)仍为 BAAI/bge-m3 输入/输出 ¥0，Qwen/Qwen3-Reranker-8B 输入 ¥0.28/百万 token、输出 ¥0；没有证明不存在其他计费项或失败计费 |
| rerank 限制/回执 | [同步 API](https://docs.siliconflow.cn/docs/api/rerank-post)展示 meta.tokens、meta.billed_units；文档切片控制字段仅列出部分其他模型。未定位到当前 Qwen 托管服务包含 query、instruction、模板/特殊 token、输出的总计费硬上界 |
| 限流/错误 | [限流](https://docs.siliconflow.cn/docs/userguide/faqs/rate-limit-and-upgradation)与[错误码](https://docs.siliconflow.cn/docs/userguide/faqs/error-code)没有补足单次总计费或超时不收费保证 |
| 余额及查询 | [使用协议第 6 节](https://docs.siliconflow.cn/docs/legals/terms-of-service)说明服务可先于计费，可能欠费，因此不能把账户余额当作本试验的硬费用保险；[财务 FAQ](https://docs.siliconflow.cn/docs/userguide/faqs/misc_finance)的账单入口也不能替代同步不可变回执查询 |

这些结论限定于已查资料；没有宣称供应商不存在其他正式保证。保留 verified=false、unknown 及未决预留策略，不启用自定义 /receipts 冒充真实接口。

新的 [完整检索草案](../review/2026-10-17-p4-api-worker/full-chain-trial.draft.json)绑定原副本和公开 Train 的 aapl-2025，真实只读结构化探针确认输入走 text_retrieval；登记全部 693 个候选切片的摘要和字节数，最大切片 3,647 UTF-8 字节。后续一次成功全链需 1 个共享 query embedding 批次及 1 个最多 100 文档的 rerank 批次，总计最多 2 次物理发送，重试、额外降级发送、回执查询及重放新增发送均为 0；实际候选在发送前冻结。

草案提出期望费用限额 ¥1.00，但 enforceable_spend_ceiling 和 verified_worst_case_cost 均为 null。在“100 对、每对总计费 32768 token、仅输入收费且无其他费用”的未验证假设下，算术结果为 ¥0.917504；这不是费用上界。此前四个小请求的 ¥0.05 草案不能沿用为完整检索的限额。

当前草案保持 blocked_not_executable，不能加载为 RetrievalManifest，也未请求付费批准。仍需供应商总计费/失败语义证明、可执行的发送前限额及具体费用授权；批准金额本身不能绕过能力门。若继续无法取得证明，可另行提出调整预算承诺或供应方式的 ADR，当前不擅自改承诺、换模型或开放生产。

## 复跑与下一步

从仓库根运行，每次使用不存在的新输出目录：

```powershell
$env:PYTHONIOENCODING = 'utf-8'
& backend/.venv/Scripts/python.exe scripts/p4_oq9_api_acceptance.py `
  --copy docs/review/2026-10-17-p4-reader-wiring/copy `
  --out backend/var/p4-api-worker-rerun

& backend/.venv/Scripts/python.exe scripts/p4_oq9_full_chain_proposal.py `
  --copy docs/review/2026-10-17-p4-reader-wiring/copy `
  --audit docs/review/2026-10-17-p4-api-worker/official/audit.json `
  --out backend/var/p4-full-chain-rerun.draft.json

& backend/.venv/Scripts/python.exe scripts/p4_oq9_p3_protection.py `
  --out backend/var/p4-source-audit-rerun `
  --ssh-key C:/Users/wyh30/.ssh/fintrace_vm `
  --compare docs/review/2026-10-17-p4-api-worker/source-after-verified
```

保护审计的 --compare 参数接收包含 manifest.json 和 snapshot.json 的目录；交接中的文件路径示例应按本处修正。

接下来仍先关闭真实供应商能力/费用与实际向量重排接入，再对同一最终候选执行 A5 原门槛、验收既有 P4-B 五条路径。本轮的事实链、假调用及隔离迁移成绩不改签为真实供应商、财务业务、审批或 P5～P7 完成。
