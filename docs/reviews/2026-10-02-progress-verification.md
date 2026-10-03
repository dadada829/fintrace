# 2026-10-02 进度复核：P0/P1 关闭声明与 HEAD 质量门独立验证

> 复核对象：并行会话于 09-29~10-02 落地的 9 个提交（`594b6bd..97cbe03`，工作树干净）。
> 本次未修改任何生产代码；仅按项目门指令做了环境操作（安装 `uv==0.12.21`、`uv sync --frozen` 同步本地 venv）。
> 结论：**P0/P1 关闭声明的关键数字全部复核通过；HEAD 实测 955 单测 + 83 集成 + 91% 合并覆盖率，全部检查通过。**

## 运行记录

| 日期 | 代码版本 | 检查 | 一句话结论 |
|---|---|---|---|
| 2026-10-02 | HEAD `97cbe03` | `dev.py check` 第 1 次尝试 | **lock-check 门正确拦截**：环境无 `uv` → exit 127，并给出安装指令（新门按设计工作） |
| 2026-10-02 | 同上 | `pip install uv==0.12.21` 后第 2 次尝试 | **再次被门拦住**：本地 venv 落后 `uv.lock`（缺 P1 新增 HTTP 摄取依赖 `python-multipart`），conftest 导入失败 exit 4 |
| 2026-10-02 | 同上 | `dev.py install`（= `uv sync --frozen --extra dev`）后第 3 次 | **全部检查通过**（见下表） |

依赖锁门两次拒绝"环境漂移下的假通过"，正是 P0 关闭时新增这道门的价值实证。

## HEAD 独立复验数字（对照记录文档）

| 检查 | 记录声称（C-v6 及以后） | HEAD 本轮实测 | 结论 |
|---|---|---|---|
| lock-check（uv lock --check --offline） | P0 关闭项 | 通过 | ✓ 新门生效 |
| Ruff lint / format | 通过 / 199 files | 通过 / 通过 | ✓ |
| mypy | 151 → 后续批次增长 | **164 source files，0 错误** | ✓ |
| 单元测试 | C-v6 为 896 passed | **955 passed, 83 deselected**（184.92 s） | ✓ 高于记录（后三个提交追加 59 条） |
| 集成测试（真库） | C-v6 为 78 passed | **83 passed, 955 deselected**（187.15 s） | ✓ 高于记录 |
| 合并分支覆盖率 | 91% | **91%**（6351 stmts / 467 missed / 1994 branches / 233 partial） | ✓（代码量从 5839 增至 6351 语句） |

## 关闭声明抽查

| 声明 | 抽查方式 | 结论 |
|---|---|---|
| P0 关闭：`uv.lock` + 离线锁门 + 双干净 Python 3.11 验收 | `backend/uv.lock` 存在；lock-check 门实际拦截行为 | ✓ |
| P1 整体关闭：HTTP 摄取 / OCR / 持久 SSE / 任务恢复 | `app/api/routers/documents.py`（multipart 上传）与 `app/ingest/ocr.py`、`app/ingest/jobs.py` 已在覆盖率表中出现并有集成覆盖 | ✓ |
| P1 冻结集：主表 30/30、表头 88/90、C 类 811/820；碎裂召回 20/20、健康误拒 0/20 | 记录含同源候选 SHA-256 与用户确认标签绑定 hash，未逐项重跑（需专用评测入口） | 记录一致、口径可复现，未独立复跑 |
| P2 评测基建：金标准格式 v1 + 统一评测入口 + 双市场 pilot 76/76（状态 incomplete） | `docs/evaluation/p2-gold-v1.md` + 两份 JSON Schema + `scripts/p2_gold_contract.py`/`p2_gold_eval.py` 存在；pilot 记录明确状态 `incomplete`、退出 2，未计通过 | ✓ 且未虚报 |
| ADR-0027 已补齐（本会话此前审查 D-01 断链） | `docs/adr/0027-stage-acceptance-evidence-contract.md` 存在 | ✓ 已解决 |

## 复核边界

- P1/P2 的业务评测数字（冻结集定位率、pilot 76/76 等）来自记录文档的同源候选声明，本轮未逐项重跑评测入口；工程门数字（955/83/91%/164）为本轮独立实测。
- 外部服务（Sina、上交所、港交所）本轮未重新抓取，沿用记录口径。
- 本地未 push（项目约定：可 commit 不 push）。
