# ADR-0028：用 uv.lock 固定 Python 依赖

- 日期：2026-09-30
- 状态：已实施，双干净环境验收通过
- 关联阶段：P0、P8

## 背景

选型时仓库只有带下限的 `backend/pyproject.toml`，没有 `uv.lock`、Poetry lock 或受约束的 requirements 文件。
现有 venv 能通过质量门，只能证明这一台机器的解析结果可用，不能证明下一次安装得到同一组依赖。README
曾写“uv 或 Poetry 二选一，锁死 lockfile”，但没有选择，也没有验收门。

## 决策

选择 uv。`backend/pyproject.toml` 继续作为依赖声明，`backend/uv.lock` 作为唯一解析结果并提交 Git。
开发/CI 用 `uv sync --frozen --extra dev`；运行需要 A 股探针时额外加 `--extra a-share`。CI 必须拒绝
lockfile 与 pyproject 不同步，不允许安装时临时升级锁外依赖。

实施中固定 uv 为 `0.12.21`、构建后端 hatchling 为 `1.32.4`；`dev` extra 也声明相同 uv 版本。
安装、完整质量门和 pre-commit 都先执行 `uv lock --check --offline`。
`--frozen` 不校验声明与锁是否一致，故必须由该检查拒绝过期或缺失的锁。
官方语义见 [uv 锁定与同步](https://docs.astral.sh/uv/concepts/projects/sync/)。

`UV_PROJECT_ENVIRONMENT` 是 uv、开发命令和提交钩子共用的环境选择入口；相对路径统一以
`backend/` 为基准。独立验收使用新目录，保留原开发环境。
进展和原始证据见 [P0 关闭记录](../reviews/2026-09-30-p0-closure.md)。

干净环境实测补充：仅按原版本下限解析会安装 SQLAlchemy 2.1.1，其 `Select` 泛型协议
与现有 2.0 注解不同，mypy 在两个领域模块报 14 个错误。因此声明增加 `<2.1`，本轮锁定
2.0 系列；完整门和真实数据库回归验证该兼容边界。2.1 升级需要单独迁移 ORM 类型契约后复验。

## 备选方案

- Poetry：同样能锁定，但项目已使用标准 PEP 621，没有需要 Poetry 专有工作流的理由。
- `pip freeze`：会把本机偶然安装、平台相关包和间接依赖混在一起，难以表达 extras，拒绝作为源锁。
- 继续只用版本下限：安装简单，但解析会随时间漂移，与可复现目标冲突。

## 代价

开发机和 CI 多一个 uv 工具；每次依赖声明变化都要更新并审查较大的 lock diff；不同平台的解析结果会让
lockfile 包含当前机器未安装的分支。换来的收益是干净环境、CI 和本地共享同一依赖图。

## 重新评估条件

只有 uv 无法支持项目目标平台、extras 或私有源时才重新选型。更换工具必须删除旧锁、增加迁移说明并在
两个干净环境重跑完整质量门。

## 验证计划

安装 uv 后生成 `backend/uv.lock`；在两个没有现有 venv 的 Python 3.11 环境运行 frozen sync，随后执行
迁移、`scripts/dev.py check` 和 smoke。两次解析的 lock hash 必须相同。

## 实施验收（2026-09-30）

同源代码候选 `66c2a08` 在两个新建的 Python 3.11.16 虚拟环境 A-v3 / B-v2 冻结安装；
两者不继承系统 site-packages，包清单、源代码和锁文件 SHA-256 均相同。
每套环境均通过 862 单元、68 真库集成、203 文件格式、152 源文件类型检查；
合并分支覆盖率 91%，超过 90% 硬门。各自真实迁移往返、`alembic check`、
真实 Uvicorn HTTP smoke 和 lifespan 关闭均通过；同源候选全仓 13 个提交钩子通过。
原始失败、复跑、完整指纹和命令见 [P0 关闭记录](../reviews/2026-09-30-p0-closure.md)。

本次验证同一 Windows 主机的独立环境，不宣称跨平台或远程 CI 已运行；
未执行可选 A 股在线 extra 的业务验收，readiness 的真实降级与第三方弃用告警仍保留。
