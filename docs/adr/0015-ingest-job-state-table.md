# ADR-0015：摄取任务状态独立成表（`ingest_jobs`），与 L1 分离

- **状态**：已采纳
- **日期**：2026-09-19
- **关联阶段**：P1（摄取编排 / SSE 进度 / 中断续跑）
- **相关代码**：`app/db/models/jobs.py`、迁移 `20260919_2100_p1_ingest_jobs`
- **补充**：[ADR-0012](./0012-entity-tables-by-phase.md) 的实体表清单里**没有**这张表

## 背景

P1 的任务清单里有"摄取进度事件（SSE 推送页 / 表 / 切片 / embedding 四段进度），
支持中断续跑"。ADR-0012 定下的 22 张实体表里没有对应的任务表，
而 `documents` 也不该承担它 —— L1 的契约是"一次写入、不可变"，
进度是高频可变状态。P1 建 L1 五张表时刻意**没有**把进度字段塞进 `documents`，
留到这一刻决定。

## 决策

**新建 `ingest_jobs` 表，与 L1 五张表并列（同属 P1 落地）。**

| 字段 | 类型 | 说明 |
|---|---|---|
| `job_id` | uuid | 主键，`gen_random_uuid()` |
| `file_hash` | text | 任务的幂等键（与 `documents.file_hash` 同源）：同一份文件不应有两个进行中的任务 |
| `doc_id` | uuid | 可空，外键 → `documents`；**落库后回填**（解析完成前 document 还不存在） |
| `status` | enum | `pending` / `running` / `succeeded` / `failed` / `canceled` |
| `stage` | enum | `parse` / `chunk` / `embed`（当前阶段） |
| `progress` | jsonb | 各阶段水位，如 `{"parse": {"processed": 93, "total": 93}, "chunk": {"processed": 120, "total": 480}}` |
| `attempt` | int | 第几次尝试（重试时 +1） |
| `error` | text | 失败原因 |
| `created_at` / `updated_at` / `finished_at` | timestamptz | — |

约束：**部分唯一索引** `uq_ingest_jobs_active_file_hash` on `(file_hash) where status in
('pending','running')` —— 同一份文件同时只允许一个未结束的任务。

## 理由

**1. 为什么独立成表，而不是加在 `documents` 上**

`documents` 是 L1 原始层（一次写入、不可变、可回溯）；任务状态是编排层的高频可变数据。
两者生命周期不同：一份文档可能被重跑多次（embedding 模型换代后要重建向量），
每次重跑产生一个 job。混在一起会让"这份文档被处理过几次、每次什么结果"无法表达，
也让 `documents` 的不可变契约破功。

**2. 为什么水位用 jsonb 而不是每阶段一列 / 一张 `ingest_job_stages` 表**

四段进度的**形状会变**（P3 可能加 rerank、P5 可能加 rule_eval），
每加一段就写一次迁移不划算；而任务表不需要按 `progress` 做复杂查询（只按
`status` / `file_hash` 查）。代价是 `progress` 里的键没有 schema 约束 ——
由应用层保证，并在 ADR 里点明。

**3. 续跑以哪个水位为准（这是本条决策必须写清的部分）**

- **`parse` 阶段不支持"半份文档"续跑**：L1 的契约是一次写入、不可变，
  所以解析要么整份落库、要么什么都不落。重跑靠 `file_hash` 幂等跳过
  （`documents` 里已有该哈希 → 直接进下一阶段）。
- **真正的续跑水位在 `chunk` / `embed`**：以"已落库的记录数"为准
  （`progress[stage].processed` 是它的镜像，用于展示与 SSE 推送）。
- 因此 `progress.parse` 的意义是**进度展示**，不是断点 —— 这一点如果不在文档里写清，
  后面很容易被当成"可以从第 50 页接着解析"。

## 备选方案

| 方案 | 为什么没选 |
|---|---|
| 把进度字段加在 `documents` 上 | 破坏 L1 的不可变契约；且"重跑多次"无法表达（见理由 1） |
| 每阶段一列（`parse_done` / `chunk_done` / `embed_done`） | 加阶段要改表；当前阶段与历史阶段无法区分 |
| 独立的 `ingest_job_stages` 子表（每阶段一行） | 可查询性更好，但当前没有"按阶段聚合查询"的需求（P1 只有单任务进度展示）；等到有跨任务统计需求时再拆 |
| 不建表，进度只放 Redis（已有 `app/cache/redis.py`） | 进度会丢（重启即失效），而"接着上次跑"必须落盘；Redis 可以做缓存层，不能做唯一事实来源 |

## 代价

- 任务表与 `documents` 之间是**弱关联**（`doc_id` 可空、失败任务可能永远没有 doc_id）——
  查询"某文档的摄取历史"要用 `file_hash` 或 `doc_id` 兜底
- `progress` 无 schema 约束，写错键名不会报错（应用层负责，测试覆盖）
- 清理旧任务记录需要单独的策略（当前不做：任务量小，且审计价值高于存储成本）

## 触发重新评估的条件

- 出现"跨任务统计"需求（如按日统计解析耗时、失败率）→ 考虑把 `progress` 拆成子表
- 出现"同一文件确实需要并发处理"的场景（当前反之：明确禁止并发）
- 任务记录的量级达到需要分区/归档（当前预期：单机个人项目，量级极小）
