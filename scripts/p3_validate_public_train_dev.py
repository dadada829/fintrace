"""核验公开 160 题草案与批准真值；来源检查不产生检索成绩或独立复核收据。"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from scripts.p3_build_guideline_pilot import encoded, signature
from scripts.p3_build_public_train_dev import GUIDE_HASH, QUOTAS, preregistered
from scripts.p3_evidence_match import (
    MatchCandidate,
    SourceCatalog,
    SourceReference,
    covers,
    parse_number,
)
from scripts.p3_gold_contract import (
    Case,
    EvidenceGroup,
    GoldManifest,
    canonical_sha256,
    content_sha256,
)
from scripts.p3_quote_contract import load_frozen_contract

FILES = {
    "gold.json",
    "gold.access.json",
    "sources.json",
    "draft.json",
    "guide.md",
    "guide.snapshot.md",
    "review.md",
    "continuation-addendum.md",
}
FALSE_FLAGS = (
    "independent_review_complete",
    "corpus_binding_verified",
    "formal_acceptance",
    "task4_formal_ready",
    "holdout_body_read",
)


def source_candidate(
    item: Case,
    group: EvidenceGroup,
    catalog: SourceCatalog,
    *,
    omitted: set[str] | None = None,
) -> MatchCandidate:
    """给予已核对原文的来源完整性探针；不执行生产检索或排名。"""
    return MatchCandidate(
        candidate_id="public-source-audit",
        catalog_sha256=catalog.fingerprint,
        parser_version=catalog.parser_version,
        locator_version="locator-v1",
        normalization_version="quote-norm-v1",
        space=group.space,
        table_kind="row" if group.space == "table" else None,
        references=[
            SourceReference(unit_key=u.key, quote=u.quote)
            for u in catalog.units
            if u.document_id in item.allowed_document_ids and u.key not in (omitted or set())
        ],
        fact=next((a.fact for a in item.answer_slots or [] if a.fact), None)
        if group.space == "fact"
        else None,
        calculation=next((a for a in item.answer_slots or [] if a.calculation), None)
        if group.space == "calc"
        else None,
    )


def check_packet(packet: Path) -> tuple[GoldManifest, SourceCatalog, dict[str, Any]]:
    """先检查固定包与状态，任何漂移在原文读取前拒绝。"""
    request = json.loads((packet / "review-request.json").read_bytes())
    if (
        set(request["files"]) != FILES
        or request["status"] != "pending"
        or request["questions"] != 160
        or request["new_questions"] != 110
        or request["reused_reviewed_questions"] != 50
        or request["independent_review_complete"] is not False
        or request["formal_acceptance"] is not False
    ):
        raise ValueError("只能核验固定的 160 题待复核草案")
    for name, digest in request["files"].items():
        path = packet / name
        if path.is_symlink() or content_sha256(path.read_bytes()) != digest:
            raise ValueError("公开题集文件摘要漂移：" + name)
    if canonical_sha256(request["files"]) != request["artifact_sha256"]:
        raise ValueError("公开题集包摘要漂移")
    gold = GoldManifest.model_validate_json((packet / "gold.json").read_bytes())
    catalog = SourceCatalog.model_validate_json((packet / "sources.json").read_bytes())
    draft = json.loads((packet / "draft.json").read_bytes())
    access = json.loads((packet / "gold.access.json").read_bytes())
    if (
        gold.purpose != "pilot"
        or len(gold.cases) != 160
        or gold.negative_controls
        or len({signature(c) for c in gold.cases}) != 160
        or any(d.exposure != "seen" or d.split not in ("train", "dev") for d in gold.documents)
        or any(c.binding.state != "unbound" for c in gold.cases)
        or catalog.documents != gold.documents
        or any(Counter(c.kind for c in gold.cases if c.split == s) != q for s, q in QUOTAS.items())
        or draft["status"] != "pending_independent_review"
        or any(draft[k] is not False for k in FALSE_FLAGS)
        or access["visibility"] != "public_train_dev"
        or access["prepared_by"] != "engineer"
        or access["artifact_sha256"] != content_sha256((packet / "gold.json").read_bytes())
        or content_sha256((packet / "guide.snapshot.md").read_bytes()) != GUIDE_HASH
    ):
        raise ValueError("公开 160 题身份、配额或复核边界不符")
    return gold, catalog, draft


def validate(root: Path, packet: Path) -> dict[str, Any]:
    gold, catalog, draft = check_packet(packet)
    p2, plan, documents, _ = preregistered(root)
    quote = load_frozen_contract()
    if (
        gold.documents != documents
        or draft["document_plan_sha256"] != plan.fingerprint
        or draft["quote_contract_sha256"] != quote["contract_sha256"]
        or draft["p2_consumption_sha256"]
        != content_sha256(
            (root / "docs/reviews/p2-core-v5-first-run/consumption.json").read_bytes()
        )
    ):
        raise ValueError("文档/消费链/冻结规则未绑定草案")
    pilot = GoldManifest.model_validate_json(
        (root / "docs/evaluation/p3/guideline-pilot-50-draft-v1/gold.json").read_bytes()
    )
    if gold.cases[:50] != pilot.cases:
        raise ValueError("已批准的原 50 题发生漂移")
    old = GoldManifest.model_validate_json(
        (root / "backend/tests/fixtures/p3/public-gold-v2.json").read_bytes()
    )
    if {signature(c) for c in gold.cases} & {signature(c) for c in old.cases}:
        raise ValueError("不能重用原七题扩大分母")
    p2_docs = {d["document_id"]: d for d in p2["documents"]}
    for doc in gold.documents:
        path = root / p2_docs[doc.document_id]["artifact"]["path"]
        if (
            path.is_symlink()
            or not path.resolve().is_relative_to(root.resolve())
            or content_sha256(path.read_bytes()) != doc.source_sha256
        ):
            raise ValueError("原文路径或摘要不符：" + doc.document_id)
    rows = {r["case_id"]: r for r in p2["facts"]}
    inputs_checked = 0
    results: list[dict[str, Any]] = []
    for item in gold.cases:
        trace = [rows[key] for key in draft["numeric_truth_trace"].get(item.gold_id, [])]
        if len(trace) != len(item.financial_identities):
            raise ValueError("批准事实输入追溯不完整")
        for identity, row in zip(item.financial_identities, trace, strict=True):
            fields = identity.model_dump(mode="json")
            if any(fields[k] != row[k] for k in row if k in fields):
                raise ValueError("批准财务身份不一致")
            sources = [
                s
                for s in item.sources()
                if (
                    s.locator.kind == "table_cell"
                    and s.locator.model_dump(mode="json", exclude={"kind", "source_anchor"})
                    == row["sources"][0]
                )
            ]
            if not sources or any(
                parse_number(s.quote) != parse_number(row["value"]) for s in sources
            ):
                raise ValueError("批准原格/金额不一致")
            for slot in item.answer_slots or []:
                truths = (
                    [slot.fact]
                    if slot.fact
                    else slot.calculation.inputs
                    if slot.calculation
                    else []
                )
                if any(t.identity == identity and t.value != row["value"] for t in truths):
                    raise ValueError("批准数值真值不一致")
            inputs_checked += 1
        for evidence in item.evidence_groups:
            result = covers(
                source_candidate(item, evidence, catalog),
                evidence,
                case=item,
                catalog=catalog,
            )
            results.append(
                {
                    "gold_id": item.gold_id,
                    "group_id": evidence.group_id,
                    "hit": result.hit,
                    "reason": result.reason,
                }
            )
    passed = sum(r["hit"] for r in results)
    request = json.loads((packet / "review-request.json").read_bytes())
    return {
        "schema_version": "p3-public-source-audit-v1",
        "artifact_sha256": request["artifact_sha256"],
        "questions": len(gold.cases),
        "split_types": {
            s: dict(Counter(c.kind for c in gold.cases if c.split == s)) for s in QUOTAS
        },
        "required_groups": len(results),
        "source_groups_passed": passed,
        "source_groups_failed": len(results) - passed,
        "numeric_truth_inputs": inputs_checked,
        "source_documents_hash_verified": len(documents),
        "source_units": len(catalog.units),
        "html_producer_quote_differences": draft["html_producer_quote_differences"],
        "pdf_continuation_proofs": draft["pdf_continuation_proofs"],
        "previous_seven_equivalent_cases": 0,
        "reviewed_pilot_cases_unchanged": 50,
        "source_contract_passed": passed == len(results),
        "results": results,
        **dict.fromkeys(FALSE_FLAGS, False),
        "retrieval_executed": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packet-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("不覆盖既有核验证据")
    result = validate(ROOT, args.packet_dir)
    with args.output.open("xb") as stream:
        stream.write(encoded(result))
    print(json.dumps({k: v for k, v in result.items() if k != "results"}, ensure_ascii=False))
    return 0 if result["source_contract_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
