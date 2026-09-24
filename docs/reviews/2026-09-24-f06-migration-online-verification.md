# F-06 验证记录：facts 部分唯一索引迁移

## 日期与范围

- 日期：2026-09-24
- 范围：`uq_facts_identity` 从全表唯一约束改为仅约束 `superseded_by IS NULL` 的部分唯一索引。
- 迁移：`backend/migrations/versions/20260923_2030_a3f1c0de5b27_p2_f03_facts_partial_unique.py`

## 修改内容

迁移先删除旧唯一约束，再创建同名部分唯一索引，使当前事实保持身份唯一，同时允许历史版本通过 `superseded_by` 形成版本链。降级路径恢复原唯一约束。

## 可复现验证

```powershell
.\.venv\Scripts\alembic.exe upgrade --sql
.\.venv\Scripts\alembic.exe downgrade --sql
```

两条离线 SQL 生成命令均成功。

以下在线命令已尝试，但目标 PostgreSQL 没有响应，命令最终中止并返回退出码 1：

```powershell
.\.venv\Scripts\alembic.exe current
.\.venv\Scripts\alembic.exe check
.\.venv\Scripts\alembic.exe upgrade head
```

默认目标为 `postgresql+asyncpg://fintrace:fintrace@127.0.0.1:5432/fintrace`。在线 downgrade 未执行。

## 结论与限制

- 离线迁移脚本语法和正反向 SQL 生成已验证。
- 不能声称迁移已在线应用，也不能声称 `alembic check` 在线通过。
- 数据库恢复后必须重新运行 `current`、`check`、`upgrade head`，并补充真实版本链插入与旧身份拒绝的集成测试。
