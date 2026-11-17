# ADR-0074 M2：只读交接代码补齐

本记录说明 M2 代码链路已补齐，不代表 M2 阶段验收。M1 真实材料验收仍未通过，准备、自动获取和自动事实生产开关仍默认关闭；ADR-0072 G1/G2 与环境交接门仍须独立通过。

2026-11-17 接续：G2 的 v1 隔离消费联调和只读交接批次 `adr0072-readonly-20261117` 已实际验证；G1、完整六项与 M2 恢复/副本等待矩阵仍开放。见[门槛实测](2026-11-17-adr0072-gates-and-readonly-handoff.md)，不将本批次成功扩展为 M2 阶段通过。

## 交接契约

运维发布 `readonly-handoff-v1` JSONL。每行包含签名 payload 和 Ed25519 签名，payload 固定绑定准备任务、稳定获取请求/任务、获取原件及 SHA-256、成功事实作业及生产者/源快照摘要、只读绑定指纹、发布批次和完整 P5 候选。候选内的输入、来源证据及环境配置由服务端登记路径读取并校验内容摘要；候选仅允许本任务的单份获取原件。

服务配置同时登记交接清单路径和 32 字节 Base64 Ed25519 公钥。准备受理时冻结公钥指纹。worker 对有界清单逐行验签，拒绝无效签名、重复准备任务条目、超限清单及与当前任务不符的条目；文件不存在或暂无本任务条目时保持 `handoff_wait`。匹配后重新核验当前身份文档权限、获取已完成且授权、`content_verified` 绑定、P1/事实任务原件身份、成功状态与摘要，以及 `p4-retrieval-readonly` 环境绑定。

候选装配固定使用 P5 v3、合并口径、同一解析版本和实际来源核验上下文。worker 通过只读环境重读快照，并要求快照摘要与候选目标摘要完全一致，再复用既有六项覆盖、`register_inputs`、grant 和 ready 流程。授权或只读副本被撤回/改变时，后续读取、确认、启动及恢复都会再次校验；已选交接失效时任务失败关闭。

受信任运维签发命令：

```powershell
uv run --project backend python scripts/p7_readonly_handoff_sign.py `
  --payload C:\secure\handoff-payload.json `
  --private-key-file C:\secure\handoff-ed25519-seed.b64 `
  --manifest C:\secure\readonly-handoffs.jsonl
```

私钥文件只含 Base64 编码的 Ed25519 32 字节种子，需由运维密钥管理流程保护；命令不会打印私钥。清单既有内容先按该私钥对应的公钥验签，再拒绝重复任务并原子替换发布文件。

## 验证与边界

- `test_preparation.py`、`test_preparation_handoff.py` 与 `test_preparation_repository_integration.py`：38 项通过，覆盖默认关闭、稳定准备契约、合法签名、错误公钥、签名载荷篡改、重复任务以及 PostgreSQL 任务隔离/租约恢复。
- Ruff 针对准备模块、配置、路由、交接测试和签发脚本通过。
- 定向 Mypy 未发现交接契约或本轮新增的运行时类型错误；准备 runtime 仍有原有未注解接口及 SQLAlchemy `Any` 返回告警。
- 当前没有真实环境交接批次与完整候选的端到端验收证据；没有验证 M2 的真实获取、生产副本延迟、中断恢复或 P7 发布。代码完成不构成 M2 验收，也不打开任何开关。
