# ADR-0030：FTS 全局环境策略与唯一派生持久化模型

- **状态**：已采纳（2026-10-04 用户拍板：采纳全项目方案 A）
- **日期**：2026-10-04
- **关联阶段**：P3-1
- **依据**：[P3 v1.3 实施方案](../implementation/2026-10-04-p3-retrieval-plan.md) §八、§十三、§二十一、§二十四；[ADR-0007](0007-degrade-instead-of-fail.md)、[ADR-0009](0009-pgvector-over-qdrant.md)、[ADR-0017](0017-table-row-chunk-format.md)、[ADR-0027](0027-stage-acceptance-evidence-contract.md)、[ADR-0029](0029-p3-evidence-bundle-contract.md)（已同日采纳）
- **相关位置**：`infra/docker-compose.yml`、`backend/app/db/models/chunks.py`、`backend/migrations/`、`backend/app/chunking/`、后续 Lexical 查询适配层
- **授权边界**：本 ADR 于 2026-10-04 拍板采纳；镜像供给与 FTS 迁移实施为采纳后动作，本文不表示镜像已构建、扩展适配已验证、数据库已迁移或验收已通过。

## 背景

FTS（全文检索）把切片正文转成可索引的词项，供 P3 的 Lexical 通道召回候选。当前 `chunks` 保存 `text`，ORM 未映射 `content_tsv`；compose 使用 `pgvector/pgvector:pg16`，该可变 tag 本身没有固定镜像内容，也不保证包含 `pg_jieba`。需要同时决定所有环境使用什么数据库能力，以及词项由谁持久化。

P3 方案引用的 2026-09-22 开发库探针表明，当时 `pg_jieba 1.1.1` / `jiebacfg` 可用，英文科目名会拆成单词，含千分位、日期或中文单位的数字可能拆碎，输出还混有空白词项。这是历史开发证据，不能证明新镜像、CI 或当前数据库已经具备相同能力；历史行数也不能代替迁移前盘点。

先前“正式环境用生成列，本地或 CI 缺扩展时改普通列”的路线会让同一个 Alembic revision 产生两套 schema。CI 由此无法验证正式持久化模型，也违背项目的迁移纪律：迁移是 schema 的唯一来源，ORM 与迁移一致，干净库可重现，`alembic check` 无漂移。

因此必须全项目选择一个环境策略和一个持久化模型，不能按扩展是否可用临时分叉。

## 决策

### 1. 全项目选择方案 A，统一必需数据库能力

推荐采纳 **方案 A：开发、测试、CI、验收统一 PostgreSQL 16 + pgvector + pg_jieba 确定性镜像；全部采用 stored generated `content_tsv` 列、版本化数据库归一化函数和 GIN 索引**。

在现有 pgvector 镜像基础上提供受项目版本管理的扩展构建定义，固定基础镜像 digest、PostgreSQL 16 的具体版本、pgvector 与 pg_jieba 源版本/提交及源码校验值、构建依赖和词典资源。构建完成后固定最终镜像 digest，所有环境使用同一交付内容；禁止 CI 另用无扩展镜像或在启动时拉取最新源码/词典。现有 UTF-8 与 `locale=C` 初始化约束继续显式保留。

确定性供给至少记录以下指纹；本文不填写尚未构建或核验的值：

| 指纹 | 需固定和验证的内容 | 当前状态 |
|---|---|---|
| 镜像 | 基础及最终镜像 digest、目标平台、构建定义版本、依赖清单 | 待构建与实测 |
| PostgreSQL | 16 系列具体版本、编码与 locale | 具体版本待固定 |
| pgvector | 源版本/提交/校验值、实际 `pg_extension.extversion` | 待固定与核验 |
| pg_jieba | 源版本/提交/校验值、实际扩展版本、解析器及配置对象 | 1.1.1 仅有历史开发证据；新镜像待验证 |
| 词典 | 默认词典、用户词典、停用词及其他分词资源的版本与 SHA-256、配置映射 | 待清点与冻结 |
| 派生规则 | 归一化函数版本与定义 hash、生成表达式、schema、regconfig、索引定义 | v1 规则待 golden 与真库探针定稿 |

扩展二进制随镜像交付；每个数据库中的扩展、配置、函数、列和索引由 Alembic 创建。空数据卷初始化脚本只可作为准备步骤，不能代替存量数据库迁移。扩展是否允许放进指定 schema、所需权限和 PG 16 适配性必须通过目标镜像验证，不能据历史实例推断。

如果任何目标环境无法满足方案 A，停止该候选的 FTS 实施并重新评估全项目方案 B。禁止在现有 revision 内写“有 pg_jieba 就建生成列，否则建普通列”。

### 2. 单一派生入口：数据库生成，应用只写正文

`chunks.content_tsv` 是 `chunks.text` 的派生值，采用 `tsvector GENERATED ALWAYS AS (...) STORED`。stored generated column 表示数据库在行插入或更新时计算并保存结果，应用不能直接指定其值，生成表达式只能调用 immutable 函数。[PostgreSQL 16 生成列说明](https://www.postgresql.org/docs/16/ddl-generated-columns.html)

候选生成表达式如下；`<fts_schema>` 是迁移前统一确定的占位符，不是已交付 SQL：

```sql
to_tsvector('<fts_schema>.jiebacfg'::regconfig, text)
|| to_tsvector(
    'pg_catalog.simple'::regconfig,
    <fts_schema>.ft_norm_numbers_v1(text)
)
```

迁移固定并显式限定 schema、配置与函数名称；不依赖会话的 `default_text_search_config` 或可漂移的 `search_path`。在 `content_tsv` 上建立 GIN 列索引，查询对该列使用全文匹配算子；GIN 保存词项索引，相关性排序仍由查询层完成。[PostgreSQL 16 全文检索索引](https://www.postgresql.org/docs/16/textsearch-indexes.html)

ORM 必须按同一表达式映射 PostgreSQL `TSVECTOR` 和 `Computed(..., persisted=True)`，索引名称及参数与迁移一致。ingest、切片重建、批量写入、upsert、补写、文本编辑和测试工厂只写 `text` 等基础字段；禁止手工为生成列赋值、把它放进通用更新字段集，或另做应用层词项双写。读取派生值需要时从数据库取得，不在内存中猜测结果。[SQLAlchemy 2.0 生成列映射](https://docs.sqlalchemy.org/en/20/core/defaults.html#computed-columns-generated-always-as)

迁移文件保留自足的冻结 DDL，不 import 会随应用更新的 ORM 或归一化实现。已有 revision 不改写；后续规则变化新增 revision。Alembic 自动生成只能辅助检查，不能代替人工审查生成表达式、函数和扩展对象。

### 3. 数字归一化只为召回，不改变财务数值

`ft_norm_numbers_v1(text)` 是数据库内版本化的 `IMMUTABLE` 归一化函数。它只从输入文本派生辅助词项，不读取业务表或外部可变资源，不依赖会话配置、不改变原文和源格数值。`IMMUTABLE` 是相同参数始终返回相同结果的行为承诺，不能靠包一层函数或修改 volatility 声明来掩盖可变依赖。[PostgreSQL 16 函数 volatility 说明](https://www.postgresql.org/docs/16/xfunc-volatility.html)

v1 候选保留方案中的“去千分位、整数与小数分别输出词项”：`1,234,567.89` 提取为 `1234567` 与 `89`，不拼成 `123456789`。这只是召回辅助，不能据此声称负号、括号负数、百分比、中文量级或日期与另一个数值形式精确等价。负号、括号负数、小数、千分位、百分号、中文量级、日期、中英文混排和空白/标点分别用工程可见真实样例钉死输入输出；样例与函数定义共同版本化。规则不通过探针，不能进入迁移。

正文与查询使用同一版本数据库归一化函数及显式 regconfig。查询参数化构造 tsquery，不把原始输入直接拼成查询语法；正文词项与数字词项的 AND/OR 组合、空分支处理在最小探针和 train/dev 中确定，再冻结查询规则版本。仅空白、标点或无词项输入返回明确的空 lexical 结果，不能退化为无过滤全库匹配。标准查询构造器有各自的 AND、短语及操作符语义，不能把不同构造器视为等价。[PostgreSQL 16 查询构造与排序](https://www.postgresql.org/docs/16/textsearch-controls.html)

精确答案数字仍由 Facts、确定性计算或带完整口径的源格证据承载；辅助词项不成为新的数值权威。

### 4. 存量回填、规则升级与索引更新是一次完整迁移

首次增加 stored generated 列时，由数据库计算已有行，不能执行应用侧 `UPDATE content_tsv = ...`。迁移前重新盘点实际 chunks 数量、正文形态和磁盘余量，估计并实测表重写、锁等待及 GIN 构建影响，不复述历史盘点为本次数量。

生成列在行写入时计算。因此，仅替换归一化函数体或词典不会主动重算已有行；这是由 PostgreSQL 的生成列写入语义得出的迁移要求。**只替换函数，或只 REINDEX 旧派生值，都不足以完成规则升级。**[PostgreSQL 16 生成列说明](https://www.postgresql.org/docs/16/ddl-generated-columns.html)

函数、词典、配置映射或扩展变化只要影响词项，必须新增 revision，并作为完整候选执行：

```text
冻结新函数/词典/扩展版本
        ↓
停止 FTS 流量与相关写入，备份并确认旧版本可恢复
        ↓
按 PG 16 可执行 DDL 切换生成表达式，重算所有存量派生值
        ↓
更新或重建 GIN，校验每行派生一致性与新配置查询
        ↓
确认数据库规则与应用查询版本一致，再恢复写入和放行查询
```

采用 `ft_norm_numbers_v2` 等新函数，保留旧函数和旧词典资源直至回退窗口关闭；禁止以 `CREATE OR REPLACE FUNCTION ft_norm_numbers_v1` 静默改变已发布 v1 的含义。PG 16 的表达式更换需编写并验证明确的列重建/替换 DDL，不假设其他 PostgreSQL 版本的语法可用。先以允许维护窗口的完整重写方案验证；如果实测锁或磁盘代价不可接受，再提出分阶段方案，不能跳过完整重算或让新查询使用旧词项。

### 5. 发布与回退必须保持规则版本一致

首版先供给并核验冻结镜像，再在隔离数据库验证迁移；部署期间不开放依赖新列的 Lexical 请求。完成 schema、扩展、规则指纹、存量重算和索引检查后，再启用匹配该版本的查询代码。表重写不是零停机承诺，迁移失败时不能提供标为正常的 Lexical 服务。

首次引入 FTS 的 downgrade 只删除本 ADR 新增的派生列、索引、函数和专属配置对象，保留 `chunks.text`、文档/源格及其他既有数据；不得因 FTS 回退删整个 chunks 表、pgvector 或仍被其他对象依赖的扩展。扩展对象的移除顺序和权限以依赖检查为准。

规则升级后的回退则恢复旧镜像/词典/扩展资源、旧生成表达式与旧查询版本，并按旧规则全量重算和更新索引；仅切回应用代码不能保证兼容。回退计划须在发布前演练；如扩展不支持安全降级，使用已验证的备份恢复或前向修复路线，不能承诺未经验证的 `ALTER EXTENSION` 降级。新旧候选的原始证据和 manifest 不覆盖。

### 6. 可控查询降级不掩盖错误环境

正常运行中一次 FTS 查询超时或可隔离 SQL 故障，可以按 P3 路由契约及 [ADR-0029](0029-p3-evidence-bundle-contract.md) 保留可用 Vector 等其他通道并显式标记 `retrieval_health=degraded`、原因、实际参与通道及缺额。充分性按剩余合法证据及对应评分校准判定，允许 `degraded + insufficient` 的 HTTP 200 响应；必需链路无法完成且无合法替代时按 ADR-0029 走受控失败。降级路径用独立会话，或在顺序共享会话中使用保存点/回滚恢复；不能拿已 aborted 的事务继续查询。

缺少必需 pg_jieba、列/函数/索引不符合 revision、规则/词典指纹与候选不符，是能力或发布配置错误。它们必须阻断 FTS 候选发布、CI/验收和正常接流量，不能通过“查询异常一律空结果”吞掉，也不能自动转成普通列。可在配置装配阶段确定的错误 fail-fast；数据库暂时不可达按 ADR-0007 保持进程可探测、readiness 不就绪，连接恢复后再核验必需能力。纯单元测试可以用桩，但不能用桩或 SQLite 替代真库 FTS 质量门。

## 理由

1. `content_tsv` 是可重建 L2 切片的派生层，数据库生成能让所有写入路径共享一个权威入口，避免正文与普通词项列双写漂移。
2. 所有环境验证同一镜像和 schema，CI 对生成列、扩展、函数和索引的验证才有实际价值；扩展供给问题通过供给环境解决。
3. 版本化函数、固定词典和完整迁移让存量词项与新版查询规则一致，并为候选 manifest 与回退提供可核验对象。
4. 原生 `ts_rank` / `ts_rank_cd` 提供基于词频或 cover density 的排序。本方案称 **Lexical Retrieval**，不称真正 BM25，也不预先承诺召回增益；只有工程可见 train/dev 消融证明它成为主要瓶颈，才重评排序实现。[PostgreSQL 16 排序函数](https://www.postgresql.org/docs/16/textsearch-controls.html)

## 备选方案

| 方案 | 机制与收益 | 为什么当前没选 |
|---|---|---|
| **A：全局生成列（已采纳）** | 固定带扩展镜像；数据库归一化、stored generated tsvector、GIN | 本 ADR 已采纳；扩展适配与镜像供给尚须实测，不视为已经成立 |
| B：全局应用层普通持久列 | 所有环境统一应用分词，普通列由全部写入路径维护；数据库扩展要求较少 | 引入 text/词项双写，ingest、重建、补写与查询都需维护规则；仅在 A 无法覆盖目标环境时重评，不作为 CI 自动回退 |
| C：表达式 GIN 索引 | 不保存独立派生列；索引自身持久化由表达式计算出的索引项 | 查询表达式与显式配置必须匹配，规则变化仍需索引迁移，排序/取值可能重新计算；独立列更便于校验、复用及 ORM 契约，代价是额外列存储。[PostgreSQL 16 全文检索表与表达式索引](https://www.postgresql.org/docs/16/textsearch-tables.html) |
| D：普通列加数据库触发器 | 可在数据库集中维护派生值 | 额外维护触发器及触发行为，仍需处理已有行与规则升级；目前生成列已能表达该纯派生逻辑 |
| 按环境混用 A/B | 本地或 CI 不需要扩展镜像 | 同 revision 不同 schema，迁移和质量门失去统一含义，禁止采用 |
| 直接引入真正 BM25 或外部搜索服务 | 更复杂的词法排序与搜索能力 | 目前没有冻结开发评测证明其必要性，增加供给、同步与维护成本；不纳入 P3-core 首版 |

## 代价

- 项目负责带 pg_jieba 的 PG 16 镜像、词典及构建依赖供给；历史开发实例可用不能替代可复现构建和目标平台适配。
- 派生列占用存储，增加 GIN 写入开销；初次增加列或修改规则涉及完整重算、锁等待和磁盘余量，可能需要维护窗口。
- ORM、迁移、查询版本和候选 manifest 必须同步；`alembic check` 不能单独证明扩展、函数体和词典内容都一致，还需 catalog 与资源指纹探针。
- 辅助数字词项可能扩大候选而产生误命中；其排序效果需要开发集验证，最终答案仍依赖真实来源与数值口径校验。

## 触发重新评估的条件

1. 目标 CI、开发或验收平台无法可靠供给/运行同一冻结扩展镜像，或 pg_jieba 的许可、维护与 PG 16 适配阻碍部署。
2. 真库实测表明完整重算、锁或磁盘代价超出允许维护窗口，需要另行设计统一迁移策略。
3. train/dev 的冻结 Lexical/Vector/Hybrid 消融证明分词、数字规则或 PostgreSQL 排序是主要瓶颈，且更复杂方案有可复现增益。
4. 项目更换 PostgreSQL 主版本、分词资源或其他会改变派生行为的扩展/配置，需要新候选、新 revision 与回退验证。

重评方案 B 时仍须全项目改为普通列，并把全部写入路径和存量重建纳入同一迁移与验证，不允许保留环境分叉。

## 验证计划（尚未执行）

只使用工程可见样例、冻结 train/dev 或隔离数据库存量副本；不打开 holdout gold、不开展正式揭榜。本文中的下列项目均是采纳后的待办，不能记为通过。

| 验证项 | 方法与通过条件 |
|---|---|
| 环境指纹 | 同一冻结镜像在开发/测试/CI/验收读取 PostgreSQL、`pg_extension`、词典文件与配置指纹；与 manifest 一致。核验扩展权限、schema 适配、函数 volatility 和生成表达式可执行性 |
| 干净库迁移 | 隔离空数据库从历史迁移链执行 `upgrade head`；核验列为 stored generated、表达式/函数/regconfig/GIN 完整；不能以 `create_all` 代替迁移 |
| 存量库迁移 | 用工程可见的真实 chunks 副本；迁移前盘点，迁移后确认行数、正文及源关联不变，每行 `content_tsv` 与同版本表达式一致；记录实际锁等待、耗时和磁盘情况 |
| 写入一致性 | 真库覆盖 ingest、重建、批量写入、upsert、补写和文本 UPDATE；基础文本变化后派生值同步；捕获 ORM 生成的 INSERT/UPDATE，确认不传 `content_tsv`；直接 SQL 向生成列写入非 DEFAULT 值由数据库拒绝；事务失败不会留下半份文档/切片 |
| 归一化契约 | 真实数字/中英文/空白样例 golden 逐字固定；正文和查询共享函数与配置；空词项返回空 lexical 结果；不把召回词项当精确数值等价 |
| 规则升级 | 从旧版本真实行升级到新函数/词典规则；逐行核验全量重算与新查询一致，GIN 返回正确候选；不能以只 REINDEX 作为重算证明 |
| 回退与再升级 | 干净及存量副本分别执行 downgrade → re-upgrade；源文本/关联不损失；规则版本升级另演练旧资源恢复与旧规则重算。失败与未支持路线如实记录 |
| 零漂移与 schema 唯一 | 干净库和存量库均跑 `alembic check`；独立 catalog 探针核验生成标志、`pg_get_expr(pg_attrdef.adbin, ...)` 表达式、函数定义 hash、索引、`pg_extension` 版本、text search configuration 与词典资源 fingerprint，并做存量派生值全量对照；相同 revision 的定义一致，离线 SQL 不按环境分叉 |
| 索引与开发 baseline | 在真实工程样例上保留 GIN 查询计划和词项/排名证据；小数据时优化器可选择顺序扫描，不能仅据此判索引无效。先测 Narrative/Table Lexical baseline，再按冻结 train/dev 协议消融 |
| 故障边界 | 注入查询超时/SQL 故障、缺扩展、错误规则指纹、数据库不可达；分别验证显式请求降级、发布/接流量阻断与 readiness，确认事务恢复后其他通道可用 |

结果按 ADR-0027 绑定同源代码、镜像/规则/词典指纹、数据快照、命令和真实结果；Markdown 汇总最终结论，原始证据另存。通过迁移或 baseline 不等于 P3 Acceptance Complete。

## 已确认与待验证事项

- **已确认（2026-10-04 拍板）**：采纳全项目方案 A；采纳“缺少必需 pg_jieba、列/函数/索引不符合 revision、规则/词典指纹与候选不符时，阻断 FTS 候选发布、CI/验收与接流量，不允许改 schema，不允许静默空结果”的边界。若选 B，本 ADR 的 A 实施内容整体替换，不能混合采纳。
- **采纳后待验证**：具体镜像/平台 digest、扩展源与构建版本、schema/权限、词典指纹、数字 golden、tsquery AND/OR 组合、完整重写及回退的真库可执行性和维护窗口。本文没有填造这些值。

## 采纳后动作

1. ADR 状态已于 2026-10-04 更新为已采纳；全局选择与明确边界需同步到 P3 实施方案、ROADMAP、ARCHITECTURE 与相关索引（见实施方案附录 A“采纳后动作（R-08）”）。
2. 实施冻结镜像与指纹检查，把 pg_jieba 能力供给给所有环境；先验证扩展适配和候选生成/查询表达式，再落唯一 Alembic migration 与 ORM 映射。
3. 排期并实测干净/存量迁移、全部写入路径、规则升级、回退、零漂移与故障边界，保存真实证据；任一能力或规则不一致阻止发布。
4. 依 P3 §二十四完成 FTS + Lexical baseline，再推进 Vector/RRF/Rerank；开发调参仅用工程可见 train/dev，正式验收继续遵守候选冻结和 holdout 隔离规则。
