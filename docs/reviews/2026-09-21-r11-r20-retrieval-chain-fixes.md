# 检索链路 + 工程门 修复记录（R-11 ~ R-20，2026-09-21）

- **输入**：[2026-09-21 审查记录](./2026-09-21-p1-p3-retrieval-chain-code-review.md)（R-11 ~ R-20，3 高 / 4 中 / 3 低）
- **范围**：`backend/app/embed/store.py`、`backend/app/ingest/store.py`、`backend/app/db/models/chunks.py`、
  `backend/app/config/manager.py`、`backend/config.yaml`、`scripts/run_ingest.py`、`scripts/dev.py`、
  `scripts/check_llm.py`、`scripts/check_embedding.py`、新增 `scripts/check_rerank.py`、
  两个新迁移、`.pre-commit-config.yaml`、`Makefile`、`README.md`、`ROADMAP.md`、`ARCHITECTURE.md`、
  `TODO.md`、ADR-0020 回写
- **结论**：**10 项全部落地**（R-15 按审查方案 1；R-18 两档都做，health 接线按 ADR-0020 裁决仍留到
  `app/rag/`）。新增回归用例 **25 条**（单测 470 → 495），集成 **8 条**（26 → 34）；
  覆盖率 91%（3362 stmts / 307 missed）；`alembic check` 零漂移。
- **文档纪律**：本文只记"改了什么、为什么这么改、拿什么守住、实测数字是多少"；
  审查记录是现场快照，不改写。

## 0. 运行记录

| 日期 | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-09-21 | 本修复批次（12 个 commit，f63f856 → cd9bb81 之后的记录提交） | 全量质量门 + 真库探针（开发库 11,586 切片 / pgvector 0.8.6） | R-11~R-20 全部落地：495 单测 / 34 集成 / mypy 97 文件 0 错误 / ruff 110 文件双绿 / alembic check 零漂移 |

## 1. 逐项结果

| # | 结论 | 关键改动 | 回归测试 |
|---|---|---|---|
| R-11 | ✅ 修（机制优先，告警兜底） | `nearest_chunks` 新增 `iterative_scan` 参数（默认 `relaxed_order`）：显式 `SET LOCAL hnsw.iterative_scan`（pgvector 0.8+），SET 包 SAVEPOINT；缺额告警保留并增字段。ADR-0020 回写《后续修订》 | 单测 +5（默认档 / strict_order / off / 非法值拒绝 / SET 被拒时降级且查询不丢）；集成 +4（自动参数实返 == LIMIT 硬断言、off 与 relaxed 同 ef_search 的 A/B、GUC 生效读回、SAVEPOINT 不毒化事务） |
| R-12 | ✅ 修 | `ruff format` 全量收敛（20/108 → 0/108，独立 commit 7c4e176）；`ruff format --check` 并进 `make lint` 与 `scripts/dev.py lint`（只读）；README 质量门表拆 Lint / 格式两行 | 门本身就是命令：README 表给命令与占比，复核时重跑对数字 |
| R-13 | ✅ 修 | `python scripts/dev.py precommit` 装上钩子（`.git/hooks/pre-commit` 从不存在到存在）；README 安全表改"已安装（附验证命令）"；钩子范围与 `make lint` 逐字对齐；`.gitattributes` 钉死 LF 消解行尾对打 | 每个 commit 都被 12 道钩子全程看守（含 detect-private-key）；`pre-commit run --all-files` 全过 |
| R-14 | ✅ 修 | 判定抽成纯函数 `verdict(vector_similarity, rerank_score)`：有 rerank 分数时**只看** rerank 分数（阈值 0.9）；两个口径分两行打印并标明判据；`resolve_scoped_limit` 让 `--rerank-candidates` 钳制不再静默 | 新增 `tests/test_run_ingest_verify.py`（10 条：重排后双向不看向量相似度、纯向量语义、阈值边界、钳制提示出现/不出现、默认 50 不触发钳制、脚本导入无副作用） |
| R-15 | ✅ 修（方案 1：让数据落下来） | `chunks` 加 `min_block_order` / `max_block_order`（迁移 `20260921_1900_chunk_block_span`，已应用）；text 片行构造抽成纯函数 `build_text_chunk_rows` 并写跨度；`block_id` 注释写清"单值 FK 表达不了跨块范围、检索侧不得依赖" | 单测 +4（跨度落进行 / block_id 恒 NULL / 标题边界分片范围不重叠 / 空输入）；集成 +1（真库往返：跨度与 blocks 的 order_index 范围对得上、按跨度圈块能取回版面块、非 text 片跨度为 NULL） |
| R-16 | ✅ 修（审查推荐的游标方案） | `select_pending_chunks` 新增 `after=(created_at, chunk_id)` keyset 游标（行值比较）；返回 `PendingChunk`（带 created_at）；新迁移建 `ix_chunks_created_id`；语句构造抽成纯函数 `_pending_stmt`；`run_ingest.py` embed 循环改游标翻页 | 单测 +4（游标条件编译进行值比较、无游标无行值比较、doc_id/limit 可选、anti-join 与排序恒在）；集成 +3（游标翻页不重不漏且与一次全量一致、断点续跑只返回剩余且与 anti-join 自然翻页一致、EXPLAIN 不出 Seq Scan 且全局形态必选 ix_chunks_created_id） |
| R-17 | ✅ 修 | ROADMAP 技术栈表 + P3 任务清单、ARCHITECTURE 检索图的 rerank 模型换成 `Qwen/Qwen3-Reranker-8B`（备选 4B）、`候选 ≤100 → top-8`；README 结构表补四个模块与四个脚本、健康表补 `embedding` 行（rerank 行注明"有意缺席"+ 自检入口）、质量门数字按重跑刷新、加口径"rerank 模型以 config.yaml 为准" | 纯文档；钉法是 README 口径说明那句话（bge-reranker 只允许出现在被淘汰语境） |
| R-18 | ✅ 修（两档都做） | TODO 5.9 挂"app/rag/ 落地时 rerank lifespan + health 接线"清单；`config.yaml` 的 `health.checks` 预写 `rerank` 段并注明"代码侧未接线、注册表静默忽略、清单见 TODO 5.9"；新增 `scripts/check_rerank.py`（走生产 RerankClient：GET /models 探活 + POST /rerank 真实重排 + 相关片 > 无关片）；`scripts/dev.py` 加 `rerank` 任务 | 脚本即验证：真实调用全 PASS（相关片 0.9992 vs 无关片 0.0000，252ms）；注册表对"配置声明但代码未实现"静默忽略的行为由既有 `test_unknown_check_in_config_is_ignored` 兜住 |
| R-19 | ✅ 修 | `_OVERRIDABLE_EXACT` 加 `rerank.model` / `rerank.timeout_s` / `rerank.max_retries` / `rerank.max_documents` / `rerank.probe_on_ready`（与 embedding 五键逐一对应；`base_url` 刻意不加） | `test_config.py` +3（五键逐一可覆盖、`rerank.base_url` 不可覆盖、`/meta/config` 快照含 rerank.model 与 rerank.max_documents） |
| R-20 | ✅ 修 | `check_llm.py` / `check_embedding.py` 的 key 片段回显改成"已配置（不回显）"；新写的 `check_rerank.py` 直接按此口径 | 脚本无测试基架：改后各跑一次 `dev.py llm` / `dev.py embedding` / `dev.py rerank`，输出与退出码不变（见 §3） |

## 2. 需要记录理由的取舍与实测发现

### 2.1 R-11：修复过程中实测推翻的两个"想当然"

**① `SET` 一个不存在的带点 GUC 不报错。** 最初的降级设计是"try/except + 回落到旧行为"，
集成测试按"数据库拒绝 SET"写，第一版直接失败（`DID NOT RAISE`）。实测（开发库）：

- 全新 backend 上 `pg_settings` 里**没有** hnsw.* 行（pgvector 库未加载）；
- `SET hnsw.ef_search = 7` 成功（`SHOW` 返回 7）——PG 把不认识的带点名字当**自定义占位符**
  静默接受；
- 随后第一个向量操作加载库，占位值被正式定义**采纳**（`hnsw.ef_search = 7` 生效）。
- 推论：pgvector < 0.8 上 `iterative_scan` 的 SET 是无害空操作（不报错、静默无效），
  缺额由告警暴露 —— 这就是真实的降级路径，已写进 `_set_iterative_scan` docstring，
  不再粉饰成"WARNING 后回落"。except 分支保留为防御（SET 真被拒时不能把检索变成 500），
  由单测注入失败验证。

**② `SET LOCAL` 先于库加载不会丢设置。** 曾担心"全新 backend 上 SET 在库加载前执行会变成
占位符然后被默认值覆盖"。实测同一连接：先 SET `ef_search=100` / `iterative_scan=strict_order`，
再执行第一个向量操作，之后 `SHOW` 两个值都保持设置值 —— 占位符机制正是为这个模式设计的。

### 2.2 R-11：候选集取满的真库实测（同一命令复跑审查证据）

| 场景（gs-10k 文档） | 修前（审查记录 §2） | 修后 |
|---|---|---|
| "total net revenues"，limit=50，自动 ef_search=100 | 实返 **38** 条 + WARNING | 实返 **50** 条，无告警 |
| "total assets"，limit=50（同文档换查询） | 实返 50 条 | 实返 **50** 条（无回归） |
| nvda-10k + 全新问题（泛化集） | 未测 | 实返 **50** 条 |
| "total net revenues"，limit=100 | ef=40 实返 35；ef=100 亦不满 | 实返 **100** 条 |

复跑命令（只读，两次真实云端调用）：

```bash
cd /c/Users/wyh30/.zcode/workspace/default/fintrace
backend/.venv/Scripts/python.exe scripts/run_ingest.py --stage verify --sample gs-10k \
  --query "What were Goldman Sachs' total net revenues in 2024?" --rerank
# 看"本文档候选集：请求 top-50，实返 50 条"与两行判定（rerank 分数为判据）
```

### 2.3 R-13：钩子与 `make lint` 的"同目录同参数"比看起来更重要

把 ruff 钩子范围扩到 `make lint` 的全集（app + tests + migrations + 仓库根 scripts/）后，
第一次提交就暴露了更深的分叉：**从仓库根跑 ruff 找不到 `backend/pyproject.toml`**，
line-length 静默回落到默认 88（make lint 是 100），per-file-ignores 的路径 glob
（`"tests/**"`、`"../scripts/**"`）整体失配。带 `--config backend/pyproject.toml` 从根跑
实测报 **1160 个误报**。结论：范围对齐不够，**cwd 与参数也必须一致** —— ruff / ruff-format
两条钩子因此改成本地钩子：`cd backend` 后跑与 `make lint` 逐字相同的命令（`pass_filenames:
false`，每次触发跑全量 110 文件，亚秒级）。这同时解释了为什么官方 ruff-pre-commit 仓库
（在仓库根执行）在这个布局下不可用。

### 2.4 R-13：`mixed-line-ending` 与 `autocrlf` 的对打（纸癌，已修）

装钩子后每次 git 触碰文件（checkout / stash / merge）都会让工作区变回 CRLF，
下一次提交必被 `mixed-line-ending --fix=lf` 拦一次。`.pre-commit-config.yaml` 开头自己写着
"如果 pre-commit 让人想加 --no-verify，它就失去了意义"—— 在无关行尾上反复报警训练出来的
不是规范，是绕过。修法：`.gitattributes` 加 `* text=auto eol=lf`（二进制由 text=auto 甄别）。
实测加上后无额外重归一化 diff（blob 本就是 LF，autocrlf 一直在做这件事，只是没告诉工作区）。

### 2.5 R-15：两个迁移陷阱（都实测踩到，已写进迁移 docstring）

1. **`alembic_version.version_num` 是 `varchar(32)`**：revision id 超长（初版 33 字符）会在
   `UPDATE version_num` 时炸 `StringDataRightTruncation`，且**整个 upgrade 事务回滚**
   （列没加上、版本没动）。id 控制在 32 字符内。
2. **列注释是 schema 契约的一部分**：`alembic check` 会 diff 注释（`modify_comment`），
   迁移里的注释必须与 ORM 逐字一致；且 alembic 的 `alter_column(new_comment=...)` 在**只有注释
   变化时不 emit 任何 SQL**（实测 `existing_comment` 传不传都一样）—— 必须用
   `COMMENT ON COLUMN`。

存量 4,280 条 text 片的跨度列保持 NULL（不回填）：从 blocks 反推 chunk 边界不可靠
（字数边界在 chunking 层），正确做法是重建 chunks（可重建层）——"宁可缺失，不可猜错"。

### 2.6 R-16：游标的收益全在"已完成的越来越多"那一侧

真库实测（事务内模拟制造待办，结束回滚，库恢复 11,586 条向量）：

| 场景 | 无游标（修前） | 有游标（修后） |
|---|---:|---:|
| 跑到一半：游标在 50% 位置、其后 800 条待办 | 32.51 ms/批 | **6.35 ms/批** |
| 最坏情况：全部已向量化、确认"没有待办" | 77.59 ms/次 | 27.49 ms/次 |
| 全新库：全部待办 | 3.67 ms/批 | 6.07 ms/批（此时 anti-join 不过滤任何行，LIMIT 天然早停，游标略有开销） |

修前的病是"每次全表扫 + 排序，且代价不随进度下降"（审查实测 62 ms/次）；游标把每批降到
O(log N + batch)。第三行说明收益不在起点而在中后段 —— 那正是修前最浪费的场景。

### 2.7 R-14：判定口径的实测依据

两次真实运行（同一次运行里打印两个不同尺度的数字）：rerank top-1 分数 0.9990 / 0.9995，
而判定曾读的向量相似度只有 0.5362 / 0.5524 —— 相差近一倍。叠加 2026-09-20 验证记录里
GS 答案行片向量相似度 0.4679 < 0.5：一旦 R-11 修好后候选集把答案片带进来，旧判定就会在
**重排成功**的情况下打印 SUSPECT 并返回退出码 1。阈值 0.9 取自 A/B 实测"答案片排第 1"的
典型区间 0.9990~0.9995，P3 评测时按数据重定（已写进代码注释与 check_rerank 的 WARN）。

## 3. 修复后实证（2026-09-21，本机 venv 全量重跑）

| 项 | 命令 | 结果 |
|---|---|---|
| 单元测试 | `pytest -q` | **495 passed**（470 → 495，+25） |
| 集成测试 | `pytest -m integration -q` | **34 passed**（26 → 34，+8；干净重跑） |
| 覆盖率 | `pytest -q --cov=app --cov-report=term` | **91%**（3362 stmts / 307 missed）；`app/embed/store.py` 75% → 87% |
| 类型检查 | `mypy` | Success: no issues found in **97** source files |
| Lint | `ruff check app tests migrations ../scripts` | All checks passed!（110 文件） |
| 格式 | `ruff format --check`（同范围） | 110 files already formatted（修前 20/108 需重排） |
| 迁移漂移 | `alembic check` | No new upgrade operations detected |
| 提交钩子 | `pre-commit run --all-files` | 12 道钩子全过；此后每个 commit 均被钩子看守 |
| 真库链路 | `run_ingest.py --stage verify --rerank`（gs-10k / nvda-10k） | 候选集 50/50 与 100/100 取满；新两行判定格式与钳制提示按预期输出 |
| 显式验证 | `dev.py llm` / `dev.py embedding` / `dev.py rerank` | 三个脚本均 exit 0；`rerank`：相关片 0.9992 vs 无关片 0.0000 |

复跑方法（质量门一律从 `backend/` 跑，scripts 路径写 `../scripts`；从仓库根跑会丢配置）：

```bash
cd backend
.venv/Scripts/python.exe -m pytest -q                                   # 单测
.venv/Scripts/python.exe -m pytest -m integration -q                    # 集成（需真库）
.venv/Scripts/python.exe -m pytest -q --cov=app --cov-report=term-missing
.venv/Scripts/python.exe -m mypy
.venv/Scripts/python.exe -m ruff check app tests migrations ../scripts
.venv/Scripts/python.exe -m ruff format --check app tests migrations ../scripts
.venv/Scripts/python.exe -m alembic check                               # 需先 upgrade head
.venv/Scripts/python.exe -m pre_commit run --all-files
```

## 4. 提交清单（12 个 commit，审查记录为第一个）

| commit | 内容 |
|---|---|
| f63f856 | docs: 审查记录入库（现状存档） |
| 7c4e176 | style: ruff format 全量收敛（108 文件，纯机械） |
| a98c51f | fix: 修复两道空转的工程门（R-12/R-13：钩子安装 + 格式门并门 + 范围对齐） |
| b763a7e | fix: 候选集契约升级为机制保证（R-11：iterative_scan + ADR-0020 回写） |
| 7509113 | fix: verify 判定改读 rerank 分数（R-14） |
| b5e59fa | feat: text 片块跨度落库（R-15：迁移 + 模型 + 纯函数） |
| df10418 | perf: 待办挑选改 keyset 游标 + 索引（R-16） |
| dbd1409 | chore: .gitattributes 钉死 LF（R-13 纸癌修复） |
| 00f5ffa | feat: rerank 显式验证入口（R-18） |
| 50496fc | feat: rerank.* 五键进白名单（R-19） |
| c933d70 | fix: 检查脚本不回显 key 片段（R-20） |
| cd9bb81 | docs: 文档对账三处漂移（R-17） |

## 5. 仍未做 / 留给后续

- **R-15 存量数据不回填**：开发库 4,280 条 text 片的跨度列为 NULL。需要时删掉 text 片重跑摄取
  （可重建层），不要写"从 blocks 猜边界"的逻辑。
- **R-18 health 接线**：`make_rerank_check` + lifespan 挂载，按 ADR-0020 裁决留到 `app/rag/`
  落地时（TODO 5.9 有清单）。
- **R-11 的 `strict_order` 延迟代价**：P3 的 vector 通道若要把向量序当最终排名，需要实测
  （ADR-0020《后续修订》的重新评估条件）。
- **CI 侧不可绕过扫描**：`pre-commit run --all-files` 与 `tests/test_secrets.py` 上服务端
  属 P7 前的手动任务（本地钩子只是第一道）。
