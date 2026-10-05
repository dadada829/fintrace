# P3 FTS 迁移验证门记录（2026-10-05）

> 范围：[ADR-0030](../adr/0030-p3-fts-environment-and-persistence.md) 验证计划
> （2026-10-04 采纳时全部未执行）。本轮按“干净库 → 存量库 → 双向 → 缺扩展”
> 顺序执行，场地全部隔离：干净库用锁定镜像的抛弃型容器；存量库用共享开发库
> 内的隔离 schema（整体回滚，零持久变更）；未对共享开发库执行任何 upgrade。
> 复跑入口见文末。

## 结果总览（真实运行）

| 门 | 结果 | 关键数字 |
|---|---|---|
| 干净库全链 `upgrade head` | **PASS** | 15 个迁移全部应用（`20250917_1200_p0_baseline` → `20261005_1200_p3_blocks_anchor`） |
| `alembic check` 零漂移 | **PASS**（修复后） | 首轮报 4 处漂移，全部修复后 "No new upgrade operations detected" |
| 干净库 catalog/写入探针 | **15/15 PASS** | stored generated 标志、表达式、函数 immutable、GIN、扩展版本、jiebacfg 位置、blocks 索引、3 条 golden token、ORM 不带 tsv/自动派生/直接写被拒/UPDATE 同步 |
| downgrade → re-upgrade | **PASS** | 回退后列/索引/schema 全消且 chunks 行不动；re-upgrade + check + 探针复跑 15/15 |
| 存量库迁移（真实数据） | **11/11 PASS** | 11,586 行真实副本（intro 835 / row 6471 / text 4280）、**逐行派生值 0/11,586 不一致**、NULL 0、表重写 **25.77~28.86s**、GIN 命中（数字 416161 共 7 行含合成行 / revenue 203 行 / 中文合成行 1 行）、回滚后零残留 |
| 缺扩展阻断 | **PASS** | pgvector 官方镜像（无 pg_jieba）上同链跑到 FTS revision 即 `extension "pg_jieba" is not available` 显式失败，**全链事务回滚**（chunks 表都不存在、fts schema 0） |

## 验证门抓到并修复的 3 个缺陷（均在未发布件上）

1. **FTS 迁移不创建 pg_jieba**（ADR-0030 §1 要求“数据库中的扩展由 Alembic 创建”，
   原实现只预检）：干净库全链必挂。已改为
   `CREATE EXTENSION IF NOT EXISTS pg_jieba WITH SCHEMA public` + 保留 jiebacfg
   在位校验（覆盖“扩展装在非 public schema”形态）；缺扩展的镜像上 CREATE
   EXTENSION 自身失败，阻断语义不变。downgrade 不删扩展（与 P0 基线同约定）。
2. **`20261005_1200_p3_blocks_source_anchor` revision id 37 字符**，超
   `alembic_version.version_num` 的 varchar(32)——干净库全链到该步必回滚
   （项目记忆里的“迁移陷阱①”再现）。已改名为 `20261005_1200_p3_blocks_anchor`
   （30 字符），并全链体检其余 revision 均 ≤32。
3. **ORM↔迁移 4 处漂移**（`alembic check` 首轮报出）：
   - 两个新迁移缺列注释（`op.add_column(comment=)` 不 emit COMMENT ON，
     “迁移陷阱②”再现）→ 两迁移各补 `COMMENT ON COLUMN`，文本与模型逐字一致；
   - `ix_blocks_doc_id_page_no_order_index`：P1 已提交迁移是
     `(doc_id, page_no, order_index)`，工作树模型收敛为 `(doc_id, order_index)`
     但无迁移 → blocks_anchor 迁移补 drop/recreate；
   - `chunks.content_tsv`：模型缺 GIN 索引登记、可空性与库内实测相反
     （库为可空 attnotnull=f）→ 模型补 `Index("ix_chunks_content_tsv",
     "content_tsv", postgresql_using="gin")`、改 `nullable=True`。

## 过程中定稿的两条实现纪律

1. **查询构造器必须用 `plainto_tsquery`（生产 `rag/lexical.py` 即如此）**：
   实测 `to_tsquery('jiebacfg', '营业收入')` 产出**短语查询** `'营业' <-> '收入'`
   而 `plainto_tsquery` 产出 `'营业' & '收入'`；本轮存量门首版误用 to_tsquery
   在真实语料上 0 命中（真实语料是英文申报、且短语语义与 AND 不同）。验证门
   一律走生产构造器，中文可检索性用合成行验证（语料无中文标签时 0 命中是
   语料事实，不是检索问题）。
2. **alembic 失败即全链回滚**：缺扩展门实测整条 upgrade 跑在单事务内，FTS
   步失败把之前 14 个迁移的建表全部回滚（`chunks` 不存在、fts schema 0）——
   不会留半套 schema，但也意味着“迁移链很长时最后一次失败代价=全部重跑”，
   维护窗口估算要按整链计。

## 未覆盖项（ADR-0030 验证计划中本轮回合不适用/延后的）

- **规则升级（v1→v2 全量重算）**：暂无 v2 规则，N/A；届时按新增 revision 执行；
- **索引与开发 baseline**（Narrative/Table Lexical baseline、GIN 计划证据、
  消融）：依赖 200 条冻结 gold（实施顺序步骤 9 的关键路径）；
- **故障边界其余项**（查询超时/SQL 故障隔离、DB 不可达 readiness、总 deadline）：
  P3 运行时行为，属步骤 8（Evidence Evaluation）与 API 层的验证范围。

## 复跑入口

```bash
# 干净库门（锁定镜像抛弃型容器；容器内已自带扩展二进制）
docker run -d --name p3_gate -p 5433:5432 -e POSTGRES_PASSWORD=probe \
  crpi-i56p0n8zj6pcavvi.cn-shanghai.personal.cr.aliyuncs.com/fintrace/fintrace-pg16-fts@sha256:832b8a6a…
cd backend
FINTRACE_MIGRATION_DATABASE_URL=postgresql+psycopg://postgres:probe@<host>:5433/postgres \
    .venv/Scripts/python.exe -m alembic -c alembic.ini upgrade head
FINTRACE_MIGRATION_DATABASE_URL=… alembic check
FINTRACE_GATE_DATABASE_URL=postgresql+asyncpg://postgres:probe@<host>:5433/postgres \
    .venv/Scripts/python.exe ../scripts/p3_fts_gate_probe.py        # 15/15
# 存量库门（隔离 schema + 整体回滚；跑在开发库上但零持久变更）
.venv/Scripts/python.exe ../scripts/p3_fts_existing_data_gate.py    # 11/11
```

探针脚本为仓库资产：`scripts/p3_fts_gate_probe.py`（干净库 catalog/写入）、
`scripts/p3_fts_existing_data_gate.py`（存量库真实数据全量对照）。
