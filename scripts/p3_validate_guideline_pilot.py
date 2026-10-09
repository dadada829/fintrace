"""验证公开 50 题草案的摘要和原文证据；不签发独立复核收据或检索成绩。"""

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

from scripts.p3_build_guideline_pilot import DOCS, P2_HASH, QUOTAS, encoded, signature
from scripts.p3_evidence_match import MatchCandidate, SourceCatalog, SourceReference, covers
from scripts.p3_gold_contract import GoldManifest, canonical_sha256, content_sha256

FILES = {"gold.json", "gold.access.json", "sources.json", "draft.json", "guide.md", "review.md"}


def validate(root: Path, packet: Path) -> dict[str, Any]:
    request = json.loads((packet / "review-request.json").read_bytes())
    if set(request["files"]) != FILES or request["status"] != "pending":
        raise ValueError("只能核验固定公开草案文件，不能冒充 reviewed 收据")
    for name, digest in request["files"].items():
        path = packet / name
        if path.is_symlink() or content_sha256(path.read_bytes()) != digest:
            raise ValueError("试点文件摘要漂移：" + name)
    if canonical_sha256(request["files"]) != request["artifact_sha256"]:
        raise ValueError("试点包摘要漂移")
    gold = GoldManifest.model_validate(json.loads((packet / "gold.json").read_bytes()))
    catalog = SourceCatalog.model_validate(json.loads((packet / "sources.json").read_bytes()))
    draft = json.loads((packet / "draft.json").read_bytes())
    access = json.loads((packet / "gold.access.json").read_bytes())
    if (
        gold.purpose != "pilot"
        or len(gold.cases) != 50
        or Counter(c.kind for c in gold.cases) != QUOTAS
        or {d.document_id for d in gold.documents} != set(DOCS)
        or any(d.split != "train" or d.exposure != "seen" for d in gold.documents)
        or any(c.split != "train" or c.binding.state != "unbound" for c in gold.cases)
        or gold.negative_controls
        or catalog.documents != gold.documents
        or access["visibility"] != "public_train_dev"
        or access["artifact_sha256"] != content_sha256((packet / "gold.json").read_bytes())
        or draft["status"] != "pending_independent_review"
        or any(
            draft[k] is not False
            for k in (
                "independent_review_complete",
                "corpus_binding_verified",
                "formal_acceptance",
                "task4_formal_ready",
            )
        )
    ):
        raise ValueError("50 题公开 Train 试点身份或状态不一致")
    signatures = {signature(c) for c in gold.cases}
    previous = GoldManifest.model_validate(
        json.loads((root / "backend/tests/fixtures/p3/public-gold-v2.json").read_bytes())
    )
    if len(signatures) != 50 or signatures & {signature(c) for c in previous.cases}:
        raise ValueError("试点存在等义题或重用了原公开七题")
    p2_raw = (root / "docs/reviews/p2-core-labels-v5/manifest.json").read_bytes()
    if content_sha256(p2_raw) != P2_HASH:
        raise ValueError("冻结 P2 真值漂移")
    p2 = json.loads(p2_raw)
    facts = {r["case_id"]: r for r in p2["facts"]}
    documents = {d["document_id"]: d for d in p2["documents"]}
    for doc in gold.documents:
        source = root / documents[doc.document_id]["artifact"]["path"]
        if source.is_symlink() or content_sha256(source.read_bytes()) != doc.source_sha256:
            raise ValueError("原文文件摘要漂移：" + doc.document_id)
    results: list[dict[str, Any]] = []
    truth_checks = 0
    for item in gold.cases:
        inputs = [
            truth
            for answer in item.answer_slots or []
            for truth in (
                [answer.fact]
                if answer.fact
                else answer.calculation.inputs
                if answer.calculation
                else []
            )
        ]
        expected_rows = [facts[key] for key in draft["numeric_truth_trace"].get(item.gold_id, [])]
        # Table 不输出数值，但仍与批准的身份及原格严格对应。
        if len(expected_rows) != len(item.financial_identities):
            raise ValueError("批准真值的逐输入追溯不完整")
        for identity, row in zip(item.financial_identities, expected_rows, strict=True):
            identity_fields = identity.model_dump(mode="json")
            if any(identity_fields[k] != row[k] for k in row if k in identity_fields):
                raise ValueError("批准财务身份不一致")
            sources = [
                s
                for s in item.sources()
                if s.locator.kind == "table_cell"
                and s.locator.model_dump(mode="json", exclude={"kind", "source_anchor"})
                == row["sources"][0]
            ]
            if not sources:
                raise ValueError("批准数值缺少原格")
            for truth in inputs:
                if truth.identity == identity and truth.value != row["value"]:
                    raise ValueError("批准数值不一致")
            truth_checks += 1
        refs = [
            SourceReference(unit_key=u.key, quote=u.quote)
            for u in catalog.units
            if u.document_id in item.allowed_document_ids
        ]
        for evidence in item.evidence_groups:
            fact = next((a.fact for a in item.answer_slots or [] if a.fact), None)
            calc = next((a for a in item.answer_slots or [] if a.calculation), None)
            # 这是给予全部已核对原文的来源完整性检查，没有运行排名系统。
            candidate = MatchCandidate(
                candidate_id="source-audit",
                catalog_sha256=catalog.fingerprint,
                parser_version=catalog.parser_version,
                locator_version="locator-v1",
                normalization_version="quote-norm-v1",
                space=evidence.space,
                table_kind="row" if evidence.space == "table" else None,
                references=refs,
                fact=fact if evidence.space == "fact" else None,
                calculation=calc if evidence.space == "calc" else None,
            )
            result = covers(candidate, evidence, case=item, catalog=catalog)
            results.append(
                {
                    "gold_id": item.gold_id,
                    "group_id": evidence.group_id,
                    "hit": result.hit,
                    "reason": result.reason,
                }
            )
    passed = sum(r["hit"] for r in results)
    return {
        "schema_version": "p3-guideline-source-audit-v1",
        "artifact_sha256": request["artifact_sha256"],
        "questions": len(gold.cases),
        "types": dict(Counter(c.kind for c in gold.cases)),
        "splits": dict(Counter(c.split for c in gold.cases)),
        "required_groups": len(results),
        "source_groups_passed": passed,
        "source_groups_failed": len(results) - passed,
        "numeric_truth_inputs": truth_checks,
        "source_documents_hash_verified": len(gold.documents),
        "source_units": len(catalog.units),
        "previous_seven_equivalent_cases": 0,
        "source_contract_passed": passed == len(results),
        "results": results,
        "independent_review_complete": False,
        "corpus_binding_verified": False,
        "formal_acceptance": False,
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
