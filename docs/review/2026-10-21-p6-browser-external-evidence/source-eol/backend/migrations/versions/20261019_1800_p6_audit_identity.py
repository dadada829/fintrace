"""P6 审计事件归属进入已哈希 payload；保留旧链，不重写历史。

Revision ID: 20261019_1800_p6_audit_identity
Revises: 20261019_1200_p6_governance
"""

from alembic import op

revision = "20261019_1800_p6_audit_identity"
down_revision = "20261019_1200_p6_governance"
branch_labels = None
depends_on = None

# 冻结 SQL，不引用运行时定义，避免历史迁移随应用修改而漂移。
UPGRADE_SQL = "\n    CREATE OR REPLACE FUNCTION ft_audit_append(\n        p_chain_id text,\n        p_event_type text,\n        p_principal_id text DEFAULT NULL,\n        p_run_id uuid DEFAULT NULL,\n        p_call_id uuid DEFAULT NULL,\n        p_approval_id uuid DEFAULT NULL,\n        p_payload jsonb DEFAULT '{}'::jsonb,\n        p_canonicalization_version text DEFAULT 'audit-canon-v1'\n    ) RETURNS TABLE(out_seq bigint, out_hash text) LANGUAGE plpgsql AS $$\n    DECLARE\n        v_head audit_heads%ROWTYPE;\n        v_seq bigint;\n        v_hash text;\n        v_payload jsonb;\n    BEGIN\n        SELECT * INTO v_head FROM audit_heads WHERE chain_id = p_chain_id FOR UPDATE;\n        IF NOT FOUND THEN\n            RAISE EXCEPTION 'audit chain % has no genesis', p_chain_id;\n        END IF;\n        v_seq := v_head.seq + 1;\n        IF p_payload IS NULL OR jsonb_typeof(p_payload) <> 'object' THEN\n            RAISE EXCEPTION 'audit payload must be an object';\n        END IF;\n        -- 归属字段必须进入已哈希内容；调用方不能覆盖这个保留字段。\n        v_payload := p_payload || jsonb_build_object('_audit_context', jsonb_build_object(\n            'principal_id', p_principal_id,\n            'run_id', p_run_id::text,\n            'call_id', p_call_id::text,\n            'approval_id', p_approval_id::text\n        ));\n        v_hash := ft_audit_material(\n            p_chain_id, p_canonicalization_version, v_seq, v_head.hash, p_event_type, v_payload\n        );\n        PERFORM set_config('fintrace.audit_internal', 'on', true);\n        INSERT INTO audit_logs(\n            chain_id, seq, event_type, principal_id, run_id, call_id, approval_id,\n            payload, prev_hash, hash, canonicalization_version\n        ) VALUES (\n            p_chain_id, v_seq, p_event_type, p_principal_id, p_run_id, p_call_id, p_approval_id,\n            v_payload, v_head.hash, v_hash, p_canonicalization_version\n        );\n        UPDATE audit_heads\n           SET seq = v_seq, hash = v_hash, updated_at = clock_timestamp()\n         WHERE chain_id = p_chain_id;\n        PERFORM set_config('fintrace.audit_internal', 'off', true);\n        RETURN QUERY SELECT v_seq, v_hash;\n    EXCEPTION WHEN OTHERS THEN\n        PERFORM set_config('fintrace.audit_internal', 'off', true);\n        RAISE;\n    END $$\n    "
DOWNGRADE_SQL = "\n    CREATE OR REPLACE FUNCTION ft_audit_append(\n        p_chain_id text,\n        p_event_type text,\n        p_principal_id text DEFAULT NULL,\n        p_run_id uuid DEFAULT NULL,\n        p_call_id uuid DEFAULT NULL,\n        p_approval_id uuid DEFAULT NULL,\n        p_payload jsonb DEFAULT '{}'::jsonb,\n        p_canonicalization_version text DEFAULT 'audit-canon-v1'\n    ) RETURNS TABLE(out_seq bigint, out_hash text) LANGUAGE plpgsql AS $$\n    DECLARE\n        v_head audit_heads%ROWTYPE;\n        v_seq bigint;\n        v_hash text;\n    BEGIN\n        SELECT * INTO v_head FROM audit_heads WHERE chain_id = p_chain_id FOR UPDATE;\n        IF NOT FOUND THEN\n            RAISE EXCEPTION 'audit chain % has no genesis', p_chain_id;\n        END IF;\n        v_seq := v_head.seq + 1;\n        v_hash := ft_audit_material(\n            p_chain_id, p_canonicalization_version, v_seq, v_head.hash, p_event_type, p_payload\n        );\n        PERFORM set_config('fintrace.audit_internal', 'on', true);\n        INSERT INTO audit_logs(\n            chain_id, seq, event_type, principal_id, run_id, call_id, approval_id,\n            payload, prev_hash, hash, canonicalization_version\n        ) VALUES (\n            p_chain_id, v_seq, p_event_type, p_principal_id, p_run_id, p_call_id, p_approval_id,\n            p_payload, v_head.hash, v_hash, p_canonicalization_version\n        );\n        UPDATE audit_heads\n           SET seq = v_seq, hash = v_hash, updated_at = clock_timestamp()\n         WHERE chain_id = p_chain_id;\n        PERFORM set_config('fintrace.audit_internal', 'off', true);\n        RETURN QUERY SELECT v_seq, v_hash;\n    EXCEPTION WHEN OTHERS THEN\n        PERFORM set_config('fintrace.audit_internal', 'off', true);\n        RAISE;\n    END $$\n    "


def upgrade() -> None:
    op.execute(UPGRADE_SQL)


def downgrade() -> None:
    op.execute(DOWNGRADE_SQL)
