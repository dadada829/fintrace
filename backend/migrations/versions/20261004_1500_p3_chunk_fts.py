"""P3-1：chunks 全文检索派生列（ADR-0030 方案 A：全项目 pg_jieba + generated column）。

自足冻结 DDL，不 import 应用代码（ADR-0030 §2）。要点：

- `fts.ft_norm_numbers_v1`：数据库内 IMMUTABLE 归一化函数（golden 测试钉死）；
- `chunks.content_tsv`：stored generated column，**应用只写 text**，双写由
  数据库拒绝；存量行由 ADD COLUMN 自动重算（迁移前重新盘点行数并记录）；
- GIN 列索引；扩展由本迁移创建（与 P0 基线同一约定：upgrade 建、downgrade
  不删），并校验 `public.jiebacfg`——镜像没带 pg_jieba 时 CREATE EXTENSION
  自身失败，即"缺扩展即阻断"（ADR-0030 §6），不按环境降级；
- `public.jiebacfg` 是显式限定的 config 引用。本项目自有对象放 fts schema。
  镜像/实例若把扩展装到别处（WITH SCHEMA public 后配置仍不在 public），
  预检显式失败。

派生规则版本：函数/词典/表达式任何变化 = 新 revision + 全量重算 + 索引更新，
不得 CREATE OR REPLACE 覆盖已发布含义（ADR-0030 §4）。
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261004_1500_p3_chunk_fts"
down_revision: str | None = "20260930_1600_p1_ingest_events"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# 显式限定的对象名（ADR-0030 §2：不依赖 default_text_search_config / search_path）。
# config 在 public（pg_jieba 安装处，见 2026-10-04 环境指纹探针）；本项目
# 自有对象放 fts schema。镜像/实例若把扩展装到别处，预检会显式失败。
FTS_SCHEMA = "fts"
FTS_CONFIG = "public.jiebacfg"

# `CREATE OR REPLACE` 而不是 `CREATE`：本迁移的自有对象建在**固定的全局 schema
# `fts`** 里（不随测试的隔离 schema 走），所以 `upgrade()` 可被重复执行——
# `tests/test_p3_chunk_fts_migration_integration.py` 与
# `tests/test_p3_step5_integration.py` 都是手动加载本模块重放 upgrade/downgrade
# 的。用 `CREATE` 时，只要目标库已经 upgrade 过（fts.ft_norm_numbers_v1 已提交
# 存在），重放就抛 DuplicateFunction。首次应用时两者语义完全相同。
#
# 不能改用"测试先 DROP FUNCTION"来规避：public.chunks.content_tsv 是依赖该函数的
# 生成列，PG 拒绝 drop 被依赖的函数（CASCADE 会连带删掉生成列）。
FTS_NORM_FUNCTION_SQL = """
CREATE OR REPLACE FUNCTION fts.ft_norm_numbers_v1(p_input text)
RETURNS text
LANGUAGE sql
IMMUTABLE PARALLEL SAFE
AS $$
    SELECT coalesce(string_agg(DISTINCT m.token, ' '), '')
    FROM regexp_matches(
            coalesce(p_input, ''),
            '[0-9][0-9,]*(?:\\.[0-9]+)?',
            'g'
         ) AS g(match),
         LATERAL (
            SELECT regexp_replace(g.match[1], ',', '', 'g') AS norm
         ) AS n,
         LATERAL (
            SELECT unnest(string_to_array(replace(n.norm, '.', ' '), ' ')) AS token
         ) AS m
    WHERE m.token <> ''
$$
"""

CONTENT_TSV_EXPRESSION = (
    "to_tsvector('public.jiebacfg'::regconfig, text) "
    "|| to_tsvector('pg_catalog.simple'::regconfig, fts.ft_norm_numbers_v1(text))"
)


def _require_jieba_config() -> None:
    """创建并校验 pg_jieba（ADR-0030 §1：数据库中的扩展由 Alembic 创建）。

    两步各自的失败语义（都不静默）：

    1. `CREATE EXTENSION IF NOT EXISTS pg_jieba WITH SCHEMA public`——镜像没带
       扩展二进制时这步自身失败（"extension pg_jieba is not available"），
       即"缺扩展即阻断"，不改 schema、不切应用层分词；显式 WITH SCHEMA 让
       干净库（search_path 未定/隔离 schema 测试）也落到 public，与 config
       引用一致；
    2. 建完再校验 `public.jiebacfg`——覆盖"扩展已存在于别的 schema"的形态
       （IF NOT EXISTS 按扩展名跳过创建，配置不在 public 一样显式失败）。
    """
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_jieba WITH SCHEMA public")
    row = (
        op.get_bind()
        .execute(
            sa.text(
                "SELECT 1 FROM pg_ts_config c "
                "JOIN pg_namespace n ON n.oid = c.cfgnamespace "
                "WHERE n.nspname = 'public' AND c.cfgname = 'jiebacfg' LIMIT 1"
            )
        )
        .first()
    )
    if row is None:
        raise RuntimeError(
            "pg_jieba 的 public.jiebacfg 不存在（扩展可能装在了非 public schema）："
            "ADR-0030 要求缺必需扩展即阻断，不切换到应用层分词、不修改本 revision 的 schema。"
            "请先供给带 pg_jieba 的 PG 16 镜像（infra/postgres/）。"
        )


def upgrade() -> None:
    _require_jieba_config()
    op.execute(f'CREATE SCHEMA IF NOT EXISTS "{FTS_SCHEMA}"')
    op.execute(FTS_NORM_FUNCTION_SQL)
    # 存量行由 PG 在 ADD COLUMN 时自动计算（表重写一次）；无应用侧 UPDATE。
    # DDL 不可参数化，表达式是本模块冻结常量（非外部输入），直接内联。
    op.execute(
        "ALTER TABLE chunks ADD COLUMN content_tsv tsvector "
        f"GENERATED ALWAYS AS ({CONTENT_TSV_EXPRESSION}) STORED"
    )
    op.create_index("ix_chunks_content_tsv", "chunks", ["content_tsv"], postgresql_using="gin")
    # 列注释是 schema 契约（alembic check 会 diff）：本迁移走原始 DDL，
    # COMMENT ON 必须显式执行；文本与 ORM 模型逐字一致（改模型注释同步这里）。
    op.execute(
        "COMMENT ON COLUMN chunks.content_tsv IS "
        "'P3-1 派生词项列（ADR-0030 generated column）：由数据库从 text 生成，"
        "应用只写 text；直接写入被数据库拒绝。表达式与迁移逐字一致（golden 钉死）'"
    )


def downgrade() -> None:
    # 只删除本 revision 新增的派生列/索引/函数/schema；chunks.text 等既有数据不动。
    op.drop_index("ix_chunks_content_tsv", table_name="chunks")
    op.execute(sa.text("ALTER TABLE chunks DROP COLUMN IF EXISTS content_tsv"))
    op.execute(sa.text("DROP FUNCTION IF EXISTS fts.ft_norm_numbers_v1(text)"))
    op.execute(sa.text('DROP SCHEMA IF EXISTS "fts"'))
