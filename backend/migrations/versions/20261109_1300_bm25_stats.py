"""Maintain stored-FTS BM25 statistics in the same transaction as chunks."""

from alembic import op

revision = "20261109_1300_bm25_stats"
down_revision = "20261109_1200_acq_confirmation"
branch_labels = None
depends_on = None


def _counts(rows: str, sign: int) -> str:
    # The empty lexeme is reserved for the summary row. LEFT JOIN counts even
    # empty vectors in N; each other row counts chunks containing that lexeme.
    return f"""
        SELECT doc_id, chunk_type, coalesce(u.lexeme, '') AS lexeme,
            {sign} * CASE WHEN grouping(u.lexeme) = 1 THEN count(DISTINCT chunk_id)
                         ELSE count(*) END AS frequency,
            {sign} * CASE WHEN grouping(u.lexeme) = 1
                         THEN coalesce(sum(cardinality(u.positions)), 0)
                         ELSE 0 END AS total_length
        FROM {rows} c LEFT JOIN LATERAL pg_catalog.unnest(c.content_tsv) u ON true
        GROUP BY GROUPING SETS ((doc_id, chunk_type), (doc_id, chunk_type, u.lexeme))
        HAVING grouping(u.lexeme) = 1 OR u.lexeme IS NOT NULL
    """  # noqa: S608 -- rows is a migration-owned table name.


def _store_chunk_frequencies(rows: str) -> str:
    return f"""
        INSERT INTO fts.bm25_chunk_v1 (chunk_id, dl, tf)
        SELECT c.chunk_id, coalesce(sum(cardinality(u.positions)), 0),
               coalesce(
                   jsonb_object_agg(u.lexeme, cardinality(u.positions))
                   FILTER (WHERE u.lexeme IS NOT NULL),
                   '{{}}'::jsonb
               )
        FROM {rows} c LEFT JOIN LATERAL pg_catalog.unnest(c.content_tsv) u ON true
        GROUP BY c.chunk_id
    """  # noqa: S608 -- rows is a migration-owned table name.


def upgrade() -> None:
    # Hold off writers between the backfill snapshot and trigger installation.
    op.execute("LOCK TABLE public.chunks IN SHARE ROW EXCLUSIVE MODE")
    op.execute("""
        CREATE TABLE fts.bm25_stats_v1 (
            doc_id uuid NOT NULL,
            chunk_type varchar NOT NULL,
            lexeme text NOT NULL,
            frequency bigint NOT NULL,
            total_length bigint NOT NULL,
            PRIMARY KEY (doc_id, chunk_type, lexeme)
        )
    """)
    op.execute(f"INSERT INTO fts.bm25_stats_v1 {_counts('public.chunks', 1)}")
    op.execute("""
        CREATE TABLE fts.bm25_chunk_v1 (
            chunk_id uuid PRIMARY KEY,
            dl integer NOT NULL,
            tf jsonb NOT NULL
        )
    """)
    op.execute(_store_chunk_frequencies("public.chunks"))
    op.execute("ANALYZE fts.bm25_stats_v1")
    op.execute("ANALYZE fts.bm25_chunk_v1")

    events = (
        ("insert", "NEW TABLE AS new_chunks", _counts("new_chunks", 1)),
        ("delete", "OLD TABLE AS old_chunks", _counts("old_chunks", -1)),
        (
            "update",
            "OLD TABLE AS old_chunks NEW TABLE AS new_chunks",
            f"{_counts('old_chunks', -1)} UNION ALL {_counts('new_chunks', 1)}",
        ),
    )
    for event, transition, counts in events:
        remove_frequencies = (
            """
            DELETE FROM fts.bm25_chunk_v1 AS stored USING old_chunks AS previous_chunk
            WHERE stored.chunk_id = previous_chunk.chunk_id;
        """
            if event != "insert"
            else ""
        )
        store_frequencies = (
            f"{_store_chunk_frequencies('new_chunks')};" if event != "delete" else ""
        )
        op.execute(f"""
            CREATE FUNCTION fts.bm25_{event}_v1() RETURNS trigger
            LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
            DECLARE
                changed record;
            BEGIN
                {remove_frequencies}
                {store_frequencies}
                FOR changed IN
                    WITH applied AS (
                    INSERT INTO fts.bm25_stats_v1 AS stats
                    SELECT doc_id, chunk_type, lexeme, sum(frequency), sum(total_length)
                    FROM ({counts}) deltas
                    GROUP BY doc_id, chunk_type, lexeme
                    HAVING sum(frequency) <> 0 OR sum(total_length) <> 0
                    ORDER BY doc_id, chunk_type, lexeme
                    ON CONFLICT (doc_id, chunk_type, lexeme) DO UPDATE SET
                        frequency = stats.frequency + excluded.frequency,
                        total_length = stats.total_length + excluded.total_length
                    RETURNING *
                    )
                    SELECT * FROM applied WHERE frequency <= 0 OR total_length < 0
                LOOP
                    IF changed.frequency < 0 OR changed.total_length < 0 THEN
                        RAISE EXCEPTION 'bm25_stats_inconsistent';
                    END IF;
                    IF changed.frequency = 0 THEN
                        DELETE FROM fts.bm25_stats_v1
                        WHERE (doc_id, chunk_type, lexeme) =
                              (changed.doc_id, changed.chunk_type, changed.lexeme);
                    END IF;
                END LOOP;
                RETURN NULL;
            END
            $$
        """)  # noqa: S608 -- fixed trigger definitions and transition tables.
        op.execute(f"""
            CREATE TRIGGER bm25_{event}_v1 AFTER {event.upper()} ON public.chunks
            REFERENCING {transition} FOR EACH STATEMENT EXECUTE FUNCTION fts.bm25_{event}_v1()
        """)
        op.execute(f"REVOKE EXECUTE ON FUNCTION fts.bm25_{event}_v1() FROM PUBLIC")
    op.execute("""
        CREATE FUNCTION fts.bm25_truncate_v1() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            TRUNCATE fts.bm25_stats_v1, fts.bm25_chunk_v1;
            RETURN NULL;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER bm25_truncate_v1 AFTER TRUNCATE ON public.chunks
        FOR EACH STATEMENT EXECUTE FUNCTION fts.bm25_truncate_v1()
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION fts.bm25_truncate_v1() FROM PUBLIC")
    # Existing non-owner readers keep the same access as on chunks.
    op.execute("""
        DO $$
        DECLARE
            reader oid;
        BEGIN
            FOR reader IN
                SELECT acl.grantee FROM pg_class c
                CROSS JOIN LATERAL aclexplode(c.relacl) acl
                WHERE c.oid = 'public.chunks'::regclass AND acl.privilege_type = 'SELECT'
            LOOP
                EXECUTE 'GRANT SELECT ON fts.bm25_stats_v1, fts.bm25_chunk_v1 TO ' ||
                    CASE WHEN reader = 0 THEN 'PUBLIC'
                         ELSE quote_ident(pg_get_userbyid(reader)) END;
            END LOOP;
        END
        $$
    """)


def downgrade() -> None:
    for event in ("insert", "delete", "update", "truncate"):
        op.execute(f"DROP TRIGGER bm25_{event}_v1 ON public.chunks")
        op.execute(f"DROP FUNCTION fts.bm25_{event}_v1()")
    op.execute("DROP TABLE fts.bm25_stats_v1")
    op.execute("DROP TABLE fts.bm25_chunk_v1")
