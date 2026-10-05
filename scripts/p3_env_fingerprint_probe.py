#!/usr/bin/env python
"""P3-1 环境指纹探针（2026-10-04）：ADR-0030 采纳后动作第 1 步的实测输入。

对象：目标 PostgreSQL 实例（开发库）。回答四件事：

1. **环境指纹**：PG 16 具体版本、编码/locale、已装扩展及版本
   （vector / pg_jieba / plpgsql）、jieba text search configuration；
2. **不可变契约**：`to_tsvector(regconfig, text)` 的 volatility 是否
   `i`（generated column 的前提）；
3. **归一化函数 golden 输入**：候选 `ft_norm_numbers_v1` 在真实样例上
   的输出形态（`416,161` / `1,234,567.89` / `(13,676)` / `-0.24%` /
   `116.10亿元` / 日期等）——规则定稿前不当写入迁移，先看实测；
4. **generated column 可行性**：事务内建 temp 表（generated tsvector +
   GIN + match 查询）后**整体回滚**；`chunks` 存量盘点（回填估算输入）。

DDL 只在当前事务内生效并 rollback，不改变数据库任何持久状态；除
`chunks` 计数外全部只读。复跑：

    cd backend
    .venv/Scripts/python.exe ../scripts/p3_env_fingerprint_probe.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from sqlalchemy import text

from app.config.settings import EnvSettings
from app.db.session import dispose_engine, get_session_factory, init_engine

# 候选归一化函数（v1）：从文本提取数值形态，去千分位，整数/小数**分 token**
# （1,234,567.89 → "1234567 89"），不做拼接；符号/百分号/中文量级不进词项
# （辅助词项只服务召回，符号区分留给 Facts 层）。最终规则以本探针实测 +
# golden 定稿后才进迁移；迁移中的函数定义必须与此处逐字一致。
NORM_FUNCTION_SQL = """
CREATE FUNCTION pg_temp.ft_norm_numbers_v1(p_input text)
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

# 真实申报文本样式样例（数字形态全覆盖：千分位/小数/括号负数/百分号/
# 中文量级/日期/中英混排/纯标点/空串）。
GOLDEN_INPUTS = [
    "416,161",
    "1,234,567.89",
    "(13,676)",
    "-0.24%",
    "116.10亿元",
    "2024年12月31日",
    "归属于母公司股东的净利润 2,345.67 万元，同比增长 -12.5%",
    "Total cash and cash equivalents 3,000,000",
    "。，、（）",
    "",
]

GENERATED_TABLE_SQL = """
CREATE TABLE pg_temp.probe_chunks (
    id serial PRIMARY KEY,
    body text NOT NULL,
    content_tsv tsvector GENERATED ALWAYS AS (
        to_tsvector('jiebacfg'::regconfig, body)
        || to_tsvector('pg_catalog.simple'::regconfig, pg_temp.ft_norm_numbers_v1(body))
    ) STORED
)
"""


def _show(title: str) -> None:
    print(f"\n== {title} ==")


async def main() -> None:
    init_engine(EnvSettings().database_url)
    factory = get_session_factory()
    try:
        async with factory() as session:
            # ① 版本 / 编码 / collation（lc_ctype 在 pg_database 里，不是 GUC）
            _show("服务端版本与 locale")
            row = (
                await session.execute(
                    text(
                        "SELECT version() AS v, "
                        "(SELECT pg_encoding_to_char(encoding) FROM pg_database "
                        "WHERE datname = current_database()) AS enc, "
                        "(SELECT datcollate FROM pg_database "
                        "WHERE datname = current_database()) AS collate, "
                        "(SELECT datctype FROM pg_database "
                        "WHERE datname = current_database()) AS ctype"
                    )
                )
            ).one()
            print(f"version={row[0]}\nencoding={row[1]} collate={row[2]} ctype={row[3]}")

            # ② 扩展与版本
            _show("已装扩展（pg_extension）")
            ext_rows = (
                await session.execute(
                    text(
                        "SELECT extname, extversion, extnamespace::regnamespace::text "
                        "FROM pg_extension ORDER BY extname"
                    )
                )
            ).all()
            for name, version, schema in ext_rows:
                print(f"  {extname_mark(name)}{name} = {version} (schema={schema})")

            # ③ text search configuration（jieba 注册的 parser 与其 config）
            _show("jieba text search configuration")
            cfg_rows = (
                await session.execute(
                    text(
                        "SELECT c.cfgname, p.prsname AS parser, n.nspname AS schema "
                        "FROM pg_ts_config c "
                        "JOIN pg_ts_parser p ON p.oid = c.cfgparser "
                        "JOIN pg_namespace n ON n.oid = c.cfgnamespace "
                        "WHERE p.prsname ILIKE '%jieba%' OR c.cfgname ILIKE '%jieba%' "
                        "ORDER BY c.cfgname"
                    )
                )
            ).all()
            for cfg, parser, schema in cfg_rows:
                print(f"  config = {cfg} (parser={parser}, schema={schema})")

            # ④ to_tsvector(regconfig, text) volatility
            _show("to_tsvector(regconfig, text) volatility")
            vol = (
                await session.execute(
                    text(
                        "SELECT provolatile FROM pg_proc "
                        "WHERE proname = 'to_tsvector' AND pg_get_function_identity_arguments(oid) "
                        "= 'regconfig, text'"
                    )
                )
            ).scalar_one_or_none()
            vol_text = vol.decode() if isinstance(vol, bytes | bytearray) else str(vol)
            print(f"provolatile = {vol_text!r}（'i' = immutable，generated column 可用）")
            if vol_text != "i":
                print(
                    "PROBE-WARN: to_tsvector(regconfig,text) 不是 immutable——"
                    "generated column 路线不可行，需重启 ADR-0030 方案评估"
                )

            # ⑤ 归一化函数 golden（pg_temp 函数，随事务回滚消失）
            _show("ft_norm_numbers_v1 候选实现 golden 输入输出")
            await session.execute(text(NORM_FUNCTION_SQL))
            for sample in GOLDEN_INPUTS:
                out = (
                    await session.execute(
                        text("SELECT pg_temp.ft_norm_numbers_v1(:s)"), {"s": sample}
                    )
                ).scalar_one()
                print(f"  {sample!r:60} -> {out!r}")

            # ⑥ generated column + GIN + match 查询（事务内，随后整体回滚）
            _show("generated column / GIN / match 查询（事务内验证后回滚）")
            await session.execute(text(GENERATED_TABLE_SQL))
            await session.execute(
                text(
                    "CREATE INDEX probe_chunks_tsv_idx ON pg_temp.probe_chunks "
                    "USING GIN (content_tsv)"
                )
            )
            await session.execute(
                text(
                    "INSERT INTO pg_temp.probe_chunks (body) VALUES "
                    "('营业收入 416,161 百万元'),"
                    "('Total revenue 2024'),"
                    "('毛利率下降 1,234,567.89 元')"
                )
            )
            rows = (
                await session.execute(
                    text("SELECT id, body, content_tsv FROM pg_temp.probe_chunks ORDER BY id")
                )
            ).all()
            for rid, body, tsv in rows:
                print(f"  id={rid} {body!r}\n    tsv={tsv}")
            for probe_q in [
                (
                    "数字词项（归一化）",
                    "SELECT id FROM pg_temp.probe_chunks "
                    "WHERE content_tsv @@ to_tsquery('simple', '416161') ORDER BY id",
                ),
                (
                    "中文词项（jieba）",
                    "SELECT id FROM pg_temp.probe_chunks "
                    "WHERE content_tsv @@ to_tsquery('jiebacfg', '营业') ORDER BY id",
                ),
                (
                    "小数分 token",
                    "SELECT id FROM pg_temp.probe_chunks "
                    "WHERE content_tsv @@ to_tsquery('simple', '1234567 & 89') ORDER BY id",
                ),
                (
                    "空结果（不受污染）",
                    "SELECT id FROM pg_temp.probe_chunks "
                    "WHERE content_tsv @@ to_tsquery('simple', 'zzzz') ORDER BY id",
                ),
            ]:
                label, sql = probe_q
                hits = [r for (r,) in (await session.execute(text(sql))).all()]
                print(f"  match[{label}] -> ids={hits}")

            # 向生成列直接写入必须被数据库拒绝（双写防线）
            _show("生成列双写拒绝验证")
            try:
                await session.execute(
                    text(
                        "INSERT INTO pg_temp.probe_chunks (id, body, content_tsv) "
                        "VALUES (99, 'x', to_tsvector('simple', 'x'))"
                    )
                )
                print("PROBE-FAIL: 应用写入 content_tsv 竟然成功——generated column 语义异常")
            except Exception as exc:  # noqa: BLE001
                await session.rollback()
                print(f"  OK: 数据库拒绝写入生成列（{type(exc).__name__}）")

            # ⑦ 存量盘点（回填估算输入；只读）
            _show("chunks 存量盘点（迁移前回填输入，只读）")
            agg = (
                await session.execute(
                    text(
                        "SELECT count(*) AS total, "
                        "count(*) FILTER (WHERE chunk_type = 'text') AS text_chunks, "
                        "count(*) FILTER (WHERE chunk_type = 'row') AS row_chunks, "
                        "count(*) FILTER (WHERE chunk_type = 'intro') AS intro_chunks, "
                        "count(DISTINCT doc_id) AS docs, "
                        "coalesce(sum(length(text)), 0) AS text_bytes "
                        "FROM chunks"
                    )
                )
            ).one()
            print(
                f"  chunks total={agg[0]} text={agg[1]} row={agg[2]} intro={agg[3]} "
                f"docs={agg[4]} text_bytes={agg[5]}"
            )
    finally:
        await dispose_engine()


def extname_mark(name: str) -> str:
    """需要的扩展打勾，缺的打叉（探针输出可扫读）。"""
    return "[OK] " if name in {"vector", "pg_jieba"} else "     "


if __name__ == "__main__":
    asyncio.run(main())
