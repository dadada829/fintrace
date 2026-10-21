# P6 审计角色隔离证据

[最终报告](../../implementation/2026-10-21-p6-audit-permissions.md)记录精确分母和边界。`results.json` 指定有效 XML：integration-final-v2 三十项、workflow-v4 一项（内含四工具）、final 十一项单元、regression 两项、unit-hook 当前工作区强制单元。`cases-final/` 与 `workflow-v4/` 保存实际登录、拒绝码及工作流身份；`source/` 和 candidate.json 绑定代码/依赖。

历史 XML/log 保留试跑失败，不能计入最终通过数。`redaction.json` 记录发布副本中 PostgreSQL URI 密码字段（含临时登录、夹具及已有掩码）的替换及原文件 SHA256；发布副本已脱敏，不保存明文凭据。没有复制测试私钥或任何 `.env`。文件编码/行尾规范化仅发生在发布副本，不覆盖工作目录原件。

在 backend 设置 PYTHONUTF8=1、PYTHONPATH 为仓库根，再执行：

```powershell
.venv/Scripts/python.exe -m pytest tests/test_p6_audit_permissions.py
.venv/Scripts/python.exe -m pytest tests/test_p6_audit_permissions_integration.py -m integration
```

集成需要受信任工程数据库连接有创建随机 schema/角色权限及已安装 pgcrypto；用随机真实登录测试，finally 清理仅自身对象。P6_AUDIT_PERMISSIONS_EVIDENCE_DIR 指定逐项 JSON 目录。费用零、无模型请求、假工具、未修改共享 schema；不是 OS 身份隔离或 WP06 全硬门封存。
