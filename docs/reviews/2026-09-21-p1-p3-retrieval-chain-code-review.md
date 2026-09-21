# 检索链路 + 工程门 代码审查记录（2026-09-21）

- **范围**：当前阶段的全部生产代码 —— 重点是新落地的检索链路（`app/embed/`、`app/rerank/`、`app/chunking/`、`app/ingest/store.py`、`app/config/` 的 `embedding`/`rerank` 段），
  以及围着它们转的工程门与文档（`scripts/run_ingest.py`、`scripts/dev.py`、`Makefile`、`README.md`、
  `.pre-commit-config.yaml`）。对应 ADR-0017 / ADR-0018 / ADR-0019 / ADR-0020。
- **方法**：① 质量门**重跑**（不复述 README；数字全部来自本机命令）；
  ② 逐文件精读新增与最近落地模块；③ 在**真实开发库**上跑只读探针
  （6 份真实年报 / 11,586 切片 / 11,723 版面块 / pgvector 0.8.6，`EXPLAIN (ANALYZE, BUFFERS)`）；
  ④ 两次真实云端 rerank 调用（`scripts/run_ingest.py --stage verify --rerank`）。
- **结论**：**未发现架构级问题**。共 10 项：3 高 / 4 中 / 3 低。
  最要紧的不是某段逻辑写错，而是两类**"看起来在、实际没生效"**：
  工程门里有两道在空转（`ruff format` 门不存在、pre-commit 钩子从未安装），
  以及候选集契约**取不满**（同一份文档换个查询就从 50 条掉到 38 条，且告警只报警不补救）。
- **本次代码改动：为零**。探针脚本全部写在 `backend/var/`（不受 Git 跟踪），未改 `app/`、未改测试、
  未改配置、未往库里写任何一行数据（两次 `--stage verify` 是只读的）。
- **关联**：[ADR-0019](../adr/0019-embedding-via-cloud-api.md)（向量化）、[ADR-0020](../adr/0020-rerank-via-cloud-api.md)（重排 + ef_search 契约）、
  [2026-09-20 向量化链路验证](./2026-09-20-p1-embedding-chain-validation.md)、[2026-09-20 reranker A/B](./2026-09-20-p3-reranker-ab.md)。
- **编号说明**：续用全局序列 `R-`（`R-01~R-08` = P0 审查已关闭、`F-01~F-08` = P1 修复项），
  编号在本文件内唯一；后续修复记录请沿用同一套编号。

---

## 0. 总评

这个阶段的代码有两个很难得的特征：

1. **新增模块把"失败语义"写成了文档的一部分**：`app/rerank/client.py` 明确区分"契约错误（条数/index/NaN）不重试"与
   "网络错误可重试"，并在 docstring 里写清"重排不负责候选集"；`app/embed/store.py` 把后过滤的机制代价
   （`hnsw.ef_search` 决定探索宽度）写进了函数契约。这类注释是**故障记忆**，不是装饰。
2. **实测驱动的取舍留下了可追溯的痕迹**：`vector_ok`/`sim`/候选集缺额这些量在 `run_ingest.py` 的验收输出里
   都是显式打印的，而不是"打个 OK"。

但这一轮审查发现的问题**几乎全部落在"门"和"契约"上，而不是"算法"上**：

- **门的问题**：README 的质量门表写着"Lint + 格式 … 通过"，而 `ruff format --check` 实测 **20/108 个文件需要重排**；
  `.pre-commit-config.yaml` 里配了 `detect-private-key` / `ruff-format` / 快速测试三道钩子，而 `.git/hooks/pre-commit`
  **根本不存在**。也就是说：**这个仓库最引以为傲的两类防线（"格式收敛"与"提交前拦密钥"）当前都在空转**。
  这与 ROADMAP §9 的"失灵的检查比没有检查更危险"是同一个病，只是这次不是判据写窄了，而是**根本没接上**。
- **契约的问题**：`nearest_chunks` 的自动 `ef_search = max(2 * limit, 100)` 在 `limit=50` 时实测只能取到
  **38 条（24% 缺额）**，换一个查询（同一份文档）又取满 50 条 —— 缺额是**查询相关**的，也就是间歇性的、静默的。
  告警确实会响（这点做得对），但"响"只是把问题变得可观测，**不等于候选集取满了**。
  实测给出的真正修法是 pgvector 0.8 的 `hnsw.iterative_scan`（同参数下 50/50 取满），而本项目的库已经是 0.8.6。

一句话：**逻辑层的质量高于工程门的质量，而这次"咬人"的位置在后者。**

---

## 1. 问题清单

| # | 问题 | 类别 | 优先级 | 何时会咬人 | 详述 |
|---|---|---|---|---|---|
| R-11 | 候选集契约取不满：自动 `ef_search` 在 `limit=50` 时实测只返 38 条，且缺额与查询相关 | 正确性（检索） | **高** | P3 检索接口上线即（rerank 输入少 12 条且可能含答案片） | §2 |
| R-12 | **格式门不存在**：`ruff format --check` 20/108 文件不通过，README 却写"Lint + 格式 通过" | 工程门 | **高** | 现在（任何"我验证过了"的结论） | §3 |
| R-13 | **pre-commit 钩子未安装**：`detect-private-key` / `ruff-format` / 快速测试三道钩子全在空转 | 工程门 / 安全 | **高** | 现在（下一次把密钥写进受跟踪文件时） | §4 |
| R-14 | `run_ingest.py --rerank` 的 PASS/SUSPECT 判定用的是**向量相似度**，不是它刚打印出来的 rerank 分数 | 可观测性（验收口径） | **中** | P3 验收 / 后续把该脚本接进 CI 时 | §5 |
| R-15 | `chunks.block_id` 恒为 NULL，text 片的块跨度（first/last_block）在落库时被丢弃 | 数据模型 | **中** | P3/P4 做 small-to-big 时（库里没有块范围可用） | §6 |
| R-16 | 待办切片挑选是 O(N)/次的全表 anti-join + Sort（实测 62 ms/次@11.6k 行） | 性能 | **中** | 切片量上六位数、正式向量化任务落地后 | §7 |
| R-17 | 文档漂移三处：README 进度/结构/健康表停在 P0；ROADMAP 与 ARCHITECTURE 仍写被淘汰的 rerank 模型 | 文档一致性 | **中** | 现在（对外口径与决策分叉） | §8 |
| R-18 | rerank 是唯一"既无 health 检查、也无显式验证脚本"的模型通道（llm/embedding 都有） | 可运维性 | **低** | 配错 rerank key/模型名时（要等 P3 接口上线才发现） | §9 |
| R-19 | `rerank.*` 不在动态覆盖白名单里，而 `embedding.*` 有 5 个键 —— 两个并列模型通道不对称 | 配置一致性 | **低** | P3 调 rerank 模型/候选规模时（只能改文件重启） | §10 |
| R-20 | `check_embedding.py` 在控制台回显 key 片段，与 `/meta/config`"只报状态不回显值"的约定相反 | 安全（低） | **低** | 输出被重定向进 `var/*.txt` 或贴进求助信息时 | §11 |

> 读法：**R-11 / R-12 / R-13 是"必须现在处理"**（前两条影响 P3 的检索质量与验收口径，
> R-12/R-13 影响所有后续判断的可信度）。R-14 ~ R-17 是"P3 开工前处理"，
> R-18 ~ R-20 是"顺手做掉、不做也不会立刻出事"，但别把它们当成"不用做"（R-19 已有明确的裁决点）。

---

## 1.5 复现基线：质量门重跑（2026-09-21，本机 venv）

按 [TODO §7](../../TODO.md) 的要求，数字**重新跑出来**而不是复述 README：

```bash
cd backend
.venv/Scripts/python.exe -m pytest -q                                    # → 470 passed
.venv/Scripts/python.exe -m pytest -q --cov=app --cov-report=term       # → TOTAL 3331 stmts / 312 missed / 91%
.venv/Scripts/python.exe -m mypy                                         # → Success: no issues found in 96 source files
.venv/Scripts/python.exe -m ruff check app tests migrations ../scripts   # → All checks passed!
.venv/Scripts/python.exe -m ruff format --check app tests migrations ../scripts
                                     # → 20 files would be reformatted, 88 files already formatted   ← 见 R-12
```

集成测试（`-m integration`，需要真实 PostgreSQL）：**26 个用例全绿**（输出以点串记录，无 F/E）。

环境与数据规模（探针取自开发库，全程只读）：

| 项 | 值 | 来源 |
|---|---|---|
| Python | 3.13.12（覆盖率表头 `platform win32, python 3.13.12-final-0`） | `pytest --cov` |
| PostgreSQL | 16.15 (Debian 16.15-1.pgdg13+2) | `SELECT version()` |
| pgvector | **0.8.6** | `SELECT extversion FROM pg_extension` |
| 库内规模 | 6 份申报 / **11,586 切片**（row 6,471 · text 4,280 · intro 835）/ 11,586 向量 / 11,723 版面块 | 探针 v5、v6 |
| HNSW 索引体积 | 121 MB（`ix_chunk_embeddings_embedding_hnsw`） | 探针 v1 |

> **覆盖率 91% 的正确读法**（别当成"检索链路被测住了"）：`app/embed/store.py` **75%**、
> `app/ingest/store.py` 56%、`app/rerank/client.py` 86% —— 缺的行恰好是**只有连真库才会走的 SQL 路径**
> （`select_pending_chunks` 74-92、`upsert_embeddings` 125-137、`delete_embeddings` 148-155、
> `nearest_chunks` 的 model/doc 过滤行）。它们由默认不跑的集成测试覆盖（这是刻意的边界，见 §12 第 5 条）。


---

## 2. R-11 候选集契约取不满：同一份文档，换个查询就从 50 条掉到 38 条

**现象**：`nearest_chunks(..., limit=50, doc_id=...)` 不传 `ef_search` 时用自动值 `max(2*limit, 100) = 100`，
但**实返条数取决于查询**：有的查询取满，有的查询缺 24%。缺额只产生一条 WARNING，调用方拿到的仍是"一个能用的列表"。

**实测证据 1（真实链路，两次只读运行，只改问题）**

```bash
cd backend
.venv/Scripts/python.exe ../scripts/run_ingest.py --stage verify --sample gs-10k \
  --query "What were Goldman Sachs' total net revenues in 2024?" --rerank
```

```text
本文档候选集：请求 top-50，实返 38 条（有缺额！见 WARNING 日志）
nearest_chunks_candidate_shortfall        ← WARNING 确实响了
二段检索（rerank，Qwen/Qwen3-Reranker-8B）top-8：
  1. score=0.9990  [gs-10k.htm row]  报表附注表。$ in millions Revenues Dividends from subsidiaries ...
  向量 top-1 [gs-10k.htm text] vs rerank top-1 [gs-10k.htm row]：不同（向量第 30 条被提到第 1）
```

```bash
.venv/Scripts/python.exe ../scripts/run_ingest.py --stage verify --sample gs-10k \
  --query "What were Goldman Sachs' total assets at the end of fiscal year 2025?" --rerank
```

```text
本文档候选集：请求 top-50，实返 50 条      ← 同一份文档（5,092 切片），只换了查询，就取满了
  1. score=0.9995  [gs-10k.htm row]  资产负债表。$ in millions Assets ... Total assets：2025 为 550659
```

**实测证据 2（探针：同一查询向量、同一条 SQL，只改 `ef_search`）**

用 `total net revenues` 那次的真实查询向量，对 `gs-10k` 跑与 `nearest_chunks` 同形的 SQL：

| `ef_search` | 实返 / 请求 50 | 说明 |
|---:|---:|---|
| 40 | 29 | PG 默认（不设值时的行为） |
| **100** | **38** | **当前代码的自动值 `max(2*limit, 100)`** |
| 200 | 50 | A/B 记录里的建议值 |
| 1000 | 50 | PG 上限（`EF_SEARCH_MAX`） |

换一个"任意向量"重跑同一构造得到 9 / 19 / 42 / 50 —— 单调关系相同、绝对数不同：
**缺额由查询与图结构共同决定，靠"倍数"估不出安全值**。

**实测证据 3（机制修法：`hnsw.iterative_scan`，pgvector 0.8.0+）**

```sql
SET LOCAL hnsw.ef_search = 40;              -- 甚至可以用默认值
SET LOCAL hnsw.iterative_scan = relaxed_order;
-- 同一条 SQL，LIMIT 50 → 实返 50/50（strict_order 同样 50/50）
```

开发库 `extversion = 0.8.6`，实测可用。

**影响**

- ADR-0020 §4 把"缺额告警"当作**唯一的保证**。这条防线是对的（两次运行中它都响了），
  但它的语义只是"**候选集可能没取够**"—— P3 的 rerank 上游若把 38 条当候选集照排，
  答案片可能正在缺的那 12 条里，而输出看起来完全正常（重排分数 0.99+）。
- 缺口大小与查询相关 ⇒ **间歇性**。同一份文档今天正常、换个问题就缺额，
  在评测里表现为"某些问题的 Recall 莫名偏低"，排查方向极易被带到切片刻法或模型质量上。

**建议改法**

1. **主推机制修法**：`nearest_chunks` 除 `ef_search` 外再显式 `SET LOCAL hnsw.iterative_scan`。
   - 该函数是"候选集生成器"（下游还有 rerank / RRF），默认用 `relaxed_order`；
     但**必须给调用方留开关**：向量序若直接作为最终排名（P3 的 `vector.py` 通道），要用 `strict_order`
     —— `relaxed_order` 只保证"尽量按距离序返回"，可能把更近的行挤到 LIMIT 之外。
   - 数据库不支持（<0.8）时要有降级：打一次 WARNING 后回落到当前行为，不能让"扩展版本不符"变成一句数据库语法错误。
2. **保留缺额告警**作为兜底 —— 它现在的字段（requested / returned / ef_search / doc_id / model）刚好够定位，别删。
3. 若暂不做 iterative scan，就把启发式改成 `max(8 * limit, 200)`（`limit=50` 时实测能取满），
   但要在 docstring 里写清**这不是契约**（证据 2 的第二组数字就是反例）。

**回归测试建议**

- 集成测试 `TestCandidateSetContract` 补一条"**自动参数下实返 == LIMIT**"。
  现在只断言 `tiny < auto <= generous`（单调关系），允许自动值缺额通过；改成机制修法后它可以变成硬断言。
- 单测 `TestNearestCandidateContract` 补断言：发出的语句里出现 `hnsw.iterative_scan`，
  且 `relaxed_order` / `strict_order` 由入参决定；再加"数据库不支持该 GUC 时降级"的用例。


---

## 3. R-12 格式门不存在：20/108 文件不通过 `ruff format --check`，而 README 写着"Lint + 格式 通过"

**现象**：README 质量门表第一行是 `Lint + 格式 | Ruff（含 S 安全规则、ASYNC 异步规则）| 通过（范围 app + tests + migrations + scripts）`。
实际执行的两条命令给出的是**两个不同结论**：

```bash
cd backend
.venv/Scripts/python.exe -m ruff check app tests migrations ../scripts
```

```text
All checks passed!
```

```bash
.venv/Scripts/python.exe -m ruff format --check app tests migrations ../scripts
```

```text
20 files would be reformatted, 88 files already formatted
```

**20 个文件清单**（全部落在 P1 及其后落地的模块，`app/rerank/client.py` 是新的、反而干净）：

```text
app/chunking/tables.py            app/ingest/header.py            tests/test_chunking_tables.py
app/chunking/text.py              app/ingest/layout.py            tests/test_embedding_client.py
app/db/models/chunk_embeddings.py app/ingest/models.py            tests/test_embedding_store_integration.py
app/embed/client.py               app/ingest/parser.py            tests/test_ingest_layout.py
app/embed/store.py                app/ingest/pdf_tables.py        tests/test_ingest_parser.py
                                  app/ingest/store.py             tests/test_ingest_store_integration.py
                                  scripts/check_embedding.py
                                  scripts/p1_chunk_eval.py
                                  scripts/run_ingest.py
```

典型形态都是"人眼看不出、工具能看出"的那类：函数之间少一个空行（`app/embed/store.py:94`、
`app/db/models/chunk_embeddings.py:83`）、注释前多一个空格（`app/chunking/tables.py:62`、`app/chunking/text.py:49`）、
超长表达式本该折行（`scripts/p1_chunk_eval.py`）。

**影响**

- README 是**唯一对外口径**（R-07 已把这个道理写进文档）。把"格式"并进"Lint"一行并标"通过"，
  等于对外宣称了一件没验证过的结论 —— 与 R-07 的"178/84% vs 208/89%"是同一种病，只是这次的差异是"做没做"而不是"数字变了"。
- 漂移会持续累积：`make fmt` 一旦被人执行，会一次性产生 20 个文件的机械 diff，
  混在真实改动里让 review 成本上升；混进业务 commit 更是灾难。
- 更深一层：**没有任何一条 CI/钩子会拦住它**（见 R-13）。

**建议改法**

1. 先单独跑一次格式化，**独立成一个 commit**（纯机械改动，不夹带逻辑）：

   ```bash
   cd backend
   .venv/Scripts/python.exe -m ruff format app tests migrations ../scripts
   ```

2. 把格式检查并进门里：`make lint`（与 `scripts/dev.py lint`）追加 `ruff format --check …`，
   或至少在 `make check` 里加上。当前 `Makefile` 的 `lint` 只跑 `ruff check`，`fmt` 会**直接改文件**
   —— 门里只有"全绿"和"改你文件"两种结果，缺了"检查但不动手"的中间态。
3. README 那行要么拆成两行（lint / format 各自的真实结论），要么明确写"Lint 不含格式检查"。
4. `.pre-commit-config.yaml` 的 `ruff-format` 钩子 `files: ^backend/(app|tests)/` 覆盖不到
   `backend/scripts`、`backend/migrations` 与仓库根的 `scripts/` —— 但 `make lint` 的范围**包含**它们。
   两处范围不一致时，钩子"看起来在守格式"、实际只守了一半（同一约定两个执行者，见 ROADMAP §9 的教训）。

**回归测试建议**

- 门本身就是命令，不需要测试；但要在 README 的质量门表里给出**命令与占比**（"108 文件中 0 个需要重排"），
  这样下次复核还是"跑命令对数字"，而不是"看结论行"。

---

## 4. R-13 提交钩子从未安装：`detect-private-key` / `ruff-format` / 快速测试三道钩子全在空转

**现象**：`.pre-commit-config.yaml` 配了三组钩子（含安全相关的 `detect-private-key`），
但仓库里 **`.git/hooks/pre-commit` 不存在**：

```bash
dir /b .git/hooks
```

```text
applypatch-msg.sample      pre-commit.sample          pre-rebase.sample
commit-msg.sample          pre-merge-commit.sample    pre-receive.sample
post-update.sample         pre-push.sample            prepare-commit-msg.sample
fsmonitor-watchman.sample  pre-applypatch.sample      sendemail-validate.sample
                           pre-merge-commit.sample    update.sample
```

（只有 `*.sample`；`git config --get core.hooksPath` 为空 ⇒ 没有被指向别处。）

**影响**

- README 的安全设计表里有一行：`detect-private-key 提交钩子 | 密钥被推到远端（历史永久留存）`。
  钩子没装 ⇒ 这行承诺是**空的**。而 ROADMAP §9 记录的真实事故（2026-09-17，真实 API key 曾被写进受跟踪的
  `tests/test_secrets.py`）说明这不是理论风险 —— 那次的救命稻草是"防线测试自己扫了出来"，属于运气好。
- 同一份配置里的 `ruff-format` 与 `backend-pytest-fast` 也是空转：**R-12 的 20 个文件正是它没跑的直接后果**。
- 钩子还有个天然弱点：`git commit --no-verify` 可绕过（所以它只能算第一道，不能算唯一一道），
  但"未安装"比"可绕过"更彻底 —— 后者至少拦住了顺手提交。

**建议改法**

1. 安装（已有现成任务，不需要新代码）：

   ```bash
   python scripts/dev.py precommit     # = pre-commit install
   ```

2. README 那行从"已配置"改成"**已安装**（含 detect-private-key + ruff + ruff-format + 快速测试）"，
   并附验证命令（`dir .git/hooks/pre-commit` 或 `pre-commit --version`），否则下次还会分叉。
3. CI（P7 之前至少给个手动任务）补一道**不可绕过**的扫描：`pre-commit run --all-files`
   与 `tests/test_secrets.py` 都要在服务端跑一次 —— 本地钩子的价值是"省钱"，服务端的价值才是"兜底"。
4. 顺手确认钩子的**范围**与 `make lint` 对齐（见 R-12 第 4 条）。

**回归测试建议**

- 无法自动化（属环境状态）；建议在 README 的"质量门"表里加一行"提交前钩子：已安装（验证命令：…）"，
  与数值行一样按"重跑命令"口径维护。


---

## 5. R-14 `--rerank` 的通过/可疑判定用的不是它刚打印出来的那个分数

**现象**：`stage_verify` 打印完重排结果后，判定仍基于**向量**相似度：

```python
# scripts/run_ingest.py:282-289（当前实现）
gate = [scoped[items[0].index]]          # 取重排后的 top-1
top = gate[0]
ok = top.similarity >= 0.5               # ← 量的是向量余弦相似度
print(f"  顶部相似度 {top.similarity:.4f}（阈值 0.5）→ {'PASS' if ok else 'SUSPECT'}")
return 0 if ok else 1
```

**实测证据（两次真实运行，同一次运行里打印了两个不同尺度的数字）**

| 运行 | 重排 top-1 的 `score`（rerank） | 判定用的"顶部相似度"（向量） | 判定 |
|---|---:|---:|---|
| gs-10k / total net revenues | 0.9990 | **0.5362** | PASS（退出码 0） |
| gs-10k / total assets | 0.9995 | **0.5524** | PASS（退出码 0） |

两个数字相差近一倍：**重排把向量第 30 条 / 第 27 条提到第 1，是这条链路的卖点；
而判定用的量对这次提升完全不敏感**（它只是那一行的向量相似度）。

**为什么这是风险而不是"没事"**：[2026-09-20 向量化链路验证](./2026-09-20-p1-embedding-chain-validation.md) §6 的表里，
5 份样本的答案行片向量相似度是 0.4679 (GS) / 0.5042 (JD) / 0.5112 (NVDA) / 0.5609 (AMZN) / 0.5838 (KO)。
**其中 GS 那条低于 0.5**。而 ADR-0020 §5 的实测证明"答案片被重排提到第 1"是常态（nvda：向量第 59 → 第 1，score 0.9992）。
两者合起来：只要 P3 的混合检索把答案片带进候选集（R-11 的 iterative_scan 就更容易做到），
脚本就会在**重排成功**的情况下打印 SUSPECT 并返回退出码 1。
本次两个案例没触发（被提升的那两行 sim 都 ≥ 0.5），所以这是**口径问题，不是已发生的误报** —— 但它是一条"只等条件凑齐就出错"的判定。

**建议改法**

1. 两个口径分两行打印，并明确哪一个是判据：

   ```text
   向量相似度（参考，向量通道口径）：0.5362
   rerank 分数（判定，阈值 0.9）：0.9990 → PASS
   ```

2. 重排路径的判据改用 `items[0].score`（rerank 是 cross-encoder 的绝对相关性打分，0.9 是 A/B 记录里
   "答案片排第 1"时的典型值 0.9990~0.9995；阈值需在 P3 的评测里定，别照抄）。
3. 顺手把判定抽成纯函数（`verdict(vector_sim, rerank_score, reranked) -> bool`），
   这样"重排后不看向量相似度"这件事可以被单测钉死。
4. **附带一处同源问题**：`scoped_limit = min(rerank_candidates, rerank_client.max_documents)` 会**静默钳制**
   用户传的 `--rerank-candidates`（传 200 实际用 100，只在打印里体现为"请求 top-100"），
   而同一函数的 docstring 写的是"超出报错不截断——截断会静默丢掉候选片"。
   要么按 docstring 报错，要么至少打一行"参数被钳制到 max_documents"的提示。

**回归测试建议**

- 新增 `tests/test_run_ingest_verify.py`（或把判定逻辑移进 `app/` 后加单测）：
  ①"有 rerank 分数时，判定只依赖 rerank 分数"（构造 `vector_sim=0.40, rerank_score=0.99` → PASS）；
  ②"无重排时仍按向量相似度判定"（保持现有语义）。
- `--rerank-candidates` 钳制：断言出现提示或抛错（取决于上面第 4 条选哪条路）。

---


---

## 6. R-15 `chunks.block_id` 恒为 NULL：text 片的块跨度信息在落库时被丢掉

**现象**：`app/chunking/text.py` 明确产出 `first_block` / `last_block`，docstring 写明用途：

> `first_block` / `last_block` 是本片覆盖的版面块 `order_index` 范围，供后续"小块检索、大块喂模型"（small-to-big）的扩展使用。

但 `app/ingest/store.py` 的 text 片分支写的是 `"block_id": None`，注释是
"跨多块的文本片 v1 不落块引用，first/last 信息留在 chunking 层" —— 而"留在 chunking 层"= **落库后就没了**（函数返回即释放）。

**实测证据（开发库，只读）**

```bash
SELECT count(*) FROM chunks WHERE block_id IS NOT NULL;        -- → 0
SELECT count(*) FROM blocks;                                    -- → 11,723
```

```text
全库切片 11,586：row 6,471 · text 4,280 · intro 835
（text 片也有 table_id IS NULL 的 4,280 条，符合设计）
```

**影响**

- P3/P4 想做"小块检索、大块喂模型"（或用相邻块做上下文扩展）时，库里**没有块范围**可查，
  只能重跑解析 —— 而 `chunks` 恰恰被定义为"可重建层"，重跑一次的成本不低（JPMorgan 级样本要分钟级）。
- 更隐蔽的一点：`chunks.block_id` 是一个**受 FK 约束、恒为 NULL 的列**，
  它的注释写着"text 片所属版面块（text 片预留）；当前恒 NULL"。后来者读到列名与注释，
  很可能先写一版依赖它的检索逻辑，再发现查出来永远是空。这与 TODO 里反复出现的
  "看起来有、其实没有"（如 `tables.unit`）是同一类陷阱。

**建议改法（二选一，但必须落一个）**

1. **让数据落下来**：给 `chunks` 加 `min_block_order` / `max_block_order` 两个整数列
   （而不是只给单个 `block_id` —— 一个 text 片本来就跨多块），text 片写入这两个值；
   加一次迁移即可（chunks 可重建，改列成本低）。这样 P3 的 small-to-big 与"相邻块扩展"才有材料。
2. **明确不做**：把 `block_id` 从模型与迁移里删掉（或至少在注释里写死"检索侧不得依赖"），
   并在 ADR-0017/0018 里记一句"文本片暂不做块级回溯，理由是 ……"。
   比"留一个恒 NULL 的列 + 一句'预留'"更不容易误导。

**回归测试建议**

- 现状钉住（无论选哪条路）：`tests/test_ingest_store.py` 的 `build_chunk_rows` 用例补断言 ——
  当前 text 片行满足 `block_id is None`；选择方案 1 后改成断言跨度字段等于 chunking 层给定的 `first_block/last_block`。
- 迁移层面：`alembic check` 必须零漂移（项目已有该约定）。

---

## 7. R-16 待办切片挑选是 O(N)/次的全表 anti-join（正式向量化任务前处理）

**现象**：`select_pending_chunks` 每次调用都做一次
`chunks LEFT JOIN chunk_embeddings ... WHERE chunk_embeddings.chunk_id IS NULL ORDER BY created_at, chunk_id LIMIT 32`。
调用方（`run_ingest.py` 的 embed 阶段，未来的正式向量化任务）**每批都要调一次**。

**实测证据（开发库 11,586 切片，`EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)`）**

```text
Limit  (actual time=62.099..62.103 rows=0 loops=1)
  -> Sort  (Sort Key: c.created_at, c.chunk_id; quicksort  Memory: 25kB)
        -> Hash Anti Join
              Hash Cond: (c.chunk_id = e.chunk_id)
              -> Seq Scan on chunks c      (actual rows=11586, 44.650 ms)   ← 全表扫
              -> Hash  (actual rows=11586) -> Seq Scan on chunk_embeddings e
Planning Time: 6.694 ms
Execution Time: 62.183 ms          ← 每次调用 ~62 ms，且与"还剩多少待办"无关
```

**影响**

- **当前规模下不痛**：5,092 条切片 / `batch_size=32` ≈ 160 次调用 ≈ 10 s
  （该次向量化总耗时 734.6 s，占 1.4%）。所以这不是"现在必须改"的缺陷。
- **上量后是纯浪费**：模块 docstring 自己写的规模是"切片数可到六位数"。
  100k 切片 / 32 ≈ 3,125 次调用 × 每次全表扫 + 排序（计划不随"已完成数量"变便宜）→ **分钟到十分钟级**的
  纯数据库开销，且发生在"按量计费任务"的关键路径上（每次失败重跑都再付一次）。

**建议改法（按成本从低到高）**

1. **最少改动**：给 `chunks(created_at, chunk_id)` 建索引 —— 让 `ORDER BY` 走索引、消掉 Sort
   （Hash Anti Join 仍在，但省掉 25kB quicksort 与 44 ms 顺序扫的部分代价较小）。
2. **推荐**：给 `select_pending_chunks` 加 **keyset 游标**参数
   （`after: tuple[datetime, uuid.UUID] | None`，条件 `(created_at, chunk_id) > (:ts, :id)`）。
   函数现在的排序键已经是这两列，续跑语义不变（同一个数据总是挑出同样的前 N 条），
   而且天然把复杂度降到 `O(log N + batch)`。
3. **调用方方案**：进入 embed 阶段前**一次性**查出全部待办 `chunk_id` 列表，再按批取文本；
   中断续跑靠 `chunk_embeddings` 的 `ON CONFLICT` 幂等兜住（现有设计已支持）。

**回归测试建议**

- 集成测试加一条计划断言：`EXPLAIN` 文本里**不出现** `Seq Scan on chunks`（方案 1/2 都可满足），
  或对方案 2 加行为单测（游标参数确实拼进了 WHERE）。
- 若选择保持现状（有理由的），请在函数 docstring 里写下实测数字与"何时重新评估"的触发条件
  （例如"切片量 > 50k 或 embed 阶段 DB 等待 > 5% 总耗时"），否则这条会一直是"没人知道的已知问题"。

---

## 8. R-17 文档漂移三处：ROADMAP / ARCHITECTURE 仍写被淘汰的 rerank 模型，README 结构/健康/质量门表停在 P0

**现象**：A/B 实测与 ADR-0020 已把 rerank 模型定为 `Qwen/Qwen3-Reranker-8B`
（`bge-reranker-v2-m3` 两个案例均垫底、**明确不采用**），`config.yaml` 也已切换；但两份顶层文档还停在选型前的默认值。

**实测证据**

```text
ROADMAP.md:78       | Rerank | bge-reranker-v2-m3 | — | top-50 → top-8 |
ROADMAP.md:349      - [ ] 重排：`bge-reranker-v2-m3`，top-50 → top-8
ARCHITECTURE.md:705 rerank["rerank<br/>bge-reranker-v2-m3<br/>top-50 → top-8"]

对照 ADR-0020（已采纳）：选用 Qwen/Qwen3-Reranker-8B；bge-reranker-v2-m3
"两个案例均失败（答案片垫底），明确不采用"
对照 config.yaml:127：model: Qwen/Qwen3-Reranker-8B
```

README 同样停在 P0（三处）：

- **目录结构**（README:290-322）：`app/` 下没有 `embed/`、`rerank/`、`chunking/`、`ingest/`，
  `scripts/` 下没有 `run_ingest.py` / `check_llm.py` / `check_embedding.py` ——
  检索链路整整一个阶段的工作在"目录结构"里不存在；
- **健康表**（README:241-246）只有 database / redis / llm / disk 四行，
  而 `config.yaml` 的 `health.checks` 与 `checks.py` 工厂都已含 `embedding`；
- **质量门表**（README:260-266）的"Lint + 格式 通过"与"提交前钩子 已配置"与 §3/§4 实测直接冲突
  （format 门 20/108 不过、pre-commit 钩子根本不存在）。

**影响**

- 对外口径分叉：照着 ROADMAP 去申请 bge 额度、写集成，或按 README 目录结构找模块，都会落空；
- 这不是"措辞旧了"：ROADMAP 的 rerank 行连同 P3 排期都基于被淘汰的模型 ——
  排期估算因此建立在一个错误前提上；
- README 自我声明"数字不是手写维护的，复核时重新跑命令"，但"格式门"与"钩子"是**状态描述**，
  没有可比对的命令进对账清单，只能靠这类审查对账。

**建议改法**

1. ROADMAP:78/349 与 ARCHITECTURE:705 的模型名换成 `Qwen/Qwen3-Reranker-8B`（备选 4B 加括注），
   `top-50 → top-8` 顺手改成与 ADR-0020 一致的 `候选 ≤100 → top-8`；
2. README 结构表补四个新模块与新脚本；健康表补 `embedding` 行
   （`rerank` 行等 R-18 落地后再补，不要现在就写上）；
3. README 质量门表：格式门与钩子两行改成真实状态（或挂"R-12/R-13 待修复"注），修好后再翻回来。

**回归测试建议**：纯文档改动无测试可挂，但可立一条约定：`bge-reranker` 只允许出现在
ADR / 评审记录的"被淘汰"语境里；最省事的钉法是在 README 口径说明加一句"rerank 模型以 config.yaml 为准"。

---

## 9. R-18 rerank 是唯一"无 health 检查、无显式验证脚本"的模型通道

**现象**：llm 与 embedding 各有两条验证路径（`/readyz` 配置齐备检查 + `scripts/dev.py llm|embedding` 真实调用），rerank 一条都没有：

```text
app/health/checks.py:205-211  factories = {database, redis, llm, embedding, disk}  ← 无 rerank
config.yaml health.checks     database / redis / llm / embedding / disk            ← 无 rerank 段
scripts/dev.py TASKS          … llm / embedding / ingest …                          ← 无 rerank 任务
scripts/                      check_llm.py / check_embedding.py                     ← 无 check_rerank.py
```

rerank 现在唯一的验证途径是 `run_ingest.py --stage verify --rerank`，它的前提是**库里已有真实年报**——
换 key、换模型、新环境想自检，没有快速入口。

**公平性说明**：ADR-0020 明确写了"lifespan / health 接线不在本 ADR，app/rag/ 落地时再把 rerank
加进 health checks"。所以这不是没人想过，而是**一个已知决定只活在 ADR 里**：TODO.md 没有对应条目
（grep `rerank` 零命中），任何人（包括三个月后的自己）都不会知道"rerank 没接 health"是故意的。

**影响**

- 配错 rerank 的 base_url / model 名 / key 回退关系时，最早的发现点是"P3 接口上线"或
  "跑一次 run_ingest"（分钟级 + 计费）；
- `/meta/config` 的 `rerank.key_state` 只回答"配没配"，不回答"对不对"——
  与 llm/embedding 补 check 脚本之前的状态完全一样。

**建议改法（两档，建议至少落第 1 档）**

1. **把决定变成可跟踪的条目**：TODO 挂一条"app/rag/ 落地时：`make_rerank_check` + lifespan 接线
   （ADR-0020 §代价与后果）"；顺手在 `config.yaml` 的 `health.checks` 预写 `rerank` 段——
   注册表对"配置里声明但代码未实现"的检查会静默忽略（现有设计），不会坏启动；
2. **想现在就能自检**：按 `check_llm.py` 模板写一个 ~40 行的 `check_rerank.py`
   （GET /models 验 key + 两条真实文本 POST /rerank 冒烟），挂进 dev.py 任务表。

**回归测试建议**：第 1 档无代码；第 2 档在 `dev.py` 任务列表（或 Makefile）出现 `rerank` 即可人工验证。

---

## 10. R-19 `rerank.*` 不在动态覆盖白名单，与 embedding 的 5 个键不对称

**现象**：`app/config/manager.py` 的 `_OVERRIDABLE_EXACT`（32-53 行）里，两个并列的模型通道待遇不同：

```text
llm:       llm.model / llm.timeout_s / llm.probe_on_ready                  → 3 键
embedding: model / batch_size / timeout_s / max_retries / probe_on_ready   → 5 键
rerank:    （无）                                                           → 0 键
```

`/meta/config` 返回的 `overridable_keys` 因此不含任何 `rerank.*`。

**影响**

- P3 调 rerank 参数是**明示的运营动作**：ADR-0020 写了"8B 计费不可接受时降档到 4B"（改 `rerank.model`）、
  候选集规模要随检索质量调（改 `rerank.max_documents`）。现在这两个动作都只能改 config.yaml + 重启；
- 动态覆盖的设计初衷就是"运行时可调、可审计"（manager.py 模块 docstring），模型通道的参数恰是最典型对象——
  embedding 侧连 `probe_on_ready` 都在白名单里，rerank 一个都没有，这种不对称没有理由支撑；
- 维护者视角更糟：白名单里 llm 有 3 键、embedding 有 5 键，读起来"自然以为 rerank 也有"，
  实际一改就被 `config_override_rejected` 拒掉。

**建议改法**：与 embedding 五键对齐，加 `rerank.model` / `rerank.timeout_s` / `rerank.max_retries` /
`rerank.max_documents` / `rerank.probe_on_ready`。`base_url` 不加（换供应商不是运行时动作，
embedding 的也没加）；rerank 没有 dim 这类 schema 契约，所以没有"刻意不可覆盖"的键。

**回归测试建议**：override 白名单的既有测试补 5 条 `is_overridable("rerank.model")` 类断言；
`/meta/config` 的测试补 `overridable_keys` 含 `rerank.model`。

---

## 11. R-20 check_llm.py / check_embedding.py 在控制台回显 key 片段

**现象**：两个验证脚本都在输出里打印 key 的前 8 后 4 共 12 个字符：

```python
scripts/check_llm.py:50         print(f"  api_key  : {key[:8]}...{key[-4:]}" if key else ...)
scripts/check_embedding.py:282  print(f"  api_key  : {key[:8]}...{key[-4:]}" if key else ...)
```

对照自家约定：`/meta/config` 的实现注释（manager.py:326-328）明确写着**"只报状态，不回显值"**，
为了连字段名都不出现敏感词（把 `api_key_state` 改名 `key_state` 的理由）。

**影响**

- 低危：key 片段不等于 key。但这类输出**天然会被重定向与粘贴**——本次审查的探针输出全部落在
  `var/*.txt`，就包含这类行；求助贴、issue、聊天记录是它们的常见去处；
- 更实际的问题是**约定不一致**：同一份代码库里，服务端"连字段名都避开敏感词"，
  脚本却主动回显片段，后来者写新脚本时不知道该学哪个。

**建议改法**：两处统一改成 `"api_key  : 已配置（不回显）"`，或复用 key_state 口径；
顺手把打码长度（8/4）的写法删掉，避免将来有人把它调大当成"更安全"。

**回归测试建议**：脚本无测试基架；改后各跑一次（`dev.py llm` / `dev.py embedding`）确认输出与退出码不变。

---

## 12. 处理顺序建议与复核快照

**处理顺序**（按"影响后续提交"排序）：

1. **先修两道门**（R-13 → R-12）：`pre-commit install` 一条命令；`ruff format` 收敛一次。
   都在半小时内，且决定之后每一次提交是否真的过防线；
2. **R-11**（候选集缺额）：§2 已给出 `hnsw.iterative_scan` 修法与回归断言，
   P3 检索接口动工前落，否则接口一上线就在"输入不足"的地基上验收；
3. **R-14 / R-17**（验收口径 + 文档对账）：小改动，但决定 P3 验收的判定基础与对外口径；
4. **R-15 / R-16**：在正式向量化任务与 small-to-big 动工前拍板
   （各自都有"明确不做"的合法选项，落一个即可）；
5. **R-18 / R-19 / R-20**：低项；R-18 第 1 档（TODO 条目 + config.yaml 预写段）
   与 R-19（5 个键）可合并成一次小 PR。

**复核快照（2026-09-21，本机 venv 实跑，过程见 §1.5）**

| 命令 | 结果 |
|---|---|
| `pytest -q --cov=app` | 470 passed；覆盖率 91%（3331 stmts / 312 missed） |
| `pytest -m integration -q`（干净重跑） | 26 passed |
| `ruff check app tests migrations ../scripts` | All checks passed! |
| `ruff format --check`（同范围） | **20/108 个文件需要重排**（R-12） |
| `mypy`（app + tests） | Success: no issues found in 96 source files |

> 与 README 质量门表的差异只有一处口径：格式门。其余数字一致——README 的"复跑对账"机制本身有效，
> 缺的只是格式门这个命令根本没进对账清单（R-12 的病根）。

---

## 13. 一句话收尾

这轮审查没有发现"哪段算法写错了"，发现的全是**工程反馈回路断了**：
门没接线（R-12/R-13）、契约靠告警兜底而非保证（R-11）、验收读错数（R-14）、
文档与决策分叉（R-17）、已知决定没落成可跟踪条目（R-18）。
好消息是：每一个的修法都便宜且明确，且都不动检索链路的正确逻辑。
**优先把 R-13 / R-12 修掉**——修完它们，R-11 的修复提交才会自动被防线看住。

---

