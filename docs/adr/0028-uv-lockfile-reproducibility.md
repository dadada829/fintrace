# ADR-0028：用 uv.lock 固定 Python 依赖

- 日期：2026-09-30
- 状态：已采纳，待实施
- 关联阶段：P0、P8

## 背景

仓库当前只有带下限的 `backend/pyproject.toml`，没有 `uv.lock`、Poetry lock 或受约束的 requirements 文件。
现有 venv 能通过质量门，只能证明这一台机器的解析结果可用，不能证明下一次安装得到同一组依赖。README
曾写“uv 或 Poetry 二选一，锁死 lockfile”，但没有选择，也没有验收门。

## 决策

选择 uv。`backend/pyproject.toml` 继续作为依赖声明，`backend/uv.lock` 作为唯一解析结果并提交 Git。
开发/CI 用 `uv sync --frozen --extra dev`；运行需要 A 股探针时额外加 `--extra a-share`。CI 必须拒绝
lockfile 与 pyproject 不同步，不允许安装时临时升级锁外依赖。

当前环境没有 uv，且仓库没有 `uv.lock`，因此本 ADR 只完成选型，P0 新可复现性门仍为未通过。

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
