"""只读审查现有契约及真实归档；不构造尚未实现的 v3，不连接外部服务。"""

# ruff: noqa: E402, T201
import ast
import hashlib
import json
import runpy
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))

from app.diligence.contracts import DocumentRef, SourceEnvironment
from app.diligence.inputs import ReportingProfile


def read(relative):
    return (ROOT / relative).read_bytes()


def check():
    analysis_path = "backend/app/diligence/analysis.py"
    analysis_raw = read(analysis_path)
    analysis_tree = ast.parse(analysis_raw.decode())
    branch = next(
        node
        for node in ast.walk(analysis_tree)
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "disclose_validation" for t in node.targets)
    )
    comparison = branch.value
    if (
        not isinstance(comparison, ast.Compare)
        or len(comparison.ops) != 1
        or not isinstance(comparison.ops[0], ast.Eq)
        or not isinstance(comparison.comparators[0], ast.Constant)
        or ast.unparse(comparison.left) != "inputs.schema_version"
    ):
        raise ValueError("实际版本分支已改变，需要重新审查")
    versions = [f"p5-diligence-inputs-v{i}" for i in (1, 2, 3)]
    source_checks = {}
    inputs_tree = ast.parse(read("backend/app/diligence/inputs.py").decode())
    for node in ast.walk(inputs_tree):
        if (
            isinstance(node, ast.Call)
            and ast.unparse(node.func) == "self.resources.check"
            and len(node.args) == 2
            and isinstance(node.args[0], ast.Constant)
        ):
            source_checks[node.args[0].value] = ast.unparse(node.args[1])
    store_raw = read("backend/app/diligence/store.py")
    store_tree = ast.parse(store_raw.decode())
    register = next(
        node
        for node in store_tree.body
        if isinstance(node, ast.AsyncFunctionDef) and node.name == "register_inputs"
    )
    reader = json.loads(
        read("docs/review/2026-10-28-p5-r10-profile-runtime-v2-evidence/reader-verification.json")
    )
    legacy_path = (
        ROOT / "docs/review/2026-10-28-p5-r10-profile-source-contract-evidence/probe_legacy.py"
    )
    legacy = runpy.run_path(str(legacy_path))["probe"]()
    if legacy != json.loads(legacy_path.with_name("legacy-contract-probe.json").read_bytes()):
        raise ValueError("真实快照工程探针与冻结结果不符")
    return {
        "scope": "adr_review_of_existing_code_not_v3_implementation_acceptance",
        "proposal_before_review_sha256": hashlib.sha256(
            (BASE / "proposal-before-review.md").read_bytes()
        ).hexdigest(),
        "analysis_source_sha256": hashlib.sha256(analysis_raw).hexdigest(),
        "version_branch_line": branch.lineno,
        "version_branch_expression": ast.unparse(comparison),
        "prospective_branch_evaluation_only_not_v3_validation": {
            version: version == comparison.comparators[0].value for version in versions
        },
        "profile_fields": list(ReportingProfile.model_fields),
        "source_environment_fields": list(SourceEnvironment.model_fields),
        "financial_document_source_kinds": DocumentRef.model_json_schema()["properties"][
            "source_kind"
        ]["enum"],
        "resource_checks": source_checks,
        "registration_source_sha256": hashlib.sha256(store_raw).hexdigest(),
        "registration_top_level_guards": [
            ast.unparse(node.test) for node in register.body if isinstance(node, ast.If)
        ],
        "existing_reader_archive": {
            "sources": len(reader["sources"]),
            "per_issuer": dict(sorted(Counter(s["ticker"] for s in reader["sources"]).items())),
            "source_kind_counts": reader["source_kind_counts"],
            "xml_fields": reader["xml_field_blocks_verified"],
            "original_bytes": reader["original_bytes_verified"],
            "new_human_decisions": reader["new_human_decisions"],
            "full_profile_receipt_issued": reader["full_profile_receipt_issued"],
        },
        "legacy_probe": legacy,
        "database_calls": 0,
        "http_calls": 0,
        "model_calls": 0,
    }


if __name__ == "__main__":
    result = check()
    raw = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()
    output = BASE / "contract-review.json"
    if output.exists():
        if output.read_bytes() != raw:
            raise ValueError("契约审查快照已变化，不能覆盖历史输出")
    else:
        output.write_bytes(raw)
    print(raw.decode())
