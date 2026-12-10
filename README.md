# FinTrace

**可回查原文的财报研究与尽调工作台。** 导入 A 股年报，查询合并财务指标、追问同比，从答案直接跳到 PDF 的金额原格或披露段落。

**开发预览** · [财报问答演示](#看一个例子) · [本地快速开始](#本地运行) · [功能与范围](#核心功能) · [架构与 API](#系统架构) · [测试与贡献](#测试与贡献)

## 看一个例子

选中**欧普照明（603515）2024 年年度报告**。问「2024 年合并口径营业收入是多少？」，得到 **7,096,343,305.89 元**。同一会话追问「那同比下降了多少？」，得到 **下降 8.96%**。

打开引用，核对第 75 页合并利润表「营业收入」行。2024 年和 2023 年两个原格分别给出本期金额和比较期金额 **7,794,988,062.81 元**。 [官方年报第 75 页](https://static.cninfo.com.cn/finalpage/2025-04-29/1223369296.PDF#page=75) · [浏览器复验记录](frontend/README.md#v1-验收记录)

![FinTrace 财报问答界面，左侧展示营业收入与引用，右侧高亮年报第 75 页的金额单元格](docs/images/fintrace-pdf-citation.png)

## 核心功能

| 功能 | 在工作台中可以做什么 |
| --- | --- |
| **准备年报** | 上传 PDF，查看解析、发行主体确认、财务事实提取和索引进度。启用获取功能后，可按公司和财年查找官方年报。 |
| **取数与追问** | 查询合并三大财务报表中的指标，从同一报告的可比期间计算同比。主体、期间或指标有歧义时，系统会要求澄清。 |
| **原文回查** | 点击引用跳到金额单元格、披露区域或原页。扫描页可使用 OCR 提取和检索，引用会标明 OCR 来源。 |
| **披露分析** | 在配置检索、模型及预算后，结合报告内的证据解读披露。证据缺失或冲突时，回答会说明缺口。 |
| **尽调任务** | 在具备治理权限和运行配置时，提交已审核的年报，跟踪任务进度、回放事件，核对规则结果和报告依据。 |

### 适用范围

V1.0 面向**中国内地 A 股非金融上市公司的官方中文 PDF 年报**，使用自然年度、人民币和合并口径。精确取数要求能核对同版原件的财务表格单元格。季度、半年度、金融企业和跨市场资料属于实验范围。 [V1.0 产品范围](docs/adr/0081-v1-release-support-profile.md)

欧普照明与飞科电器的营业收入和同报告同比已有真实原件的工程复验。全量指标、三年趋势、披露分析和尽调能力各自按 V1.0 协议验收，当前版本仍处于开发预览。 [空库复验记录](frontend/README.md#v1-验收记录) · [版本验收协议](docs/evaluation/fintrace-v1-acceptance.md)

## 本地运行

需要 **Git、Python 3.11+、Docker Compose**。运行浏览器工作台还需 **Node.js 22.12+ 和 npm**。以下命令适用于 PowerShell、Bash 和 Zsh，从仓库根目录执行，除非步骤另有说明。

### 1. 安装依赖并迁移数据库

首次运行时，从存放项目的目录执行 `git clone` 和 `cd fintrace`。如果已有本地仓库，进入仓库根目录，从安装 `uv` 开始。`env` 仅在缺少 `backend/.env` 时从模板生成。

```bash
git clone https://github.com/dadada829/fintrace.git
cd fintrace
python -m pip install uv==0.12.21
python scripts/dev.py install
python scripts/dev.py env
python -c "from pathlib import Path; Path('backend/var/data').mkdir(parents=True, exist_ok=True)"
docker compose -f infra/docker-compose.yml up -d --wait
python scripts/dev.py migrate
```

已有 PostgreSQL 和 Redis 时，在迁移前写入对应连接地址，可以跳过 Compose 启动。PostgreSQL 16 需要 `pgvector` 和 `pg_jieba`，并预加载 `pg_jieba`。 [环境变量模板](backend/.env.example) · [数据库镜像说明](infra/postgres/README.md)

### 2. 准备工作台登录

空库首次体验时，生成一枚本地产品令牌以启用上传和确定性财务问答。已有部署给出的产品令牌时可直接使用。只调试后端 API 时可跳到下一步。

<details>
<summary>生成本地产品令牌和配置</summary>

进入后端项目的 Python 交互终端。

```bash
python -m uv run --project backend --no-sync python
```

粘贴以下代码。它使用当前仓库的默认配置，在 `backend/var/` 下生成独立的本地配置和访问清单。

```python
import hashlib
import json
import secrets
from pathlib import Path
from tempfile import mkdtemp

import yaml

backend = Path("backend").resolve()
token = secrets.token_urlsafe(32)
entry = {
    "principal": "local-reader",
    "token_sha256": hashlib.sha256(token.encode("utf-8")).hexdigest(),
    "upload": True,
}
local = Path(mkdtemp(prefix="readme-", dir=backend / "var"))
access = local / "access.json"
raw = json.dumps({"entries": [entry]}).encode("utf-8")
access.write_bytes(raw)

config = yaml.safe_load((backend / "config.yaml").read_text(encoding="utf-8"))
config["ingest"].update(
    product_access_file=access.relative_to(backend).as_posix(),
    product_access_sha256=hashlib.sha256(raw).hexdigest(),
    auto_facts_enabled=True,
    auto_embed_enabled=False,
    product_models_enabled=False,
)
settings = local / "config.yaml"
settings.write_text(yaml.safe_dump(config, allow_unicode=True), encoding="utf-8")
print("FINTRACE_CONFIG_FILE=" + settings.relative_to(backend).as_posix())
print("产品访问令牌", token)
exit()
```

用终端输出的 `FINTRACE_CONFIG_FILE=…` 替换 `backend/.env` 中的同名配置，将产品令牌保存在本地供登录使用。这套配置开启事实提取，上传与确定性问答无需模型密钥。

</details>

### 3. 启动服务

**终端一，在仓库根目录启动 FastAPI。** 只调试后端时，到这一步即可打开接口文档。另开终端可运行 `python scripts/dev.py smoke` 验证服务响应。

```bash
python scripts/dev.py dev
```

**终端二，从仓库根目录进入 `frontend/` 并启动 Next.js。**

```bash
cd frontend
npm ci
npm run build -- --webpack
npm run start
```

**终端三，在仓库根目录启动同源代理。** 产品会话、文档上传和 SSE 通过这个入口访问。

```bash
python scripts/p7_same_origin_proxy.py --listen 127.0.0.1:3002 --frontend 127.0.0.1:3000 --backend 127.0.0.1:8000
```

| 地址 | 用途 |
| --- | --- |
| [127.0.0.1:3002](http://127.0.0.1:3002) | 浏览器工作台，使用产品令牌登录 |
| [127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) | FastAPI 交互式 API 文档 |
| [存活检查](http://127.0.0.1:8000/healthz) · [就绪检查](http://127.0.0.1:8000/readyz) | 排查后端进程、数据库连接及数据目录 |

### 4. 导入第一份年报

1. 在工作台进入「准备材料」，导入欧普照明 2024 年度报告的完整 PDF。 [官方 PDF](https://static.cninfo.com.cn/finalpage/2025-04-29/1223369296.PDF)
2. 查看解析和事实提取状态。如果页面要求确认发行主体，核对交易所、证券代码和报告期后按提示确认。
3. 从导入页点击「选择此财报提问」，尝试[示例问题](#看一个例子)，点击结果中的引用核对原表。

完整复现 V1 已审核路径时，按空库流程和只读审核登记将文档 ID 绑定到同版官方原件。提交尽调还需要治理身份、输入政策和成文配置。 [空库复验](frontend/README.md#空库复验) · [上传年报审核登记](frontend/README.md#上传年报审核登记)

结束体验时可使用 `Ctrl+C` 停止三个终端的服务，再从仓库根目录执行 `python scripts/dev.py down` 停止 Compose 基础设施并保留数据卷。

## 配置说明

`backend/.env` 管理连接地址和密钥。`FINTRACE_CONFIG_FILE` 指向配置运行开关与政策的 YAML，其中文件相对路径以 `backend/` 为基准。 [环境变量模板](backend/.env.example) · [默认运行配置](backend/config.yaml)

| 配置 | 用途 |
| --- | --- |
| `FINTRACE_DATABASE_URL` | 后端和 Alembic 迁移使用的 PostgreSQL 连接地址 |
| `FINTRACE_REDIS_URL`、`FINTRACE_REDIS_ENABLED` | Redis 连接与开关 |
| `FINTRACE_CONFIG_FILE` | 选择运行配置 YAML |
| `storage.data_dir` | 保存本地原件及处理产物，默认 `backend/var/data` |
| `ingest.product_access_file`、`ingest.product_access_sha256` | 绑定产品身份、文档权限和上传权限 |
| `ingest.auto_facts_enabled`、`ingest.ocr_enabled` | 控制上传后的事实提取与扫描识别。`dev.py install` 包含 OCR 依赖 |
| `FINTRACE_LLM_*`、`FINTRACE_EMBEDDING_*`、`FINTRACE_RERANK_*` | 按使用的能力设置生成、向量化与重排服务。模型路径同时需要对应的费用政策、预算和适用的检索校准 |
| `acquisition.*` | 配置官方来源清单及主体目录，年报自动获取默认关闭 |
| `governance.*`、`p7.*` | 启用尽调工作台，配置治理身份、权限和审核后的任务输入 |

## 系统架构

```mermaid
flowchart LR
    UI["Next.js 工作台"] -->|"HTTP / SSE"| API["FastAPI"]
    API --> Ingest["PDF 解析、OCR 与财务事实提取"]
    API --> Answer["财务取数、披露检索与证据校验"]
    API --> Run["尽调编排、审批与报告发布"]
    Ingest --> PG[("PostgreSQL")]
    Answer --> PG
    Run --> PG
    Ingest --> PDF[("原始 PDF 存储")]
    Answer --> PDF
    API -.-> Redis[("Redis")]
```

财务事实保留主体、期间、合并口径、币种、单位和来源定位。数值从合格事实或获准回查的原表中取得，计算使用 `Decimal` 并保存输入依据。披露说明在发布前核对证据及引用。持久任务将步骤和事件写入 PostgreSQL，工作台使用 SSE 读取进度并按事件游标续读。 [架构设计](ARCHITECTURE.md) · [证据数据契约](docs/adr/0029-p3-evidence-bundle-contract.md) · [统一问答与发布校验](docs/adr/0078-unified-answer-v2-trustworthy-analysis.md)

### 代码与文档导航

| 路径 | 内容 |
| --- | --- |
| [`backend/app/ingest/`](backend/app/ingest/) · [`backend/app/facts/`](backend/app/facts/) | PDF 摄取、表格提取、财务指标与计算 |
| [`backend/app/answer/`](backend/app/answer/) · [`backend/app/rag/`](backend/app/rag/) · [`backend/app/conversations/`](backend/app/conversations/) | 问答、引用校验、检索与会话 |
| [`backend/app/workflow/`](backend/app/workflow/) · [`backend/app/diligence/`](backend/app/diligence/) · [`backend/app/gating/`](backend/app/gating/) | 持久编排、尽调业务、治理审批和审计 |
| [`backend/migrations/`](backend/migrations/) · [`backend/tests/`](backend/tests/) | Alembic 数据库迁移及后端测试 |
| [`frontend/`](frontend/) | Next.js、TypeScript、PDF 阅读器、界面测试与 API 契约 |
| [`infra/`](infra/) · [`scripts/`](scripts/) | 本地基础设施、开发入口与复验脚本 |
| [架构决策](docs/adr/README.md) · [实施索引](docs/implementation/README.md) · [版本验收](docs/evaluation/fintrace-v1-acceptance.md) | 设计依据、实现与验证记录 |

### API 入口

下列业务路径使用 `/api/v1` 前缀，访问权限由后端检查。完整请求体及响应结构以本地 [OpenAPI 文档](http://127.0.0.1:8000/docs) 为准。

| 路径 | 用途 |
| --- | --- |
| `POST /documents` · `GET /documents/{doc_id}/processing` | 上传 PDF，读取文档处理状态 |
| `GET /product-documents` · `GET /product-documents/{doc_id}/source-pdf` | 读取授权文档列表和 PDF 原件 |
| `POST /answers` · `POST /conversations/{session_id}/turns` | 单次提问与会话追问 |
| `POST /report-acquisitions` | 创建官方年报获取任务，需启用获取配置 |
| `POST /p7/runs` · `GET /p7/runs/{run_id}/stream` | 提交已登记输入的尽调任务，订阅事件流 |
| `GET /p7/runs/{run_id}/report` · `GET /p7/runs/{run_id}/replay` | 查看已发布报告和历史回放 |

## 常见问题

| 现象 | 核对项 |
| --- | --- |
| `/healthz` 正常，`/readyz` 报错 | 查 PostgreSQL 连接、Redis 配置和数据目录。新库先执行 `python scripts/dev.py migrate`，并确认 PostgreSQL 扩展已加载。 |
| 工作台无法登录或上传 | 使用 3002 同源入口。核对 `FINTRACE_CONFIG_FILE`、产品令牌和对应身份的 `upload` 权限。手工修改访问清单后需要重新计算文件 SHA-256，更新配置并重启后端。 |
| PDF 已解析，财务问答仍缺数据 | 在导入页检查「主体确认」和「事实提取」状态，核对报告版本及报表口径。扫描件可定位原页，精确金额需要可核验的原表单元格。 |
| 能问答，尽调创建页仍提示缺资格 | 检查年报审核登记、产品会话与治理主体映射、输入政策及成文配置。详见[上传年报审核登记](frontend/README.md#上传年报审核登记)。 |
| PostgreSQL 镜像无法拉取 | 核对镜像仓库权限和网络，或按[镜像构建说明](infra/postgres/README.md)准备含两项扩展的实例。 |

## 测试与贡献

在仓库根目录执行后端检查。`test` 默认运行非集成用例，`integration` 用于配置好真实测试库后的集成测试。

```bash
python scripts/dev.py lock-check
python scripts/dev.py lint
python scripts/dev.py typecheck
python scripts/dev.py test
```

在 `frontend/` 安装依赖后执行前端检查。开发界面时可运行 `npm run dev -- --webpack`。真实 API 集成、空库复验及报告发布检查见[前端开发文档](frontend/README.md)。

```bash
npm run typecheck
npm run lint
npm test
npm run build -- --webpack
```

欢迎通过 [GitHub Issues](https://github.com/dadada829/fintrace/issues) 报告问题，也欢迎提交 PR。财务取数或引用问题请附上可公开的原件链接、报告期和版本、提问原文、实际结果，以及预期金额或页码。 [路线图](ROADMAP.md) · [实现与复验记录](docs/implementation/README.md)

## 许可证

项目声明采用 **AGPL-3.0-only**。 [许可声明](backend/pyproject.toml)
