"""P6 审计链的数据库 DDL（迁移与隔离测试共用同一份冻结定义）。

为什么把追加逻辑放进数据库函数，而不是在仓库层 `INSERT`：

- `audit_heads` 是**预建的稳定可锁行**；空链没有可锁行，只靠
  `ORDER BY seq DESC LIMIT 1 FOR UPDATE` 无法串行化并发首条；
- 应用角色只读审计表，追加函数负责分配序号、计算 hash、更新链头；
- 应用不能直接 UPDATE/DELETE 历史、重置链头或覆盖签名。

函数只接受事件字段，不接受调用方提供的 seq/hash。payload 的规范化表示使用
PostgreSQL 自己的 `jsonb::text`，校验器从数据库读取同一文本重算，避免
Python/PostgreSQL 两套 JSON 规范化协议漂移。
"""

from __future__ import annotations

AUDIT_DOMAIN = "fintrace-audit-v1"
AUDIT_CANONICALIZATION_VERSION = "audit-canon-v1"
GENESIS_PREV_HASH = "0" * 64

#: 顺序敏感：material 必须先于 genesis/append，head guard 必须先于任何 head 更新。
AUDIT_FUNCTION_DDL: tuple[str, ...] = (
    """
    CREATE OR REPLACE FUNCTION ft_audit_material(
        p_chain_id text,
        p_canonicalization_version text,
        p_seq bigint,
        p_prev_hash text,
        p_event_type text,
        p_payload jsonb
    ) RETURNS text LANGUAGE sql IMMUTABLE AS $$
        SELECT encode(
            digest(
                convert_to(
                    'fintrace-audit-v1' || chr(31) || p_chain_id || chr(31) ||
                    p_canonicalization_version || chr(31) || p_seq::text || chr(31) ||
                    p_prev_hash || chr(31) || p_event_type || chr(31) || p_payload::text,
                    'UTF8'
                ),
                'sha256'
            ),
            'hex'
        )
    $$
    """,
    """
    CREATE OR REPLACE FUNCTION ft_audit_logs_guard() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        IF TG_OP <> 'INSERT' THEN
            RAISE EXCEPTION 'audit_logs is append-only';
        END IF;
        IF coalesce(current_setting('fintrace.audit_internal', true), '') <> 'on' THEN
            RAISE EXCEPTION 'audit_logs can only be appended through ft_audit_append';
        END IF;
        RETURN NEW;
    END $$
    """,
    """
    CREATE OR REPLACE FUNCTION ft_audit_heads_guard() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        IF NEW.chain_id IS DISTINCT FROM OLD.chain_id THEN
            RAISE EXCEPTION 'audit chain id is immutable';
        END IF;
        IF NEW.seq IS DISTINCT FROM OLD.seq OR NEW.hash IS DISTINCT FROM OLD.hash THEN
            IF coalesce(current_setting('fintrace.audit_internal', true), '') <> 'on'
               OR NEW.seq <> OLD.seq + 1 THEN
                RAISE EXCEPTION 'audit head can only advance by one through ft_audit_append';
            END IF;
        END IF;
        IF NEW.anchored_seq IS DISTINCT FROM OLD.anchored_seq
           OR NEW.anchored_hash IS DISTINCT FROM OLD.anchored_hash THEN
            IF coalesce(current_setting('fintrace.anchor_internal', true), '') <> 'on' THEN
                RAISE EXCEPTION 'audit anchor fields can only be advanced by the anchor process';
            END IF;
            IF NEW.anchored_seq < OLD.anchored_seq THEN
                RAISE EXCEPTION 'audit anchor sequence cannot decrease';
            END IF;
        END IF;
        RETURN NEW;
    END $$
    """,
    """
    CREATE OR REPLACE FUNCTION ft_audit_genesis(p_chain_id text) RETURNS void LANGUAGE plpgsql AS $$
    DECLARE
        v_payload jsonb;
        v_hash text;
    BEGIN
        IF EXISTS (SELECT 1 FROM audit_heads WHERE chain_id = p_chain_id) THEN
            RETURN;
        END IF;
        v_payload := jsonb_build_object(
            'chain_id', p_chain_id,
            'domain', 'fintrace-audit-v1',
            'schema', 'audit-chain-v1'
        );
        v_hash := ft_audit_material(
            p_chain_id, 'audit-canon-v1', 0, repeat('0', 64), 'genesis', v_payload
        );
        PERFORM set_config('fintrace.audit_internal', 'on', true);
        INSERT INTO audit_logs(
            chain_id, seq, event_type, payload, prev_hash, hash, canonicalization_version
        ) VALUES (
            p_chain_id, 0, 'genesis', v_payload, repeat('0', 64), v_hash, 'audit-canon-v1'
        );
        INSERT INTO audit_heads(chain_id, seq, hash) VALUES (p_chain_id, 0, v_hash);
        PERFORM set_config('fintrace.audit_internal', 'off', true);
    EXCEPTION WHEN OTHERS THEN
        PERFORM set_config('fintrace.audit_internal', 'off', true);
        RAISE;
    END $$
    """,
    """
    CREATE OR REPLACE FUNCTION ft_audit_append(
        p_chain_id text,
        p_event_type text,
        p_principal_id text DEFAULT NULL,
        p_run_id uuid DEFAULT NULL,
        p_call_id uuid DEFAULT NULL,
        p_approval_id uuid DEFAULT NULL,
        p_payload jsonb DEFAULT '{}'::jsonb,
        p_canonicalization_version text DEFAULT 'audit-canon-v1'
    ) RETURNS TABLE(out_seq bigint, out_hash text) LANGUAGE plpgsql AS $$
    DECLARE
        v_head audit_heads%ROWTYPE;
        v_seq bigint;
        v_hash text;
        v_payload jsonb;
    BEGIN
        SELECT * INTO v_head FROM audit_heads WHERE chain_id = p_chain_id FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'audit chain % has no genesis', p_chain_id;
        END IF;
        v_seq := v_head.seq + 1;
        IF p_payload IS NULL OR jsonb_typeof(p_payload) <> 'object' THEN
            RAISE EXCEPTION 'audit payload must be an object';
        END IF;
        -- 归属字段必须进入已哈希内容；调用方不能覆盖这个保留字段。
        v_payload := p_payload || jsonb_build_object('_audit_context', jsonb_build_object(
            'principal_id', p_principal_id,
            'run_id', p_run_id::text,
            'call_id', p_call_id::text,
            'approval_id', p_approval_id::text
        ));
        v_hash := ft_audit_material(
            p_chain_id, p_canonicalization_version, v_seq, v_head.hash, p_event_type, v_payload
        );
        PERFORM set_config('fintrace.audit_internal', 'on', true);
        INSERT INTO audit_logs(
            chain_id, seq, event_type, principal_id, run_id, call_id, approval_id,
            payload, prev_hash, hash, canonicalization_version
        ) VALUES (
            p_chain_id, v_seq, p_event_type, p_principal_id, p_run_id, p_call_id, p_approval_id,
            v_payload, v_head.hash, v_hash, p_canonicalization_version
        );
        UPDATE audit_heads
           SET seq = v_seq, hash = v_hash, updated_at = clock_timestamp()
         WHERE chain_id = p_chain_id;
        PERFORM set_config('fintrace.audit_internal', 'off', true);
        RETURN QUERY SELECT v_seq, v_hash;
    EXCEPTION WHEN OTHERS THEN
        PERFORM set_config('fintrace.audit_internal', 'off', true);
        RAISE;
    END $$
    """,
)

AUDIT_TRIGGER_DDL: tuple[str, ...] = (
    "DROP TRIGGER IF EXISTS tr_audit_logs_append_only ON audit_logs",
    """
    CREATE TRIGGER tr_audit_logs_append_only
        BEFORE INSERT OR UPDATE OR DELETE ON audit_logs
        FOR EACH ROW EXECUTE FUNCTION ft_audit_logs_guard()
    """,
    "DROP TRIGGER IF EXISTS tr_audit_heads_guard ON audit_heads",
    """
    CREATE TRIGGER tr_audit_heads_guard
        BEFORE UPDATE ON audit_heads
        FOR EACH ROW EXECUTE FUNCTION ft_audit_heads_guard()
    """,
)

AUDIT_DDL: tuple[str, ...] = (*AUDIT_FUNCTION_DDL, *AUDIT_TRIGGER_DDL)

#: 迁移里也要保证 pgcrypto 可用（sha256/digest）。
AUDIT_EXTENSION_DDL = "CREATE EXTENSION IF NOT EXISTS pgcrypto"

__all__ = [
    "AUDIT_CANONICALIZATION_VERSION",
    "AUDIT_DDL",
    "AUDIT_DOMAIN",
    "AUDIT_EXTENSION_DDL",
    "AUDIT_FUNCTION_DDL",
    "AUDIT_TRIGGER_DDL",
    "GENESIS_PREV_HASH",
]
