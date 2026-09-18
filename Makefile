# FinTrace —— 任务入口
#
# 环境差异说明：本项目在 Windows(Git Bash) / Linux / macOS 上都能跑。
# make 与 docker 不是所有机器都装，所以同时提供 scripts/dev.py：
#     python scripts/dev.py <task>
# 两者目标完全一致，Makefile 只是薄封装。
#
# 所有 task 都通过同一个 Python 解释器执行，避免"我的机器上能跑"。

SHELL := /bin/bash
BACKEND := backend
PY := $(BACKEND)/.venv/Scripts/python.exe
ifeq ($(OS),Windows_NT)
	PY := $(BACKEND)/.venv/Scripts/python.exe
else
	PY := $(BACKEND)/.venv/bin/python
endif

.DEFAULT_GOAL := help

.PHONY: help
help: ## 显示所有可用任务
	@grep -hE '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

# ---------------------------------------------------------------------------
# 环境
# ---------------------------------------------------------------------------

.PHONY: venv
venv: ## 创建虚拟环境
	cd $(BACKEND) && python -m venv .venv

.PHONY: install
install: ## 安装依赖（含 dev）
	cd $(BACKEND) && $(CURDIR)/$(PY) -m pip install -e ".[dev]"

.PHONY: env
env: ## 从模板生成 .env（已存在则不覆盖）
	@if [ -f $(BACKEND)/.env ]; then \
		echo "$(BACKEND)/.env 已存在，跳过"; \
	else \
		cp $(BACKEND)/.env.example $(BACKEND)/.env && echo "已生成 $(BACKEND)/.env"; \
	fi

# ---------------------------------------------------------------------------
# 基础设施
# ---------------------------------------------------------------------------

.PHONY: up
up: ## 启动 postgres + redis
	docker compose -f infra/docker-compose.yml up -d

.PHONY: down
down: ## 停止基础设施（保留数据卷）
	docker compose -f infra/docker-compose.yml down

.PHONY: nuke
nuke: ## 停止基础设施并删除数据卷（不可逆）
	docker compose -f infra/docker-compose.yml down -v

.PHONY: ps
ps: ## 查看基础设施状态
	docker compose -f infra/docker-compose.yml ps

.PHONY: logs
logs: ## 跟踪基础设施日志
	docker compose -f infra/docker-compose.yml logs -f --tail=100

# ---------------------------------------------------------------------------
# 数据库迁移
# ---------------------------------------------------------------------------

.PHONY: migrate
migrate: ## 升级到最新迁移
	cd $(BACKEND) && $(CURDIR)/$(PY) -m alembic upgrade head

.PHONY: migrate-down
migrate-down: ## 回退一个迁移
	cd $(BACKEND) && $(CURDIR)/$(PY) -m alembic downgrade -1

.PHONY: revision
revision: ## 生成迁移（用法：make revision m="add xxx table"）
	cd $(BACKEND) && $(CURDIR)/$(PY) -m alembic revision --autogenerate -m "$(m)"

.PHONY: sql
sql: ## 打印离线迁移 SQL（不连库）
	cd $(BACKEND) && $(CURDIR)/$(PY) -m alembic upgrade head --sql

# ---------------------------------------------------------------------------
# 开发
# ---------------------------------------------------------------------------

.PHONY: dev
dev: ## 启动开发服务器（热重载）
	cd $(BACKEND) && $(CURDIR)/$(PY) -m uvicorn app.main:create_app --factory --reload --host 127.0.0.1 --port 8000

.PHONY: serve
serve: ## 启动生产模式服务器（无热重载）
	cd $(BACKEND) && $(CURDIR)/$(PY) -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000

# ---------------------------------------------------------------------------
# 质量
# ---------------------------------------------------------------------------

.PHONY: lint
lint: ## ruff 检查（app + tests + migrations + scripts）
	cd $(BACKEND) && $(CURDIR)/$(PY) -m ruff check app tests migrations ../scripts

.PHONY: fmt
fmt: ## ruff 格式化 + 自动修复
	cd $(BACKEND) && $(CURDIR)/$(PY) -m ruff format app tests migrations ../scripts && $(CURDIR)/$(PY) -m ruff check --fix app tests migrations ../scripts

.PHONY: typecheck
typecheck: ## mypy 类型检查
	cd $(BACKEND) && $(CURDIR)/$(PY) -m mypy

.PHONY: test
test: ## 运行测试
	cd $(BACKEND) && $(CURDIR)/$(PY) -m pytest

.PHONY: cov
cov: ## 运行测试并输出覆盖率
	cd $(BACKEND) && $(CURDIR)/$(PY) -m pytest --cov=app --cov-report=term-missing

.PHONY: check
check: lint typecheck test ## 一次跑完 lint + typecheck + test

.PHONY: precommit
precommit: ## 安装 git pre-commit 钩子
	cd $(BACKEND) && $(CURDIR)/$(PY) -m pre_commit install

# ---------------------------------------------------------------------------
# 其他
# ---------------------------------------------------------------------------

.PHONY: smoke
smoke: ## 对运行中的服务做一次链路验收（需先 make dev）
	$(PY) scripts/smoke.py

.PHONY: clean
clean: ## 清理缓存与临时产物（保留 backend/var/backups）
	rm -rf $(BACKEND)/.pytest_cache $(BACKEND)/.mypy_cache $(BACKEND)/.ruff_cache
	rm -rf .pytest_cache .mypy_cache .ruff_cache
	find $(BACKEND) scripts -type d -name __pycache__ -prune -exec rm -rf {} +
	@# 保留 var/backups：那里是手工导出的数据备份，不该被日常清理带走
	@if [ -d $(BACKEND)/var ]; then 		find $(BACKEND)/var -mindepth 1 -maxdepth 1 -not -name backups -exec rm -rf {} + ; 		[ -d $(BACKEND)/var/backups ] && echo "已保留 $(BACKEND)/var/backups（手工备份）" ; 	fi
