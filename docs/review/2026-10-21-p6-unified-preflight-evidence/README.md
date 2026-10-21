# P6 统一预验收证据

2026-10-21。最终数字与范围见 [实施记录](../../implementation/2026-10-21-p6-unified-preflight.md) 和 [results.json](results.json)。

candidate-v1 保留冻结清单、收集身份、全部组的不可变尝试、JUnit、真实进程/数据库公开证据；总分母只取各组最新完整尝试。v1 两个失败保持原状，不以修后专项替换。fix-*、permissions-fix-final 和 late-owner-fix 是独立修后范围，主工作区钩子结果是 fix-main-unit-hook.xml。隔离工作树失败的 P2 路径保护另存 attempt1，不代表最终通过。未改 P2 保护。

source-bindings.json 将冻结的 939 项源码绑定到 f3c028a；Git LF 与测试 CRLF 的差异同时保留双摘要和测试原字节，未规范化后冒充相同摘要。v1-source 只含八个本轮关联源文件和实际换行差异文件，其余可从该提交恢复。fix-source-bindings.json 将五个修后文件绑定 dd78482。依赖版本与解释器见冻结清单。原始 URI 如含密码会按 redactions.json 遮盖；私钥、数据库密码、.env、令牌和私有产物不归档。公开 Ed25519 公钥与签名回执允许归档。

复跑入口（仓库根目录 PowerShell，使用可连接测试 PG 的既有本机配置，禁止把凭据写入命令或证据）：

```powershell
$env:PYTHONUTF8='1'
backend/.venv/Scripts/python.exe scripts/p6_unified_acceptance.py freeze --candidate backend/var/p6-unified-next
backend/.venv/Scripts/python.exe scripts/p6_unified_acceptance.py run --candidate backend/var/p6-unified-next --group audit_permissions
backend/.venv/Scripts/python.exe scripts/p6_unified_acceptance.py status --candidate backend/var/p6-unified-next
```

九组名：unit、governance、matrix、crash、late_owner、records、audit_database、audit_permissions、compatibility。每组 run 单独执行；记录/进程组会等待真实 lease。需要独立延迟基线时单独串行执行，不与其他组并行竞争数据库。当前 status 故意保持 incomplete：外部 Windows 与浏览器证据尚未接入，且完整硬门仍见实施记录。历史 candidate-v1 不能在修后源码下复跑后覆盖；新验证须冻结新目录。固定源码和依赖仅是复现条件之一，数据库与外部环境也需核验。

SHA256SUMS.json 覆盖本目录除自身外的每个文件原字节。既有钩子忽略快照文本改写，证据不可因格式化改变。运行细节、原失败和失败钩子保留在原文件，正文不逐次堆叠重跑过程。
