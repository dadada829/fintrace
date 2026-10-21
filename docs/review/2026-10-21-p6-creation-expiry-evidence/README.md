# P6 创建竞争与自动过期证据

本轮精确结果见 [results.json](results.json) 和 [实施记录](../../implementation/2026-10-21-p6-creation-expiry.md)。

final.xml/final.log 与 final/ 是最终新增七项；regression.xml 是相关既有集成，unit-hook.xml 是成功的强制单元钩子记录，unit-hook-attempt1.xml 是首次 TEMP 权限失败。JUnit 曾因 Git shell 路径转义写入异常相对路径，已按 junit-recovery.json 原字节恢复；code-commit-hook.log 保留对应成功钩子。reproduction 两个创建竞争失败为产品反例，串行丢响应通过；before 是首次夹具表名错误，不作产品反例。creation-fixed 与 expiry 是前期专项，不计最终分母或相加成绩。原文件不覆盖。

自动过期三案是自然 TTL 的审批、许可、调用截止；申请/批准后关闭该应用生命周期，随后只有 SQL 观察和两个真实独立应用进程。第一个在未到期时被真实终止，停机期间仍未收尾；另一个进程完整启动应用生命周期，由正式 scanner 自动处理。探针没有 HTTP 监听器、浏览器或到期 API，禁用 MCP 和 inline worker；只能接受自有 p6_acl 随机 schema 及真实受限应用登录。它证明本机应用进程重建后的扫描，不代表生产服务管理器、OS 隔离或浏览器验收。

candidate.json 是最终专项执行期间采集、结束和提交时复核的 942 项源码/依赖快照，不称为完整退出门的冻结候选。source-bindings.json 逐项绑定代码提交，换行不同的两项另存原字节，不将 CRLF 与 LF 当作同一摘要。URI 密码若存在按 redactions.json 遮盖并留原摘要；私钥、数据库密码、.env、操作者令牌不归档。测试夹具固定令牌只在源码中作为测试数据，不是实际账户令牌。

仓库根目录 PowerShell 复跑（使用本机已配置可访问测试 PG 的环境）：

```powershell
$env:PYTHONUTF8='1'
$env:P6_DECISION_EVIDENCE_DIR=Join-Path (Get-Location) 'backend/var/p6-creation-expiry-next/evidence'
Set-Location backend
.venv/Scripts/python.exe -m pytest tests/test_p6_creation_races_integration.py tests/test_p6_expiry_restart_integration.py -o addopts= -q
```

子进程脚本由测试传递环境中的受限临时数据库连接，切勿把真实密码填入命令或文件。schema/角色由夹具独立创建并清理。最终七项约需两分半，等待真实到期，不得改 SQL 期限换取加速。

SHA256SUMS.json 覆盖本目录除自身外的所有原字节；脱敏后摘要以封存文件为准，原运行摘要另见脱敏清单。Markdown 只汇总最终有效数字；原失败、依赖告警和过程证据保留在对应文件。
