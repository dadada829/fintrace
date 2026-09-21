# R-16 游标翻页：独立复测记录（2026-09-21）

> **性质：独立复测，不是修复记录。** 修复本身与逐项结论见
> [2026-09-21 R-11~R-20 修复记录](./2026-09-21-r11-r20-retrieval-chain-fixes.md)。
>
> 本文件只回答两个问题：
> ① R-16（`select_pending_chunks` 改 keyset 游标 + 建 `ix_chunks_created_id`）在真库上
> 是否兑现了"每批不再全表扫 + 排序、代价随进度下降"的承诺；
> ② 该提交交付的质量门数字，换一条独立路径能不能复现。

## 0. 运行记录

| 日期 | 代码版本 | 方法 | 一句话结论 |
|---|---|---|---|
| 2026-09-21 | `6e6c7e2`（工作区干净，R-11~R-20 已全部提交；复测期间另一会话在同一仓库提交，故定版为 6e6c7e2） | 只读 `EXPLAIN (ANALYZE, BUFFERS)` 探针（开发库 11,586 切片）+ 质量门全量重跑 + 集成套件连跑 | 承诺兑现：带游标时每批代价随进度下降（95% 位置 3.9 ms / 7,002 buffers；不传游标 94~99 ms / 139k~145k buffers）；**不传游标这一形态**在迁移后换成更重的计划（91.4 ms / 46,318 buffers vs 强制 Seq Scan 的 27.4 ms / 1,000 buffers），但它每次运行只出现在第一批 |

环境：开发库 `192.168.100.128`（PG16），`chunks` = 11,586 行、全部已向量化（模型 `BAAI/bge-m3`）；
索引 `ix_chunks_created_id (created_at, chunk_id)` 已存在。全部探针只读、事务内 `rollback`。

## 1. 质量门复现（与修复记录 §3 对账）

| 项 | 命令（均在 `backend/`） | 本次复测 | 修复记录 §3 |
|---|---|---|---|
| 单元 | `pytest` | **495 passed**, 34 deselected（529 collected） | 495 passed ✓ |
| 集成 | `pytest -m integration` | **34 passed**（105.99 s） | 34 passed ✓ |
| 覆盖率 | `pytest --cov=app --cov-report=term` | **91%**（3362 stmts / 307 missed） | 同 ✓ |
| 类型 | `mypy` | **Success**, 97 source files | 同 ✓ |
| Lint | `ruff check app tests migrations ../scripts` | **All checks passed!**（110 文件） | 同 ✓ |
| 格式 | `ruff format --check`（同范围） | **110 files already formatted** | 同 ✓ |
| 迁移漂移 | `alembic check` | **No new upgrade operations detected** | 同 ✓ |

**结论**：修复记录里的每个数字都能被独立复现（不同时间、不同会话）。

## 2. 游标的收益：按"进度位置"实测

**方法**：同一份 `_pending_stmt(model='BAAI/bge-m3', limit=32, after=<游标>)` 语句，只改游标在排序键
`(created_at, chunk_id)` 上的位置（"起点" = 不传游标；25% / 50% / 75% / 95% = 取排序键上第 k 行作游标），
在真库上跑 `EXPLAIN (ANALYZE, BUFFERS)`。库现状是"全部已向量化、待办 0 条"，
所以扫描必须走到范围末尾 —— 这是**最坏情况**，也正好把"扫描范围"变成一个可比的量。

### 2.1 全局口径（无 `doc_id`）

| 游标位置 | 执行耗时（3 次采样，ms） | Buffers（3 次完全一致） |
|---|---:|---:|
| 起点（不传游标） | 94.0 / 98.8 / 98.4 | 139,061 ~ 144,995 |
| 25% | 33.4 / 60.8 / 56.9 | 104,262 |
| 50% | 38.4 / 31.1 / 45.5 | 69,555 |
| 75% | 15.4 / 21.9 / 20.1 | 34,797 |
| 95% | 3.3 / 4.2 / 3.9 | 7,002 |

**Buffers 三次完全一致且随剩余范围线性下降（139k → 104k → 70k → 35k → 7k）**；耗时抖动来自缓存与并发。
审查里那条病征（"每次调用都是固定的一次全表扫 + 排序，代价与还剩多少待办无关"）消失了：
每批代价 = 剩余范围的函数。

### 2.2 `doc_id` 圈定口径（`run_ingest.py` 的 `stage_embed` 真实路径，5,092 条切片的文档）

| 游标位置 | 执行耗时（3 次采样，ms） | Buffers |
|---|---:|---:|
| 起点（不传游标） | 58.6 / 40.8 / 48.2 | 80,520 |
| 25% | 50.9 / 36.0 / 36.4 | 71,889 |
| 50% | 40.5 / 38.9 / 31.2 | 63,255 |
| 75% | 18.3 / 22.5 / 19.2 | 34,797 |
| 95% | 3.1 / 3.6 / 3.1 | 7,002 |

### 2.3 作业中段的真实形态（库内还有待办时）

把模型名换成库内无向量的名字（→ 全部待办，每批都能立刻找满 32 条）后：

| 游标位置 | 执行耗时（ms） | Buffers | 返回行数 |
|---|---:|---:|---:|
| 起点 | 0.62 | 119 | 32 |
| 25% / 50% / 75% / 95% | 0.19 / 0.43 / 0.21 / 0.25 | 122 / 122 / 306 / 306 | 32 |

每批 **0.2~0.6 ms、~120~300 buffers、与游标位置无关** —— 这才是向量化作业中段的常态，
也就是"O(log N + batch)"那句话成立的场景。

## 3. 必须知道的边界：不传游标的那次调用变重了

同一语句、同一数据，只改 GUC 做计划对照（探针 `_r16_probe3.py`）：

| 设置 | 计划 | 执行耗时 | Buffers |
|---|---|---:|---:|
| 默认（索引存在，不传游标） | `Index Scan using ix_chunks_created_id` + **Nested Loop** Anti Join | 91.4 ms | 46,318 |
| 强制 Seq Scan（≈迁移前的计划） | `Seq Scan` ×2 + **Hash** Anti Join + Sort | 27.4 ms | 1,000 |
| 只关 seqscan（对照） | Index Scan + Nested Loop Anti Join | 72.5 ms | 46,318 |

**机制**：索引让"有序输出"变便宜（估 cost 59 vs 1496，省掉 Sort），规划器于是接受了
"每行探一次 `chunk_embeddings`" 的 Nested Loop Anti Join —— buffer 数因此高 46 倍。

**影响面**：`after=None` 只出现在①每次运行的第一批；②任务已完成时的确认调用（找不到待办即退出）。
`run_ingest.py` 的循环从第二批起一律带游标。单次多花约 64 ms，对分钟级的向量化作业可忽略。

**结论：不修。但"不传游标"应视为已淘汰的调用形态** —— 它的代价仍是 O(N)，与本次修复的卖点无关；
不要用它去衡量 R-16 的收益（收益全在"已完成的越来越多"那一侧，与修复记录 §2.6 一致）。

> 注：审查当时记录的同形态旧计划是 62.1 ms（含 Planning 6.7 ms、冷读 170 buffers）；
> 本次强制 Seq Scan 实测 27.4 ms。两次差异来自缓存与库状态，不是计划差异 ——
> 真正可比的是同一会话内的两组：91.4 ms vs 27.4 ms。

## 4. 集成套件稳定性：提交前 vs 提交后

| 版本 | 观察轮次 | 失败轮次 | 失败用例 |
|---|---:|---:|---|
| 提交前（工作区里那版断言） | 12 | 2（一次 2 条、一次 3 条失败） | `test_cursor_resumes_after_processed_prefix`、`test_pending_query_uses_the_cursor_index`（另一条当时输出未落盘，用例名无法确认） |
| 提交后（`df10418` 起） | 6 | **0**（含一次计时跑 34 passed / 105.99 s） | — |

两处失败与提交前修掉的两处断言一一对应：

1. `test_pending_query_uses_the_cursor_index` 当时用**单一** `_plan` 调用测的是**带 `doc_id`** 的形态，
   且要求必须出现 `ix_chunks_created_id`；而规划器在 `doc_id` 圈定下合理地选了 `ix_chunks_doc_id`
   （先圈文档再排，64 行 vs 上万行）→ 断言失败。提交版把强断言只留给全局形态，
   `doc_id` 形态只断言"不许退化成 Seq Scan"。
2. `test_cursor_resumes_after_processed_prefix` 的 `plain` 断言写成了 `== first`，
   而那两条刚写入向量、anti-join 必然跳过它们 → 与语义不符。提交版改成 `== rest[:2]`。

**诚实边界**：第 2 条的失败是**间歇性**出现在提交前版本的（同版本多数轮次通过），
"为什么会间歇"我没有定位到机制；提交版 6 连跑全过只能说明它当前稳定，不能证明根因已消除。

## 5. 复跑方法

```bash
cd backend
# 质量门
.venv/Scripts/python.exe -m pytest
.venv/Scripts/python.exe -m pytest -m integration
.venv/Scripts/python.exe -m pytest --cov=app --cov-report=term
.venv/Scripts/python.exe -m mypy
.venv/Scripts/python.exe -m ruff check app tests migrations ../scripts
.venv/Scripts/python.exe -m ruff format --check app tests migrations ../scripts
.venv/Scripts/python.exe -m alembic check

# 探针（只读；需真库在线）
.venv/Scripts/python.exe var/_r16_probe2.py   # 按进度位置量游标代价（§2）
.venv/Scripts/python.exe var/_r16_probe3.py   # 不传游标形态的计划对照（§3）
```

探针脚本在 `backend/var/`（`.gitignore` 第 36 行忽略该目录），**不入库**。
若要留作资产（例如 P3 调 batch_size / 换 embedding 模型时复用），建议移到 `scripts/`
并按主题命名 —— 本文件只给建议，未代做。
