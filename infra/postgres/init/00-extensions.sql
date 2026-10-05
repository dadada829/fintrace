-- FinTrace 数据库首发初始化
--
-- 只做两件事：建扩展、建一个便于开发的自检函数。
--
-- 重要：这个脚本只在 **数据卷为空** 时执行一次（PostgreSQL 的
-- docker-entrypoint-initdb.d 语义）。因此它不能作为"扩展存在"的保证 ——
-- 真正的保证在 alembic 迁移（migrations/versions/*_p0_baseline.py）里，
-- 因为迁移会在每个环境、每次 upgrade 时检查并补齐。
--
-- 这里写一份是为了让首次 docker compose up 之后能立即手工连库排查。

CREATE EXTENSION IF NOT EXISTS vector;    -- 向量检索（P3）
CREATE EXTENSION IF NOT EXISTS pg_trgm;   -- 三元组模糊匹配（指标别名/正文降级召回）
-- 中文分词（P3 Lexical 通道）。扩展二进制由锁定镜像提供
-- （infra/postgres，ADR-0030 方案 A）；jiebacfg 配置对象与
-- ft_norm_numbers_v1 函数由 FTS 迁移创建，不在这里重复。
CREATE EXTENSION IF NOT EXISTS pg_jieba;

-- 开发便利函数：一眼看到当前库的扩展与关键对象是否就绪
CREATE OR REPLACE FUNCTION fintrace_selfcheck()
RETURNS TABLE (item text, status text) AS $$
BEGIN
    RETURN QUERY
    SELECT 'extension: vector'::text,
           CASE WHEN EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')
                THEN 'ok' ELSE 'MISSING' END;
    RETURN QUERY
    SELECT 'extension: pg_trgm'::text,
           CASE WHEN EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm')
                THEN 'ok' ELSE 'MISSING' END;
    RETURN QUERY
    SELECT 'table: dynamic_config'::text,
           CASE WHEN EXISTS (
                SELECT 1 FROM information_schema.tables
                WHERE table_name = 'dynamic_config'
           ) THEN 'ok' ELSE 'MISSING (run alembic upgrade head)' END;
    RETURN QUERY
    SELECT 'timezone'::text, current_setting('TimeZone');
    RETURN QUERY
    SELECT 'encoding'::text, current_setting('server_encoding');
END;
$$ LANGUAGE plpgsql;
