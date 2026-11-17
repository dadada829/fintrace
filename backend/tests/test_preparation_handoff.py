import base64
from datetime import UTC, date, datetime
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)

from app.preparation.catalog import (
    Candidate,
    FileRef,
    ProductionRef,
    SourceEnvironmentSpec,
    SourceRegistration,
)
from app.preparation.handoff import (
    HandoffPayload,
    append_signed_entry,
    read_manifest,
    sign_payload,
)
from app.runs.isolation import EnvironmentBinding
from tests.test_p5_business import inputs


def signed_fixture():
    bundle = inputs()
    docs = {doc.doc_id: doc for doc in bundle.target.snapshot.analysis.documents}
    binding = EnvironmentBinding(
        purpose="p4-retrieval-readonly",
        host="readonly.example",
        port=5432,
        database="fintrace_readonly",
        role="fintrace_reader",
        schema_name="public",
        search_path=["public"],
        forbidden_databases=["fintrace"],
        schema_sha256="a" * 64,
        tables={"documents": "b" * 64},
        migration_revisions=["20261116_1200"],
    )
    fact_job_id = uuid4()
    source = SourceRegistration(
        environments=(
            SourceEnvironmentSpec(
                binding=binding,
                dsn_env="ADR0074_READONLY_DSN",
                parser_versions={doc_id: doc.parser_version for doc_id, doc in docs.items()},
            ),
        ),
        snapshot_binding=binding.fingerprint,
    )
    doc_id, doc = next(iter(docs.items()))
    candidate = Candidate(
        candidate_id=f"handoff-{uuid4()}",
        issuer="sec-cik:320193",
        subject_name="Apple Inc.",
        fiscal_year=2025,
        target_end=date(2025, 9, 27),
        available_at=datetime(2026, 1, 1, tzinfo=UTC),
        inputs=FileRef(path="inputs.json", sha256="c" * 64),
        sources=source,
        production_jobs={
            doc_id: ProductionRef(
                job_id=fact_job_id,
                producer_version="facts-v1",
                producer_sha256="d" * 64,
            )
            for doc_id in docs
        },
    )
    payload = HandoffPayload(
        batch_id="readonly-batch-1",
        preparation_id=uuid4(),
        acquisition_id=uuid4(),
        acquisition_request_id=uuid4(),
        doc_id=doc_id,
        file_sha256=doc.file_sha256,
        fact_job_id=fact_job_id,
        producer_version="facts-v1",
        producer_sha256="d" * 64,
        source_snapshot_sha256="e" * 64,
        readonly_binding_fingerprint=binding.fingerprint,
        candidate=candidate,
        issued_at=datetime.now(UTC),
    )
    private = Ed25519PrivateKey.generate()
    private_b64 = base64.b64encode(
        private.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
    ).decode("ascii")
    public_b64 = base64.b64encode(
        private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    ).decode("ascii")
    return payload, private_b64, public_b64


def test_signed_handoff_manifest_accepts_valid_entry_and_rejects_wrong_key(tmp_path):
    payload, private_b64, public_b64 = signed_fixture()
    entry = sign_payload(payload, private_b64)
    path = tmp_path / "handoffs.jsonl"
    append_signed_entry(path, entry, public_b64)

    assert read_manifest(path, public_b64) == (entry,)
    _, _, wrong_public_b64 = signed_fixture()
    with pytest.raises(ValueError, match="第 1 行无效"):
        read_manifest(path, wrong_public_b64)


def test_signed_handoff_detects_payload_tampering_and_duplicate_task(tmp_path):
    payload, private_b64, public_b64 = signed_fixture()
    entry = sign_payload(payload, private_b64)
    path = tmp_path / "handoffs.jsonl"
    append_signed_entry(path, entry, public_b64)
    tampered = entry.model_copy(
        update={"payload": entry.payload.model_copy(update={"batch_id": "changed"})}
    )
    path.write_text(tampered.model_dump_json() + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="第 1 行无效"):
        read_manifest(path, public_b64)

    path.unlink()
    append_signed_entry(path, entry, public_b64)
    with pytest.raises(ValueError, match="已有"):
        append_signed_entry(path, entry, public_b64)
