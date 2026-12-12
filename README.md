<h1 align="center">FinTrace</h1>

<p align="center">
  <strong>从一句财报问题，追到年报里的那一格。</strong><br>
  面向 A 股年报的财务问答与尽调工作台
</p>

<p align="center">
  <a href="docs/adr/0081-v1-release-support-profile.md"><img alt="开发预览" src="https://img.shields.io/badge/status-preview-b7791f"></a>
  <a href="backend/pyproject.toml"><img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-3776ab"></a>
  <a href="infra/postgres/README.md"><img alt="PostgreSQL 16" src="https://img.shields.io/badge/PostgreSQL-16-4169e1"></a>
  <a href="backend/pyproject.toml"><img alt="AGPL-3.0-only" src="https://img.shields.io/badge/license-AGPL--3.0--only-087f73"></a>
</p>

<p align="center">
  <a href="#问答示例">问答示例</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="#完整工作台">完整工作台</a> ·
  <a href="#工作原理">工作原理</a> ·
  <a href="#开发与贡献">开发与贡献</a>
</p>

FinTrace 从年报 PDF 中提取财务数据，保留每个金额对应的公司、期间、报表口径和原文位置。你可以先查一个数，再追问同比，最后打开引用，逐项核对计算用到的两个金额。

- **查数字** · 从合并资产负债表、利润表和现金流量表中提取指标，用 `Decimal` 计算，保留公式和输入依据。
- **读披露** · 检索年报正文和附注，查看回答引用的段落。扫描页支持 OCR，识别文字会标明来源。
- **核对证据** · 在 PDF 中定位到金额单元格、披露区域或原页。遇到口径歧义或证据冲突时，系统会要求澄清或说明缺口。
- **跟进尽调** · 对已审核的材料运行尽调任务，查看规则结果、审批记录和报告依据，断线后可继续读取任务事件。

> **开发预览** · 当前重点验证中国内地 A 股非金融上市公司的官方中文 PDF 年报，采用自然年度、人民币、合并口径。跨年报趋势仍在验证中。金融企业、季报、半年报及其他市场资料属于实验范围。详见 [V1 支持范围](docs/adr/0081-v1-release-support-profile.md) 和 [验收协议](docs/evaluation/fintrace-v1-acceptance.md)。

## 问答示例

选中**欧普照明（603515）2024 年年度报告**，在同一会话里连续提问。

| 问题 | 回答摘要 | 核对位置 |
| --- | --- | --- |
| 欧普照明 2024 年合并营业收入是多少？ | **7,096,343,305.89 元** | 合并利润表「其中：营业收入」行，2024 年度列 |
| 那同比下降了多少？ | **下降 8.96%** | 同一行的 2023 年度列，基期为 7,794,988,062.81 元 |

打开[年报第 75 页](https://static.cninfo.com.cn/finalpage/2025-04-29/1223369296.PDF#page=75)，会看到「营业总收入」和「其中：营业收入」两行的金额恰好相同。要核对这个答案，除了数字，还要看**引用落在哪一行、哪一年**。

```text
同比增速 = (本期营业收入 − 上期营业收入) ÷ 上期营业收入
         = (7,096,343,305.89 − 7,794,988,062.81) ÷ 7,794,988,062.81
         ≈ −8.96%
```

这组结果来自已审核原件的[浏览器复验](frontend/README.md#v1-验收记录)。也可以用[飞科电器 2024 年报第 64 页](https://static.cninfo.com.cn/finalpage/2025-04-30/1223423209.PDF#page=64)交叉验证同一流程，预期营业收入为 **4,147,209,853.76 元**，同比下降 **18.03%**。[两份样例的原件摘要与预期值](scripts/fixtures/p7_annual_cold_reference.json)

## 快速开始

先用 FastAPI 自带的文档工作台上传 PDF、查询金额和查看引用。**这条路径无需 Node.js 或模型 API Key**。需要在 PDF 中高亮原文、回放任务或查看报告时，再启动[完整工作台](#完整工作台)。

### 1. 安装依赖

准备 Git、Python 3.11+ 和支持 `--wait` 的 Docker Compose。已有仓库可从第三行开始，后续命令默认在仓库根目录执行。

```bash
git clone https://github.com/dadada829/fintrace.git
cd fintrace
python -m pip install uv==0.12.21
python scripts/dev.py install
python scripts/dev.py env
python -c "from pathlib import Path; Path('backend/var/data').mkdir(parents=True, exist_ok=True)"
```

`install` 按锁文件安装后端、开发和 OCR 依赖。`env` 从[模板](backend/.env.example)生成 `backend/.env`，已有文件会保留。

### 2. 启动数据库

```bash
docker compose -f infra/docker-compose.yml up -d --wait
python scripts/dev.py migrate
```

[Compose](infra/docker-compose.yml) 启动 PostgreSQL 16 和 Redis 7。若镜像仓库需要授权，或使用自建数据库，请先查看[数据库镜像说明](infra/postgres/README.md)。PostgreSQL 需要安装 `pgvector` 和 `pg_jieba`，并预加载 `pg_jieba`。使用已有实例时，在迁移前将 `backend/.env` 中的连接地址指向本地开发库。

### 3. 创建本地访问令牌

首次在空库体验时，展开下方命令生成一枚允许上传的令牌。已有产品访问配置和令牌的部署可以跳过此步。

<details>
<summary><strong>生成访问清单和本地配置（PowerShell / Bash）</strong></summary>

整段复制到终端执行。命令在 `backend/var/` 下新建独立目录，开启财务事实提取，关闭自动向量化和产品模型调用。访问清单只保存令牌摘要。

```bash
python -m uv run --project backend --no-sync python -c "
import hashlib, json, secrets, tempfile
from pathlib import Path
import yaml

root = Path('backend').resolve()
local = Path(tempfile.mkdtemp(prefix='local-', dir=root / 'var'))
token = secrets.token_urlsafe(32)
entry = dict(principal='local-reader', upload=True, token_sha256=hashlib.sha256(token.encode()).hexdigest())
access = local / 'access.json'
access.write_bytes(json.dumps(dict(entries=[entry])).encode())

config = yaml.safe_load((root / 'config.yaml').read_text(encoding='utf-8'))
config['ingest'].update(
    product_access_file=access.relative_to(root).as_posix(),
    product_access_sha256=hashlib.sha256(access.read_bytes()).hexdigest(),
    auto_facts_enabled=True, auto_embed_enabled=False, product_models_enabled=False,
)
settings = local / 'config.yaml'
settings.write_text(yaml.safe_dump(config, allow_unicode=True), encoding='utf-8')
print('FINTRACE_CONFIG_FILE=' + settings.relative_to(root).as_posix())
print('Token:', token)
"
```

</details>

用输出的 `FINTRACE_CONFIG_FILE=…` 替换 `backend/.env` 中的同名行。将 `Token` 保存在本地，登录时只粘贴令牌值。请勿把令牌、`.env` 或私有财报提交到仓库。

### 4. 上传第一份年报

```bash
python scripts/dev.py dev
```

1. 打开 [文档工作台](http://127.0.0.1:8000/upload)，输入访问令牌，点击「进入」。
2. 下载[欧普照明 2024 年年度报告](https://static.cninfo.com.cn/finalpage/2025-04-29/1223369296.PDF)，选择完整 PDF，点击「上传并处理」。
3. 在「我的文档」查看处理进度。若提示确认发行主体，对照封面核实上交所证券代码 `603515`、发行人全称「欧普照明股份有限公司」，填写确认依据并继续。
4. 等待「财务事实」处理完成，展开「单次问答」，输入「2024 年合并营业收入是多少？」，点击「查找答案」。展开「原文与来源定位」核对引用。

本地配置适合验证上传和单次取数。复现上面的**连续追问与原格高亮**时，还需按[空库复验流程](frontend/README.md#空库复验)将文档 ID 和同版官方原件绑定，并加载审核后的配置。

## 完整工作台

保留后端进程，准备 **Node.js 22.12+ 和 npm**，再从仓库根目录打开两个终端。

**终端二** · 构建并启动 Next.js。

```bash
cd frontend
npm ci
npm run build -- --webpack
npm run start
```

**终端三** · 启动同源代理，让浏览器通过同一个地址访问页面、API 和事件流。

```bash
python scripts/p7_same_origin_proxy.py --listen 127.0.0.1:3002 --frontend 127.0.0.1:3000 --backend 127.0.0.1:8000
```

打开 [127.0.0.1:3002](http://127.0.0.1:3002)，进入「准备材料」。在导入页选择已处理的年报，点击「选择此财报提问」→「开始连续问答」。财报问答使用产品访问令牌，尽调与审批另需治理权限。

结束时在各终端按 `Ctrl+C`。使用 Compose 的开发环境可在仓库根目录运行 `python scripts/dev.py down` 停止数据库并保留数据卷。

### 按需开启功能

[环境变量](backend/.env.example)管理连接地址和密钥。`FINTRACE_CONFIG_FILE` 指向运行时使用的 [YAML 配置](backend/config.yaml)，相对路径以 `backend/` 为基准。

| 需要的能力 | 配置和前提 |
| --- | --- |
| 审核后的 A 股问答 | [登记同版官方原件](frontend/README.md#上传年报审核登记)，配置 `answer_synthesis.a_share_profile`。当前仅限非生产环境。 |
| 向量检索与披露解读 | 按需设置 `FINTRACE_EMBEDDING_*`、`FINTRACE_RERANK_*`、`FINTRACE_LLM_*`。开启对应功能前需配置费用、预算及适用的[检索校准](backend/config.yaml)。 |
| 按公司和财年获取年报 | [配置官方来源和主体目录](docs/adr/0072-report-auto-acquisition.md)，启用 `acquisition` 并授予获取权限。 |
| 尽调、审批与报告 | 启用 `governance` 和 `p7`，配置身份映射、输入政策及成文服务。参见[工作台接入说明](frontend/README.md#v1-本地入口)。 |

## 工作原理

```mermaid
flowchart LR
    PDF["年报 PDF"] --> Parse["版面解析与 OCR"]
    Parse --> Table["表格与财务事实"]
    Parse --> Text["正文与附注"]
    Table --> Calc["核对口径与计算"]
    Text --> Search["检索与重排"]
    Calc --> Check["核验金额与引用"]
    Search --> Check
    Check --> Answer["回答与原文定位"]
    Check --> Gap["澄清问题或说明缺口"]
```

**数字从哪里来？** [财务事实层](backend/app/facts/)记录科目、期间、币种、单位和来源。计算前先检查输入是否可比。例如，同一份年报的同比优先核对本期列和比较列，空白或未披露的金额不能直接当作零。

**引用能定位多准？** [检索层](backend/app/rag/)提供候选证据，[问答层](backend/app/answer/)核对证据与结论。金额需要能核验的表格单元格，披露可以定位到段落或整页。扫描页上的 OCR 文字可供检索，精确取数仍须核对原表。

**任务如何恢复？** [工作流引擎](backend/app/workflow/)把步骤和事件写入 PostgreSQL。[尽调工作台](frontend/)通过 SSE 订阅进度，断线后按事件游标续读，也可以回放已完成的任务。

[系统架构](ARCHITECTURE.md) · [架构决策](docs/adr/README.md) · [证据数据结构](docs/adr/0029-p3-evidence-bundle-contract.md) · [问答与发布校验](docs/adr/0078-unified-answer-v2-trustworthy-analysis.md)

<details>
<summary><strong>常用 API</strong></summary>

服务启动后可查看 [OpenAPI 文档](http://127.0.0.1:8000/docs)。下表省略统一前缀 `/api/v1`。产品接口支持 `Authorization: Bearer <产品令牌>`，浏览器也可使用同源产品会话。可选路由取决于当前配置和权限。

| 接口 | 用途 |
| --- | --- |
| `POST /documents` · `GET /documents/{doc_id}/processing` | 上传与查询处理进度 |
| `GET /product-documents` · `GET /product-documents/{doc_id}/source-pdf` | 查看授权文档与 PDF 原件 |
| `POST /answers` | 在指定文档中单次提问 |
| `POST /conversations` · `POST /conversations/{session_id}/turns` | 创建会话与连续提问 |
| `POST /report-acquisitions` | 创建官方年报获取任务 |
| `POST /p7/runs` · `GET /p7/runs/{run_id}/stream` | 提交尽调任务与订阅事件 |
| `GET /p7/runs/{run_id}/report` · `GET /p7/runs/{run_id}/replay` | 查看报告与回放 |

</details>

## 常见问题

<details>
<summary><strong>服务已启动，为什么还没就绪？</strong></summary>

先看[存活检查](http://127.0.0.1:8000/healthz)，再看[就绪检查](http://127.0.0.1:8000/readyz)。核对数据库连接、Redis 和 `backend/var/data` 的可用空间，并确认迁移已完成。未配置的模型服务可能显示 `degraded`，本地财务取数无需补填模型密钥。

</details>

<details>
<summary><strong>为什么登录失败，或上传时提示没有权限？</strong></summary>

检查 `backend/.env` 是否指向生成令牌时输出的配置文件，修改后重启后端。手工修改访问清单后，需同步更新 `ingest.product_access_sha256`。完整工作台请使用代理端口 `3002`，进入财报页面时使用产品访问令牌。

</details>

<details>
<summary><strong>PDF 已解析，为什么仍然查不到金额？</strong></summary>

查看「发行主体」和「财务事实」两项状态。若需人工确认，核对原件后继续处理。若已处理完毕，检查提问的年份、报表口径和原表是否披露该科目。快速开始关闭了自动向量化，检索索引未建立时仍可查询已提取的财务事实。

</details>

## 开发与贡献

| 任务 | 命令 |
| --- | --- |
| 查看开发命令 | `python scripts/dev.py` |
| 检查依赖锁、代码风格和类型 | `python scripts/dev.py lock-check` · `python scripts/dev.py lint` · `python scripts/dev.py typecheck` |
| 后端单元测试 | `python scripts/dev.py test` |
| 后端集成测试（需独立测试库） | `python scripts/dev.py integration` |
| 前端检查（在 `frontend/` 下） | `npm run typecheck` · `npm run lint` · `npm test` |

欢迎提交 PR 或通过 [GitHub Issues](https://github.com/dadada829/fintrace/issues) 报告问题。若发现取数或引用偏差，请附上**公开年报链接、报告版本、提问原文、实际结果和预期页码或金额**，方便复现。

[开发路线图](ROADMAP.md) · [实现与验证记录](docs/implementation/README.md) · [前端开发与复验](frontend/README.md)

## 许可证

FinTrace 采用 **AGPL-3.0-only**，见[项目许可声明](backend/pyproject.toml)。
