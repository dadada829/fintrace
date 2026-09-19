# FinTrace —— TODO

> P0 的审查（R-01 ~ R-08）已全部修复，见 [docs/reviews](./docs/reviews/)。
> 这里只记**还没做**的事，避免"改完就忘"。
> 每条都写清：为什么现在不做 + 什么时候必须做。

## P7 开工前必须处理（否则会变成静默故障）

### 1. `refresh(with_db=True)` 在 DB 抖动时清空已有 overrides

链路：`fetch_active_overrides` 降级返回 `{}` → `apply_overrides({})` → `_effective`
回落到静态配置。启动期无所谓（本来就没有覆盖），但 P7 的自动热重载上线后，
"一次 DB 抖动 = 运行时调参静默回退"，而日志只会显示一次 `config_refreshed`。

**应改为**：读取失败时保留 last known good（而不是把空 dict 当成"没有覆盖"）。
ADR-0007 目前把"读取失败返回空 dict"记为预期行为，需要一并更新。

来源：[2026-09-18 审查 §12](docs/reviews/2026-09-18-p0-code-review.md)。

### 2. 白名单部分键"只在构造期被消费"（改了要重启才生效）

在**不重启**的前提下，`dynamic_config` 的覆盖对下列键无效：

| 键 | 消费时机 | 为什么现在没改 |
|---|---|---|
| `logging.level` / `logging.format` | `setup_logging`，在 `create_app()` 里 | 改它需要先定"日志热切换"的语义（handler 重建 vs level 就地调整） |
| `llm.model` / `llm.timeout_s` | `_init_dependencies`，在 lifespan 里**早于** `manager.refresh()` | 顺手把启动顺序改成"先 refresh 再建依赖"即可，但那要求先决定热重载语义 |
| `health.*` / `storage.min_free_mb` | 注册表在 refresh 之后才建 | 无此问题，反例对照 |
| `http.request_timeout_s` | **每请求现读**（已修） | 无此问题，可作参考实现 |

**应做**：为每个可覆盖键明确一种策略 —— **每请求现读** 或 **订阅 reload hook**
（`ConfigManager.register_reload_hook` 已有入口），并让 `/api/v1/meta/config`
能报出每个键的生效方式。否则"白名单"这条承诺仍然只对部分键成立。

来源：[ADR-0013 的"已知的同类问题"](docs/adr/0013-request-timeout-middleware.md)。

## P4 开工前

### 3. SSE / 长连接端点必须加进 `http.request_timeout_skip_paths`

超时中间件默认对**所有**未被豁免的路径生效，而 SSE 的"慢"是正常的。
忘了加的表现是"前端收到前几条事件后就没有后续了"——很难第一时间联想到超时。

落地 P4 的 `/api/v1/runs/{id}/events` 之类接口时，**同时**在 `config.yaml` 补上
（前缀匹配，`/api/v1/runs` 即可覆盖其下全部子路径）。

### 4. 预算追踪的 token 字段命名必须用复数

脱敏层的键名规则刻意保持 fail-closed：单数 `token` 敏感，复数 `tokens` 不敏感。
所以预算维度字段请用 `prompt_tokens` / `completion_tokens` / `reasoning_tokens`；
写成 `token_count` / `token_budget` 会被整值替换成 `[REDACTED]`，预算耗尽时无法归因。

来源：R-01（见 [修复记录](docs/reviews/2026-09-18-p0-review-fixes.md)）。

## P3 开工前

### 5. `pg_jieba` 在本地 / CI 上不存在

ROADMAP 决定"优先用 PG 侧分词"，但本地镜像是 `pgvector/pgvector:pg16`，
`infra/postgres/init/00-extensions.sql` 只创建 `vector` + `pg_trgm` ——
**`pg_jieba` 只在目标服务器存在**，主路径在本地验证不了。

**二选一**：补一个带 `pg_jieba` 的镜像；或把"应用层 jieba"从回退方案升为默认、
`pg_jieba` 降为可选优化。

来源：[2026-09-18 审查 §12](docs/reviews/2026-09-18-p0-code-review.md)。

## P1 期间（表格抽取相关的已知缺口）

### 5.1 A 股 / 港股年报样本复测锚点词表

P1 前置验证（[ADR-0014](docs/adr/0014-structured-table-extraction-first.md)）的
5 份样本**全部是 SEC 申报**（10-K / 20-F），锚点词表（`total assets` / `net income` …）
是从这些样本生长出来的。**A 股年报不在覆盖范围内**，而它的差异恰恰最大：

- 三栏式资产负债表（左侧资产、右侧负债+权益）—— 列语义与美股不同
- 单位行与币种（`单位：人民币千元` / `元`）
- 科目用语（`营业收入` / `归属于母公司股东的净利润` / `经营活动产生的现金流量净额`）
- 排版上更多"无边框 + 靠对齐"的表，回退路径的占比更高

**应做**：P1 落地后取 2~3 份 A 股年报（沪市 + 深市各一，含一份银行/保险）跑同一套探针，
补齐锚点词表与单位识别规则，并把实测数字补进 ADR-0014 的验证小节。
**在此之前，不要声称"A 股年报也能同等质量地抽取"。**

### 5.2 跨页表格的实测仍缺

验证里 `spans_pages` / `source_pages` 两个字段的**行为**没有被实测确认
（样本里跨页的三大表存在，但我只验证了单页内的矩阵还原）。
P1 实现跨页合并时，必须先跑"跨页表 → 合并后行数与数值是否连续"的专项验证，
再定合并算法（表头指纹 + 列数一致 + 页码连续这个组合是**未验证的假设**）。

## 质量门范围（不是缺陷，是明确的边界）

### 6. `scripts/` 与 `migrations/` 不在 mypy 范围内

两者已在 ruff 范围内，但类型检查只覆盖 `app` + `tests`（写在
[README 质量门](./README.md) 与 `backend/pyproject.toml`）。
纳入需要先给 `scripts/` 的 CLI 代码补注解，属独立任务。
**在此之前，不要声称"全部代码都做了类型检查"。**

### 7. 覆盖率数字由命令产生，不要写死

README 的质量门表记的是实测值。每次复核请重跑：

```bash
cd backend
.venv/Scripts/python.exe -m pytest --cov=app --cov-report=term   # 看 TOTAL 行
.venv/Scripts/python.exe -m pytest --collect-only -q              # 用例数
```

上一版 README 停在 `178 passed / 84%` 而实测已是 `208 / 89%` ——
数字漂移本身不伤人，但它让"我验证过"变得不可信（这也是 R-07 的由来）。
