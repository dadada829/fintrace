"""Maintain compact chunk fingerprints for calibration corpus checks."""

from alembic import op

revision = "20261125_1000_chunk_hashes"
down_revision = "20261124_1900_xbrl_values"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("LOCK TABLE public.chunks IN SHARE ROW EXCLUSIVE MODE")
    op.execute("""
        CREATE TABLE fts.chunk_corpus_hash_v1 (
            chunk_id uuid PRIMARY KEY,
            row_hash bytea NOT NULL CHECK (octet_length(row_hash) = 32)
        )
    """)
    op.execute("""
        CREATE FUNCTION fts.chunk_corpus_row_hash_v1(c public.chunks) RETURNS bytea
        LANGUAGE sql STABLE SET search_path = pg_catalog, pg_temp AS $$
            SELECT sha256(convert_to(ROW(
                c.chunk_id, c.doc_id, c.table_id, c.chunk_type, c.row_idx, c.min_block_order,
                c.max_block_order, c.has_header_path, c.text, c.content_tsv::text
            )::text, 'UTF8'))
        $$
    """)
    op.execute("""
        INSERT INTO fts.chunk_corpus_hash_v1
        SELECT c.chunk_id, fts.chunk_corpus_row_hash_v1(c) FROM public.chunks c
    """)
    op.execute("""
        CREATE FUNCTION fts.maintain_chunk_corpus_hash_v1() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            IF TG_OP = 'TRUNCATE' THEN
                TRUNCATE fts.chunk_corpus_hash_v1;
                RETURN NULL;
            END IF;
            IF TG_OP = 'DELETE' THEN
                DELETE FROM fts.chunk_corpus_hash_v1 WHERE chunk_id = OLD.chunk_id;
                RETURN NULL;
            END IF;
            IF TG_OP = 'UPDATE' AND OLD.chunk_id IS DISTINCT FROM NEW.chunk_id THEN
                DELETE FROM fts.chunk_corpus_hash_v1 WHERE chunk_id = OLD.chunk_id;
            END IF;
            INSERT INTO fts.chunk_corpus_hash_v1 (chunk_id, row_hash)
            VALUES (NEW.chunk_id, fts.chunk_corpus_row_hash_v1(NEW))
            ON CONFLICT (chunk_id) DO UPDATE SET row_hash = EXCLUDED.row_hash;
            RETURN NULL;
        END
        $$
    """)
    # AFTER sees the generated content_tsv. Updates to the chunk and fingerprint
    # are visible together, including to readers on an older MVCC snapshot.
    op.execute("""
        CREATE TRIGGER chunk_corpus_hash_change_v1
        AFTER INSERT OR UPDATE OR DELETE ON public.chunks
        FOR EACH ROW EXECUTE FUNCTION fts.maintain_chunk_corpus_hash_v1()
    """)
    op.execute("""
        CREATE TRIGGER chunk_corpus_hash_truncate_v1
        AFTER TRUNCATE ON public.chunks
        FOR EACH STATEMENT EXECUTE FUNCTION fts.maintain_chunk_corpus_hash_v1()
    """)
    op.execute("ALTER TABLE public.chunks ENABLE ALWAYS TRIGGER chunk_corpus_hash_change_v1")
    op.execute("ALTER TABLE public.chunks ENABLE ALWAYS TRIGGER chunk_corpus_hash_truncate_v1")
    op.execute("REVOKE EXECUTE ON FUNCTION fts.maintain_chunk_corpus_hash_v1() FROM PUBLIC")
    op.execute("REVOKE EXECUTE ON FUNCTION fts.chunk_corpus_row_hash_v1(public.chunks) FROM PUBLIC")
    op.execute("ANALYZE fts.chunk_corpus_hash_v1")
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
                EXECUTE 'GRANT SELECT ON fts.chunk_corpus_hash_v1 TO ' ||
                    CASE WHEN reader = 0 THEN 'PUBLIC'
                         ELSE quote_ident(pg_get_userbyid(reader)) END;
            END LOOP;
        END
        $$
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER chunk_corpus_hash_truncate_v1 ON public.chunks")
    op.execute("DROP TRIGGER chunk_corpus_hash_change_v1 ON public.chunks")
    op.execute("DROP FUNCTION fts.maintain_chunk_corpus_hash_v1()")
    op.execute("DROP FUNCTION fts.chunk_corpus_row_hash_v1(public.chunks)")
    op.execute("DROP TABLE fts.chunk_corpus_hash_v1")
