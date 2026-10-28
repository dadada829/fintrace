"""验证既有真实快照身份，并报告多来源画像尚未绑定的部分。"""

# ruff: noqa: E402, T201
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
from app.diligence.contracts import SnapshotArtifact

BASE = Path(__file__).resolve().parent


def audit():
    dossiers = json.loads((BASE / "profile-review-dossiers.json").read_bytes())
    catalog = json.loads((BASE / "source-catalog.json").read_bytes())
    result = []
    for dossier in dossiers:
        ticker = dossier["ticker"]
        relative = (
            "docs/review/2026-10-25-p5-r10-admission-evidence/artifacts/snapshot.json"
            if ticker == "RBRK"
            else (
                "docs/review/2026-10-25-p5-r10-peer-admission-evidence/"
                f"artifacts/{ticker}/snapshot.json"
            )
        )
        path = ROOT / relative
        artifact = SnapshotArtifact.model_validate_json(path.read_bytes())
        expected = dossier["annual_runtime_identity"]
        documents = artifact.snapshot.analysis.documents
        if (
            str(artifact.snapshot.analysis.entity_id) != dossier["entity_id"]
            or artifact.snapshot_sha256 != expected["snapshot_sha256"]
            or not any(
                str(d.doc_id) == expected["source_doc_id"]
                and d.file_sha256 == expected["source_file_sha256"]
                for d in documents
            )
        ):
            raise ValueError("运行快照与年度真实身份不一致")
        bound = {d.file_sha256 for d in documents}
        missing = [
            r["key"] for r in catalog if r["ticker"] == ticker and r["source_sha256"] not in bound
        ]
        result.append(
            {
                "ticker": ticker,
                "snapshot_path": relative,
                "artifact_file_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "snapshot_sha256": artifact.snapshot_sha256,
                "entity_id": dossier["entity_id"],
                "runtime_document_ids": [str(d.doc_id) for d in documents],
                "validated_snapshot_facts": len(artifact.snapshot.facts),
                "control_source_keys_missing_from_snapshot": missing,
                "annual_identity_verified": True,
                "full_profile_runtime_binding_complete": not missing,
                "complete_profile_available_on": None,
                "receipt_issued": False,
            }
        )
    return {
        "cases": result,
        "snapshot_identities_verified": len(result),
        "full_profile_runtime_bindings_complete": sum(
            r["full_profile_runtime_binding_complete"] for r in result
        ),
        "database_calls": 0,
        "model_calls": 0,
        "scope": "archived_runtime_artifacts_not_live_database_readback",
    }


if __name__ == "__main__":
    data = (json.dumps(audit(), ensure_ascii=False, indent=2) + "\n").encode()
    path = BASE / "runtime-binding-audit.json"
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError("冻结运行身份审计变化")
    else:
        path.write_bytes(data)
    print("四案年度运行身份已核对；完整画像来源绑定保持未完成")
