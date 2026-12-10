# FinTrace

**可回查原文的财报研究与尽调工作台。**

FinTrace 面向研究员、分析师和希望自己核对年报的读者。导入年报后，可以查询合并口径财务数据、追问同比，并从答案打开对应的 PDF 页面或金额单元格。

[本地运行](#本地运行) · [适用范围](#适用范围) · [架构](ARCHITECTURE.md) · [路线图](ROADMAP.md)

## 看一个例子

选中欧普照明的 2024 年报，问「2024 年合并口径营业收入是多少？」再追问「那同比下降了多少？」

本地工作台示例返回营业收入 **7,096,343,305.89 元**，同比下降 **8.96%**。打开回答中的引用，可以查看第 75 页合并利润表的本期和上期金额。 [欧普照明 2024 年度报告原表](https://static.cninfo.com.cn/finalpage/2025-04-29/1223369296.PDF#page=75)

![FinTrace 财报问答界面，左侧显示营业收入，右侧高亮年报原表中的金额](docs/images/fintrace-pdf-citation.png)

## 可以做什么

- **整理年报。** 导入已有 PDF，查看文档处理进度。在配置了获取来源的实例中，也可以按公司和财年查找官方年报。
- **查询和核对财务数据。** 查看金额、币种、期间和合并口径，追问年度同比，点开引用核对原表或披露段落。
- **跟踪尽调。** 在具备权限和运行配置的实例中创建分析任务，查看规则检查、待核实事项和可回溯的报告依据。

取数和财务计算使用可核验的输入和确定性计算。生成式说明同样需要绑定证据。遇到缺失材料、口径冲突或无法定位的原文，系统会说明缺口。

## 本地运行

需要 **Python 3.11+**。使用内置数据库环境需安装 **Docker Compose**。启动浏览器工作台另需 **Node.js 22.12+**。

### 1. 启动后端

```bash
git clone https://github.com/dadada829/fintrace.git
cd fintrace
python -m pip install uv==0.12.21
python scripts/dev.py install
python scripts/dev.py env
mkdir -p backend/var/data
docker compose -f infra/docker-compose.yml up -d --wait
python scripts/dev.py migrate
python scripts/dev.py dev
```

打开 [API 文档](http://127.0.0.1:8000/docs)。另开终端执行 `python scripts/smoke.py`，可以验证本地 API 是否正常响应。

已有 PostgreSQL 和 Redis 时，可在 `backend/.env` 中填写连接配置。PostgreSQL 需要 `pgvector` 和 `pg_jieba`。 [数据库镜像构建说明](infra/postgres/README.md)

### 2. 打开浏览器工作台

后端运行时，另开一个终端，从仓库根目录执行以下命令。

```bash
cd frontend
npm ci
npm run build -- --webpack
npm run start
```

再开一个终端，从仓库根目录启动同源代理。

```bash
python scripts/p7_same_origin_proxy.py --listen 127.0.0.1:3002 --frontend 127.0.0.1:3000 --backend 127.0.0.1:8000
```

打开 [本地工作台](http://127.0.0.1:3002)。使用财报问答、上传和尽调前，请按部署说明配置访问令牌和所需权限。启动服务和检查 API 可以在无模型密钥的环境中完成。启用生成式披露分析或报告正文时，按部署配置登记模型及费用预算。 [前端运行与年报登记说明](frontend/README.md) · [后端配置模板](backend/.env.example)

## 适用范围

项目处于**开发预览**。当前产品主线是 **中国内地 A 股非金融上市公司的中文官方 PDF 年报**，以自然年度、人民币和合并口径为主。扫描页支持 OCR 提取、检索和原页引用。精确金额需要可核验的财务表格单元格。季度和跨市场仍为实验范围。 [产品范围](docs/adr/0081-v1-release-support-profile.md) · [验收协议](docs/evaluation/fintrace-v1-acceptance.md)

`python scripts/dev.py install` 会安装扫描识别依赖。单独配置后端时，可在 `backend` 目录执行 `uv sync --frozen --extra ocr`。OCR 来源会在引用中标明，可打开同版 PDF 核对原页。

## 参与贡献

欢迎通过 [GitHub Issues](https://github.com/dadada829/fintrace/issues) 报告问题或提交 PR。复现取数或引用问题时，附上可公开的原件链接、问题原句、预期金额或页码。

```bash
python scripts/dev.py test
```

开发与评测记录见 [实现索引](docs/implementation/README.md) 和 [架构决策](docs/adr/README.md)。

## 许可证

项目采用 **AGPL-3.0-only**。 [项目许可声明](backend/pyproject.toml)
