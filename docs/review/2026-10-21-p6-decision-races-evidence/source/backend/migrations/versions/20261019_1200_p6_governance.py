"""P6 治理持久化迁移（ADR-0057 D4~D9）。

本迁移只新增治理表、运行主体/authority 列、审计函数与触发器；不启用任何
真实外发/删除能力。审计链使用 pgcrypto 的 sha256，追加函数通过
`fintrace.audit_internal` 本地设置获得写权限；触发器拒绝应用角色直接
UPDATE/DELETE 历史。

仅在空 schema 上执行降级；已有治理数据必须先归档，不能静默删除审计/审批历史。
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "20261019_1200_p6_governance"
down_revision: str | None = "20261018_1200_p5_business"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

GOVERNANCE_TABLES = (
    "governance_principals",
    "governance_requests",
    "tool_calls",
    "approvals",
    "approval_grants",
    "run_denials",
    "governance_effects",
    "governance_resources",
    "governance_resource_pins",
    "governance_reconciliations",
    "audit_logs",
    "audit_heads",
    "audit_anchor_jobs",
)

PRINCIPAL_DDL = (
    """
CREATE TABLE governance_principals (
	principal_id TEXT NOT NULL,
	display_name TEXT NOT NULL,
	enabled BOOLEAN DEFAULT true NOT NULL,
	permissions JSONB DEFAULT '[]'::jsonb NOT NULL,
	token_sha256 VARCHAR(64) NOT NULL,
	credential_version INTEGER DEFAULT 1 NOT NULL,
	authorization_version INTEGER DEFAULT 1 NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_governance_principals PRIMARY KEY (principal_id),
	CONSTRAINT ck_governance_principals_token_sha256_format CHECK (token_sha256 ~ '^[0-9a-f]{64}$'),
	CONSTRAINT ck_governance_principals_credential_version_min1 CHECK (credential_version >= 1),
	CONSTRAINT ck_governance_principals_authorization_version_min1 CHECK (authorization_version >= 1),
	CONSTRAINT ck_governance_principals_permissions_array CHECK (jsonb_typeof(permissions) = 'array'),
	CONSTRAINT uq_governance_principals_token_sha256 UNIQUE (token_sha256)
);
    """,
)

GOVERNANCE_DDL = (
    """
CREATE TABLE governance_requests (
	namespace TEXT NOT NULL,
	request_id UUID NOT NULL,
	request_sha256 VARCHAR(64) NOT NULL,
	principal_id TEXT NOT NULL,
	tool TEXT NOT NULL,
	risk VARCHAR(32) NOT NULL,
	capability_family TEXT NOT NULL,
	policy_version TEXT NOT NULL,
	schema_sha256 VARCHAR(64) NOT NULL,
	intent_sha256 VARCHAR(64) NOT NULL,
	intent_preview JSONB NOT NULL,
	effect_key TEXT,
	status TEXT DEFAULT 'created' NOT NULL,
	run_id UUID NOT NULL,
	authority_run_id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_governance_requests PRIMARY KEY (namespace, request_id),
	CONSTRAINT ck_governance_requests_request_sha256_format CHECK (request_sha256 ~ '^[0-9a-f]{64}$'),
	CONSTRAINT ck_governance_requests_intent_sha256_format CHECK (intent_sha256 ~ '^[0-9a-f]{64}$'),
	CONSTRAINT ck_governance_requests_schema_sha256_format CHECK (schema_sha256 ~ '^[0-9a-f]{64}$'),
	CONSTRAINT ck_governance_requests_intent_preview_object CHECK (jsonb_typeof(intent_preview) = 'object'),
	CONSTRAINT fk_governance_requests_principal_id_governance_principals FOREIGN KEY(principal_id) REFERENCES governance_principals (principal_id),
	CONSTRAINT ck_governance_requests_governance_risk CHECK (risk IN ('L0', 'L1', 'L2', 'L3')),
	CONSTRAINT uq_governance_requests_run_id UNIQUE (run_id),
	CONSTRAINT fk_governance_requests_run_id_runs FOREIGN KEY(run_id) REFERENCES runs (run_id),
	CONSTRAINT fk_governance_requests_authority_run_id_runs FOREIGN KEY(authority_run_id) REFERENCES runs (run_id)
);
CREATE INDEX ix_governance_requests_authority ON governance_requests (authority_run_id, capability_family);
    """,
    """
CREATE TABLE tool_calls (
	call_id UUID DEFAULT gen_random_uuid() NOT NULL,
	run_id UUID NOT NULL,
	step_id UUID NOT NULL,
	request_namespace TEXT NOT NULL,
	request_id UUID NOT NULL,
	principal_id TEXT NOT NULL,
	tool TEXT NOT NULL,
	operation TEXT NOT NULL,
	capability_family TEXT NOT NULL,
	risk VARCHAR(32) NOT NULL,
	policy_version TEXT NOT NULL,
	schema_sha256 VARCHAR(64) NOT NULL,
	action_fingerprint VARCHAR(64) NOT NULL,
	intent_sha256 VARCHAR(64) NOT NULL,
	args_preview JSONB NOT NULL,
	status VARCHAR(32) DEFAULT 'pending' NOT NULL,
	attempt INTEGER DEFAULT 1 NOT NULL,
	version INTEGER DEFAULT 1 NOT NULL,
	result_digest VARCHAR(64),
	result_summary JSONB,
	receipt JSONB,
	reconcile_attempts INTEGER DEFAULT 0 NOT NULL,
	error TEXT,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	dispatched_at TIMESTAMP WITH TIME ZONE,
	finished_at TIMESTAMP WITH TIME ZONE,
	deadline_at TIMESTAMP WITH TIME ZONE,
	CONSTRAINT pk_tool_calls PRIMARY KEY (call_id),
	CONSTRAINT fk_tool_calls_run_step FOREIGN KEY(run_id, step_id) REFERENCES run_steps (run_id, step_id) ON DELETE CASCADE,
	CONSTRAINT fk_tool_calls_request FOREIGN KEY(request_namespace, request_id) REFERENCES governance_requests (namespace, request_id),
	CONSTRAINT uq_tool_calls_run_step UNIQUE (run_id, step_id),
	CONSTRAINT uq_tool_calls_run_call UNIQUE (run_id, call_id),
	CONSTRAINT ck_tool_calls_action_fingerprint_format CHECK (action_fingerprint ~ '^[0-9a-f]{64}$'),
	CONSTRAINT ck_tool_calls_intent_sha256_format CHECK (intent_sha256 ~ '^[0-9a-f]{64}$'),
	CONSTRAINT ck_tool_calls_schema_sha256_format CHECK (schema_sha256 ~ '^[0-9a-f]{64}$'),
	CONSTRAINT ck_tool_calls_attempt_min1 CHECK (attempt >= 1),
	CONSTRAINT ck_tool_calls_version_min1 CHECK (version >= 1),
	CONSTRAINT ck_tool_calls_reconcile_attempts_nonneg CHECK (reconcile_attempts >= 0),
	CONSTRAINT fk_tool_calls_run_id_runs FOREIGN KEY(run_id) REFERENCES runs (run_id) ON DELETE CASCADE,
	CONSTRAINT fk_tool_calls_principal_id_governance_principals FOREIGN KEY(principal_id) REFERENCES governance_principals (principal_id),
	CONSTRAINT ck_tool_calls_tool_call_risk CHECK (risk IN ('L0', 'L1', 'L2', 'L3')),
	CONSTRAINT ck_tool_calls_tool_call_status CHECK (status IN ('pending', 'running', 'succeeded', 'failed', 'unknown', 'denied'))
);
CREATE INDEX ix_tool_calls_status_deadline ON tool_calls (status, deadline_at);
    """,
    """
CREATE TABLE approvals (
	approval_id UUID DEFAULT gen_random_uuid() NOT NULL,
	call_id UUID NOT NULL,
	run_id UUID NOT NULL,
	generation INTEGER DEFAULT 1 NOT NULL,
	requester_principal_id TEXT NOT NULL,
	requester_authorization_version INTEGER NOT NULL,
	status VARCHAR(32) DEFAULT 'pending' NOT NULL,
	tool TEXT NOT NULL,
	risk VARCHAR(32) NOT NULL,
	policy_version TEXT NOT NULL,
	schema_sha256 VARCHAR(64) NOT NULL,
	intent_sha256 VARCHAR(64) NOT NULL,
	action_fingerprint VARCHAR(64) NOT NULL,
	impact_summary TEXT NOT NULL,
	resource_scope JSONB DEFAULT '{}'::jsonb NOT NULL,
	target_scope JSONB DEFAULT '{}'::jsonb NOT NULL,
	budget_scope JSONB DEFAULT '{}'::jsonb NOT NULL,
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
	call_deadline_at TIMESTAMP WITH TIME ZONE NOT NULL,
	expected_version INTEGER NOT NULL,
	previous_approval_id UUID,
	renewal_request_id UUID,
	decision_request_id UUID,
	decided_by TEXT,
	decided_at TIMESTAMP WITH TIME ZONE,
	decide_authorization_version INTEGER,
	reason TEXT,
	renewal_count INTEGER DEFAULT 0 NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_approvals PRIMARY KEY (approval_id),
	CONSTRAINT fk_approvals_run_call FOREIGN KEY(run_id, call_id) REFERENCES tool_calls (run_id, call_id) ON DELETE CASCADE,
	CONSTRAINT ck_approvals_intent_sha256_format CHECK (intent_sha256 ~ '^[0-9a-f]{64}$'),
	CONSTRAINT ck_approvals_action_fingerprint_format CHECK (action_fingerprint ~ '^[0-9a-f]{64}$'),
	CONSTRAINT ck_approvals_generation_min1 CHECK (generation >= 1),
	CONSTRAINT ck_approvals_requester_auth_version_min1 CHECK (requester_authorization_version >= 1),
	CONSTRAINT ck_approvals_renewal_count_nonneg CHECK (renewal_count >= 0),
	CONSTRAINT ck_approvals_expected_version_min1 CHECK (expected_version >= 1),
	CONSTRAINT ck_approvals_decided_by_only_decided CHECK (decided_by IS NULL OR status IN ('approved', 'denied')),
	CONSTRAINT fk_approvals_requester_principal_id_governance_principals FOREIGN KEY(requester_principal_id) REFERENCES governance_principals (principal_id),
	CONSTRAINT ck_approvals_approval_status CHECK (status IN ('pending', 'approved', 'denied', 'expired', 'invalidated')),
	CONSTRAINT ck_approvals_approval_risk CHECK (risk IN ('L0', 'L1', 'L2', 'L3')),
	CONSTRAINT fk_approvals_previous_approval_id_approvals FOREIGN KEY(previous_approval_id) REFERENCES approvals (approval_id),
	CONSTRAINT uq_approvals_renewal_request_id UNIQUE (renewal_request_id),
	CONSTRAINT uq_approvals_decision_request_id UNIQUE (decision_request_id),
	CONSTRAINT fk_approvals_decided_by_governance_principals FOREIGN KEY(decided_by) REFERENCES governance_principals (principal_id)
);
CREATE INDEX ix_approvals_status_expires ON approvals (status, expires_at);
CREATE UNIQUE INDEX uq_approvals_pending_call ON approvals (call_id) WHERE status = 'pending';
    """,
    """
CREATE TABLE approval_grants (
	grant_id UUID DEFAULT gen_random_uuid() NOT NULL,
	approval_id UUID NOT NULL,
	call_id UUID NOT NULL,
	run_id UUID NOT NULL,
	generation INTEGER NOT NULL,
	status VARCHAR(32) DEFAULT 'available' NOT NULL,
	intent_sha256 VARCHAR(64) NOT NULL,
	action_fingerprint VARCHAR(64) NOT NULL,
	authorization_version INTEGER NOT NULL,
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
	dispatch_ref TEXT,
	attempts INTEGER DEFAULT 0 NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	bound_at TIMESTAMP WITH TIME ZONE,
	closed_at TIMESTAMP WITH TIME ZONE,
	CONSTRAINT pk_approval_grants PRIMARY KEY (grant_id),
	CONSTRAINT fk_approval_grants_run_call FOREIGN KEY(run_id, call_id) REFERENCES tool_calls (run_id, call_id) ON DELETE CASCADE,
	CONSTRAINT ck_approval_grants_generation_min1 CHECK (generation >= 1),
	CONSTRAINT ck_approval_grants_authorization_version_min1 CHECK (authorization_version >= 1),
	CONSTRAINT ck_approval_grants_attempts_nonneg CHECK (attempts >= 0),
	CONSTRAINT uq_approval_grants_approval_id UNIQUE (approval_id),
	CONSTRAINT fk_approval_grants_approval_id_approvals FOREIGN KEY(approval_id) REFERENCES approvals (approval_id) ON DELETE CASCADE,
	CONSTRAINT ck_approval_grants_grant_status CHECK (status IN ('available', 'bound', 'closed', 'invalidated'))
);
CREATE UNIQUE INDEX uq_approval_grants_open_call ON approval_grants (call_id) WHERE status IN ('available', 'bound');
CREATE INDEX ix_approval_grants_status_expires ON approval_grants (status, expires_at);
    """,
    """
CREATE TABLE run_denials (
	authority_run_id UUID NOT NULL,
	capability_family TEXT NOT NULL,
	denied_run_id UUID NOT NULL,
	approval_id UUID,
	intent_sha256 VARCHAR(64) NOT NULL,
	reason TEXT NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_run_denials PRIMARY KEY (authority_run_id, capability_family),
	CONSTRAINT ck_run_denials_intent_sha256_format CHECK (intent_sha256 ~ '^[0-9a-f]{64}$'),
	CONSTRAINT fk_run_denials_authority_run_id_runs FOREIGN KEY(authority_run_id) REFERENCES runs (run_id),
	CONSTRAINT fk_run_denials_denied_run_id_runs FOREIGN KEY(denied_run_id) REFERENCES runs (run_id),
	CONSTRAINT fk_run_denials_approval_id_approvals FOREIGN KEY(approval_id) REFERENCES approvals (approval_id)
);
    """,
    """
CREATE TABLE governance_effects (
	effect_key TEXT NOT NULL,
	authority_run_id UUID NOT NULL,
	call_id UUID,
	capability_family TEXT NOT NULL,
	status VARCHAR(32) DEFAULT 'open' NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	closed_at TIMESTAMP WITH TIME ZONE,
	CONSTRAINT pk_governance_effects PRIMARY KEY (effect_key),
	CONSTRAINT fk_governance_effects_authority_run_id_runs FOREIGN KEY(authority_run_id) REFERENCES runs (run_id),
	CONSTRAINT fk_governance_effects_call_id_tool_calls FOREIGN KEY(call_id) REFERENCES tool_calls (call_id),
	CONSTRAINT ck_governance_effects_effect_status CHECK (status IN ('open', 'executed', 'not_executed', 'unknown'))
);
CREATE INDEX ix_governance_effects_authority ON governance_effects (authority_run_id, capability_family);
    """,
    """
CREATE TABLE governance_resources (
	resource_kind TEXT NOT NULL,
	resource_id TEXT NOT NULL,
	content_sha256 VARCHAR(64),
	resource_version INTEGER DEFAULT 1 NOT NULL,
	status VARCHAR(32) DEFAULT 'active' NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	tombstoned_at TIMESTAMP WITH TIME ZONE,
	CONSTRAINT pk_governance_resources PRIMARY KEY (resource_kind, resource_id),
	CONSTRAINT ck_governance_resources_resource_version_min1 CHECK (resource_version >= 1),
	CONSTRAINT ck_governance_resources_content_sha256_format CHECK (content_sha256 IS NULL OR content_sha256 ~ '^[0-9a-f]{64}$'),
	CONSTRAINT ck_governance_resources_governance_resource_status CHECK (status IN ('active', 'deleted'))
);
    """,
    """
CREATE TABLE governance_resource_pins (
	pin_id UUID DEFAULT gen_random_uuid() NOT NULL,
	call_id UUID NOT NULL,
	resource_kind TEXT NOT NULL,
	resource_id TEXT NOT NULL,
	content_sha256 VARCHAR(64),
	resource_version INTEGER NOT NULL,
	status VARCHAR(32) DEFAULT 'active' NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	released_at TIMESTAMP WITH TIME ZONE,
	CONSTRAINT pk_governance_resource_pins PRIMARY KEY (pin_id),
	CONSTRAINT fk_governance_pins_resource FOREIGN KEY(resource_kind, resource_id) REFERENCES governance_resources (resource_kind, resource_id),
	CONSTRAINT ck_governance_resource_pins_resource_version_min1 CHECK (resource_version >= 1),
	CONSTRAINT fk_governance_resource_pins_call_id_tool_calls FOREIGN KEY(call_id) REFERENCES tool_calls (call_id) ON DELETE CASCADE,
	CONSTRAINT ck_governance_resource_pins_resource_pin_status CHECK (status IN ('active', 'released'))
);
CREATE UNIQUE INDEX uq_governance_pins_active_call_resource ON governance_resource_pins (call_id, resource_kind, resource_id) WHERE status = 'active';
CREATE INDEX ix_governance_pins_active_resource ON governance_resource_pins (resource_kind, resource_id) WHERE status = 'active';
    """,
    """
CREATE TABLE governance_reconciliations (
	reconciliation_id UUID DEFAULT gen_random_uuid() NOT NULL,
	call_id UUID NOT NULL,
	principal_id TEXT NOT NULL,
	decision TEXT NOT NULL,
	evidence_digest VARCHAR(64) NOT NULL,
	evidence_scope JSONB DEFAULT '{}'::jsonb NOT NULL,
	reason TEXT NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_governance_reconciliations PRIMARY KEY (reconciliation_id),
	CONSTRAINT ck_governance_reconciliations_decision_allowed CHECK (decision IN ('completed', 'not_executed', 'unknown')),
	CONSTRAINT ck_governance_reconciliations_evidence_digest_format CHECK (evidence_digest ~ '^[0-9a-f]{64}$'),
	CONSTRAINT fk_governance_reconciliations_call_id_tool_calls FOREIGN KEY(call_id) REFERENCES tool_calls (call_id) ON DELETE CASCADE,
	CONSTRAINT fk_governance_reconciliations_principal_id_governance_p_ee19 FOREIGN KEY(principal_id) REFERENCES governance_principals (principal_id)
);
CREATE INDEX ix_governance_reconciliations_call ON governance_reconciliations (call_id, created_at);
    """,
    """
CREATE TABLE audit_logs (
	chain_id TEXT NOT NULL,
	seq BIGINT NOT NULL,
	event_type TEXT NOT NULL,
	principal_id TEXT,
	run_id UUID,
	call_id UUID,
	approval_id UUID,
	payload JSONB NOT NULL,
	prev_hash VARCHAR(64) NOT NULL,
	hash VARCHAR(64) NOT NULL,
	canonicalization_version TEXT NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_audit_logs PRIMARY KEY (chain_id, seq),
	CONSTRAINT uq_audit_logs_chain_hash UNIQUE (chain_id, hash),
	CONSTRAINT ck_audit_logs_seq_nonneg CHECK (seq >= 0),
	CONSTRAINT ck_audit_logs_prev_hash_format CHECK (prev_hash ~ '^[0-9a-f]{64}$'),
	CONSTRAINT ck_audit_logs_hash_format CHECK (hash ~ '^[0-9a-f]{64}$')
);
CREATE INDEX ix_audit_logs_chain_created ON audit_logs (chain_id, created_at);
    """,
    """
CREATE TABLE audit_heads (
	chain_id TEXT NOT NULL,
	seq BIGINT NOT NULL,
	hash VARCHAR(64) NOT NULL,
	anchored_seq BIGINT DEFAULT 0 NOT NULL,
	anchored_hash VARCHAR(64),
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_audit_heads PRIMARY KEY (chain_id),
	CONSTRAINT ck_audit_heads_seq_nonneg CHECK (seq >= 0),
	CONSTRAINT ck_audit_heads_anchored_seq_range CHECK (anchored_seq >= 0 AND anchored_seq <= seq),
	CONSTRAINT ck_audit_heads_hash_format CHECK (hash ~ '^[0-9a-f]{64}$'),
	CONSTRAINT ck_audit_heads_anchored_hash_format CHECK (anchored_hash IS NULL OR anchored_hash ~ '^[0-9a-f]{64}$')
);
    """,
    """
CREATE TABLE audit_anchor_jobs (
	job_id UUID DEFAULT gen_random_uuid() NOT NULL,
	chain_id TEXT NOT NULL,
	seq BIGINT NOT NULL,
	head_hash VARCHAR(64) NOT NULL,
	status VARCHAR(32) DEFAULT 'pending' NOT NULL,
	idempotency_key TEXT NOT NULL,
	receipt JSONB,
	error TEXT,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	signed_at TIMESTAMP WITH TIME ZONE,
	CONSTRAINT pk_audit_anchor_jobs PRIMARY KEY (job_id),
	CONSTRAINT ck_audit_anchor_jobs_seq_nonneg CHECK (seq >= 0),
	CONSTRAINT ck_audit_anchor_jobs_head_hash_format CHECK (head_hash ~ '^[0-9a-f]{64}$'),
	CONSTRAINT ck_audit_anchor_jobs_audit_anchor_job_status CHECK (status IN ('pending', 'signed', 'failed')),
	CONSTRAINT uq_audit_anchor_jobs_idempotency_key UNIQUE (idempotency_key)
);
CREATE INDEX ix_audit_anchor_jobs_status ON audit_anchor_jobs (status, created_at);
    """,
)

AUDIT_FUNCTIONS = (
    'CREATE EXTENSION IF NOT EXISTS pgcrypto',
    "\n    CREATE OR REPLACE FUNCTION ft_audit_material(\n        p_chain_id text,\n        p_canonicalization_version text,\n        p_seq bigint,\n        p_prev_hash text,\n        p_event_type text,\n        p_payload jsonb\n    ) RETURNS text LANGUAGE sql IMMUTABLE AS $$\n        SELECT encode(\n            digest(\n                convert_to(\n                    'fintrace-audit-v1' || chr(31) || p_chain_id || chr(31) ||\n                    p_canonicalization_version || chr(31) || p_seq::text || chr(31) ||\n                    p_prev_hash || chr(31) || p_event_type || chr(31) || p_payload::text,\n                    'UTF8'\n                ),\n                'sha256'\n            ),\n            'hex'\n        )\n    $$\n    ",
    "\n    CREATE OR REPLACE FUNCTION ft_audit_logs_guard() RETURNS trigger LANGUAGE plpgsql AS $$\n    BEGIN\n        IF TG_OP <> 'INSERT' THEN\n            RAISE EXCEPTION 'audit_logs is append-only';\n        END IF;\n        IF coalesce(current_setting('fintrace.audit_internal', true), '') <> 'on' THEN\n            RAISE EXCEPTION 'audit_logs can only be appended through ft_audit_append';\n        END IF;\n        RETURN NEW;\n    END $$\n    ",
    "\n    CREATE OR REPLACE FUNCTION ft_audit_heads_guard() RETURNS trigger LANGUAGE plpgsql AS $$\n    BEGIN\n        IF NEW.chain_id IS DISTINCT FROM OLD.chain_id THEN\n            RAISE EXCEPTION 'audit chain id is immutable';\n        END IF;\n        IF NEW.seq IS DISTINCT FROM OLD.seq OR NEW.hash IS DISTINCT FROM OLD.hash THEN\n            IF coalesce(current_setting('fintrace.audit_internal', true), '') <> 'on'\n               OR NEW.seq <> OLD.seq + 1 THEN\n                RAISE EXCEPTION 'audit head can only advance by one through ft_audit_append';\n            END IF;\n        END IF;\n        IF NEW.anchored_seq IS DISTINCT FROM OLD.anchored_seq\n           OR NEW.anchored_hash IS DISTINCT FROM OLD.anchored_hash THEN\n            IF coalesce(current_setting('fintrace.anchor_internal', true), '') <> 'on' THEN\n                RAISE EXCEPTION 'audit anchor fields can only be advanced by the anchor process';\n            END IF;\n            IF NEW.anchored_seq < OLD.anchored_seq THEN\n                RAISE EXCEPTION 'audit anchor sequence cannot decrease';\n            END IF;\n        END IF;\n        RETURN NEW;\n    END $$\n    ",
    "\n    CREATE OR REPLACE FUNCTION ft_audit_genesis(p_chain_id text) RETURNS void LANGUAGE plpgsql AS $$\n    DECLARE\n        v_payload jsonb;\n        v_hash text;\n    BEGIN\n        IF EXISTS (SELECT 1 FROM audit_heads WHERE chain_id = p_chain_id) THEN\n            RETURN;\n        END IF;\n        v_payload := jsonb_build_object(\n            'chain_id', p_chain_id,\n            'domain', 'fintrace-audit-v1',\n            'schema', 'audit-chain-v1'\n        );\n        v_hash := ft_audit_material(\n            p_chain_id, 'audit-canon-v1', 0, repeat('0', 64), 'genesis', v_payload\n        );\n        PERFORM set_config('fintrace.audit_internal', 'on', true);\n        INSERT INTO audit_logs(\n            chain_id, seq, event_type, payload, prev_hash, hash, canonicalization_version\n        ) VALUES (\n            p_chain_id, 0, 'genesis', v_payload, repeat('0', 64), v_hash, 'audit-canon-v1'\n        );\n        INSERT INTO audit_heads(chain_id, seq, hash) VALUES (p_chain_id, 0, v_hash);\n        PERFORM set_config('fintrace.audit_internal', 'off', true);\n    EXCEPTION WHEN OTHERS THEN\n        PERFORM set_config('fintrace.audit_internal', 'off', true);\n        RAISE;\n    END $$\n    ",
    "\n    CREATE OR REPLACE FUNCTION ft_audit_append(\n        p_chain_id text,\n        p_event_type text,\n        p_principal_id text DEFAULT NULL,\n        p_run_id uuid DEFAULT NULL,\n        p_call_id uuid DEFAULT NULL,\n        p_approval_id uuid DEFAULT NULL,\n        p_payload jsonb DEFAULT '{}'::jsonb,\n        p_canonicalization_version text DEFAULT 'audit-canon-v1'\n    ) RETURNS TABLE(out_seq bigint, out_hash text) LANGUAGE plpgsql AS $$\n    DECLARE\n        v_head audit_heads%ROWTYPE;\n        v_seq bigint;\n        v_hash text;\n    BEGIN\n        SELECT * INTO v_head FROM audit_heads WHERE chain_id = p_chain_id FOR UPDATE;\n        IF NOT FOUND THEN\n            RAISE EXCEPTION 'audit chain % has no genesis', p_chain_id;\n        END IF;\n        v_seq := v_head.seq + 1;\n        v_hash := ft_audit_material(\n            p_chain_id, p_canonicalization_version, v_seq, v_head.hash, p_event_type, p_payload\n        );\n        PERFORM set_config('fintrace.audit_internal', 'on', true);\n        INSERT INTO audit_logs(\n            chain_id, seq, event_type, principal_id, run_id, call_id, approval_id,\n            payload, prev_hash, hash, canonicalization_version\n        ) VALUES (\n            p_chain_id, v_seq, p_event_type, p_principal_id, p_run_id, p_call_id, p_approval_id,\n            p_payload, v_head.hash, v_hash, p_canonicalization_version\n        );\n        UPDATE audit_heads\n           SET seq = v_seq, hash = v_hash, updated_at = clock_timestamp()\n         WHERE chain_id = p_chain_id;\n        PERFORM set_config('fintrace.audit_internal', 'off', true);\n        RETURN QUERY SELECT v_seq, v_hash;\n    EXCEPTION WHEN OTHERS THEN\n        PERFORM set_config('fintrace.audit_internal', 'off', true);\n        RAISE;\n    END $$\n    ",
)

AUDIT_TRIGGERS = (
    'DROP TRIGGER IF EXISTS tr_audit_logs_append_only ON audit_logs',
    '\n    CREATE TRIGGER tr_audit_logs_append_only\n        BEFORE INSERT OR UPDATE OR DELETE ON audit_logs\n        FOR EACH ROW EXECUTE FUNCTION ft_audit_logs_guard()\n    ',
    'DROP TRIGGER IF EXISTS tr_audit_heads_guard ON audit_heads',
    '\n    CREATE TRIGGER tr_audit_heads_guard\n        BEFORE UPDATE ON audit_heads\n        FOR EACH ROW EXECUTE FUNCTION ft_audit_heads_guard()\n    ',
)

# ORM 里保留了这些列注释；迁移必须落同样的 comment，否则 autogenerate 每次
# 都会产生“假 diff”，让真正的 schema 漂移淹没在噪声里。
COLUMN_COMMENTS = (
    ("audit_logs", "seq", "0 为 genesis"),
    (
        "governance_principals",
        "token_sha256",
        "操作者令牌的 SHA-256 小写十六进制；明文只由操作者持有",
    ),
    ("governance_requests", "intent_sha256", "完整规范化意图"),
    (
        "governance_requests",
        "intent_preview",
        "脱敏参数投影；完整参数在 run_steps.canonical_args",
    ),
    ("runs", "kind", "linear_audit / due_diligence；P6 增加专用 governed_tools"),
    (
        "runs",
        "principal_id",
        "P6 治理动作的所属主体；历史 P4 run 为 NULL，不能冒认为当前用户",
    ),
    (
        "runs",
        "authority_run_id",
        "服务端固定的拒绝/未决效果继承范围；模型不能自报 parent/authority",
    ),
    (
        "tool_calls",
        "action_fingerprint",
        "P4 稳定动作四元组派生的请求指纹",
    ),
)


def upgrade() -> None:
    # pgcrypto 只用于 sha256；扩展本身在 public schema，函数在当前 schema。
    for statement in AUDIT_FUNCTIONS[:1]:
        op.execute(statement)
    for statement in PRINCIPAL_DDL:
        op.execute(statement)
    op.add_column("runs", sa.Column("principal_id", sa.Text(), nullable=True))
    op.add_column("runs", sa.Column("authority_run_id", UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(
        "fk_runs_principal_id_governance_principals",
        "runs",
        "governance_principals",
        ["principal_id"],
        ["principal_id"],
    )
    op.create_foreign_key(
        "fk_runs_authority_run_id_runs",
        "runs",
        "runs",
        ["authority_run_id"],
        ["run_id"],
    )
    op.drop_constraint(op.f("ck_runs_goal_by_kind"), "runs", type_="check")
    op.create_check_constraint(
        "goal_by_kind",
        "runs",
        "(kind IN ('linear_audit', 'governed_tools') AND goal IS NULL "
        "AND goal_locked_at IS NULL AND goal_sha256 IS NULL) "
        "OR (kind = 'due_diligence' AND goal IS NOT NULL AND jsonb_typeof(goal) = 'object')",
    )
    op.create_check_constraint(
        "principal_only_governed",
        "runs",
        "principal_id IS NULL OR kind = 'governed_tools'",
    )
    for statement in GOVERNANCE_DDL:
        op.execute(statement)
    for table, column, comment in COLUMN_COMMENTS:
        op.execute(f'COMMENT ON COLUMN "{table}"."{column}" IS {comment!r}')
    for statement in AUDIT_FUNCTIONS[1:]:
        op.execute(statement)
    for statement in AUDIT_TRIGGERS:
        op.execute(statement)
    op.execute("SELECT ft_audit_genesis('governance')")


def downgrade() -> None:
    bind = op.get_bind()
    for table in GOVERNANCE_TABLES:
        if bind.execute(sa.text(f'SELECT EXISTS(SELECT 1 FROM "{table}")')).scalar():
            raise RuntimeError(
                "P6 downgrade requires empty governance storage; archive audit/approvals explicitly first"
            )
    for trigger, table in (
        ("tr_audit_logs_append_only", "audit_logs"),
        ("tr_audit_heads_guard", "audit_heads"),
    ):
        op.execute(f"DROP TRIGGER IF EXISTS {trigger} ON {table}")
    for function in (
        "ft_audit_append",
        "ft_audit_genesis",
        "ft_audit_heads_guard",
        "ft_audit_logs_guard",
        "ft_audit_material",
    ):
        op.execute(f"DROP FUNCTION IF EXISTS {function}()")
    op.drop_constraint(op.f("ck_runs_principal_only_governed"), "runs", type_="check")
    op.drop_constraint(op.f("ck_runs_goal_by_kind"), "runs", type_="check")
    op.create_check_constraint(
        "goal_by_kind",
        "runs",
        "(kind = 'linear_audit' AND goal IS NULL "
        "AND goal_locked_at IS NULL AND goal_sha256 IS NULL) "
        "OR (kind = 'due_diligence' AND goal IS NOT NULL AND jsonb_typeof(goal) = 'object')",
    )
    op.drop_constraint("fk_runs_authority_run_id_runs", "runs", type_="foreignkey")
    op.drop_constraint(
        "fk_runs_principal_id_governance_principals", "runs", type_="foreignkey"
    )
    op.drop_column("runs", "authority_run_id")
    op.drop_column("runs", "principal_id")
    for table in reversed(GOVERNANCE_TABLES):
        op.execute(f'DROP TABLE "{table}"')
