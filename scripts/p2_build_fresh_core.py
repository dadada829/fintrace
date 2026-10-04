"""F-02 新未见核心包：沿用获批开发标签，独立原格建立新标签，不调用生产解析。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import httpx
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
from app.facts.metric_dict import by_code
from scripts import p2_annotate_sec_core as sec
from scripts.p1_candidate_fingerprint import fingerprint
from scripts.p1_fetch_samples import UA
from scripts.p2_annotate_pdf_core import LABELS, amount_cells
from scripts.p2_audit_core_labels import audit
from scripts.p2_build_core_gold import official_audit
from scripts.p2_consumption import ConsumptionRegistry
from scripts.p2_gold_contract import Approval, GoldFact, GoldManifest, load_manifest
from scripts.p2_prepare_core_data import digest, verify_roster, write_json
from scripts.p2_validate_legacy_labels import compact, number


def annotate_pdf(document: dict, plan: dict) -> tuple[list[dict], list[dict], list[dict]]:
    """期初日期和并列主体列由独立原页计划声明；缺格不移向其他主体列。"""
    facts: dict[tuple, dict] = {}
    proofs, diagnostics = [], []
    selected = set(plan["pages"])
    ordinal = 0
    with pymupdf.open(ROOT / document["artifact"]["path"]) as pdf:
        for page_no, page in enumerate(pdf, start=1):
            words = page.get_text("words") if page_no in selected else []
            text = compact(page.get_text()) if page_no in selected else ""
            if page_no in selected:
                if not all(token in text for token in plan["required_text"]):
                    raise ValueError("独立原页缺少计划声明的主体、报表、单位或期间")
                if plan["parallel_scopes"]:
                    headers = [w for w in words if w[4] == "合并" and 140 < w[1] < 175]
                    if len(headers) != 2 or not all(
                        lo <= (word[0] + word[2]) / 2 <= hi
                        for word, (lo, hi) in zip(
                            sorted(headers), plan["column_regions"], strict=True
                        )
                    ):
                        raise ValueError("并列原表前两列不能独立证明为合并主体")
            for strategy in ("lines", "text"):
                for table in page.find_tables(strategy=strategy).tables:
                    table_ordinal = ordinal
                    ordinal += 1
                    if page_no not in selected:
                        continue
                    for row_index, row in enumerate(table.extract()):
                        label = compact(row[0] or "") if row else ""
                        metric_code = LABELS.get(label)
                        metric = by_code(metric_code) if metric_code else None
                        if metric is None or metric.statement.value != "balance_sheet":
                            continue
                        # 原页日期列的金额区间是看原文后固定的空间计划，不参考待测输出或期望值。
                        cells = amount_cells(
                            words, table.rows[row_index].cells, plan["numeric_left"]
                        )
                        for end, (lo, hi) in zip(
                            plan["period_ends"], plan["column_regions"], strict=True
                        ):
                            candidates = [c for c in cells if lo <= c[0] <= hi]
                            if len(candidates) != 1:
                                diagnostics.append(
                                    {
                                        "document_id": document["document_id"],
                                        "page": page_no,
                                        "label": label,
                                        "period_end": end,
                                        "strategy": strategy,
                                        "reason": "指定主体日期列缺少唯一金额原格；未移到其他列",
                                    }
                                )
                                continue
                            _, col, box, raw = candidates[0]
                            fact = GoldFact.model_validate(
                                {
                                    "case_id": f"{document['document_id']}-{metric_code}-{end}",
                                    "document_id": document["document_id"],
                                    "metric_code": metric_code,
                                    "scope": "consolidated",
                                    "period_type": "point_in_time",
                                    "period_start": None,
                                    "period_end": end,
                                    "unit": "元",
                                    "scale": 1,
                                    "currency": "CNY",
                                    "value": format(number(raw), "f"),
                                    "availability": "available",
                                    "unavailable_reason": None,
                                    "sources": [
                                        {
                                            "table_ordinal": table_ordinal,
                                            "row": row_index,
                                            "col": col,
                                            "page": page_no,
                                            "bbox": box,
                                        }
                                    ],
                                    "annotation_origin": (
                                        "独立原页主表、日期列、合并列及金额原格；待人工确认"
                                    ),
                                }
                            )
                            if fact.identity in facts:
                                existing = facts[fact.identity]
                                if Decimal(existing["value"]) != Decimal(fact.value or ""):
                                    raise ValueError("独立两策略原格同身份异值，拒绝挑选")
                                existing["sources"].extend(fact.model_dump()["sources"])
                            else:
                                facts[fact.identity] = fact.model_dump()
                            proofs.append(
                                {
                                    "case_id": fact.case_id,
                                    "source": fact.sources[0].model_dump(),
                                    "original_cell": raw,
                                    "label": label,
                                    "strategy": strategy,
                                    "period_end": end,
                                    "column_region": [lo, hi],
                                    "statement_opening": text[:360],
                                }
                            )
    return list(facts.values()), proofs, diagnostics


def retained(roster: dict, previous: GoldManifest) -> tuple[list[dict], list[dict]]:
    old = {d.document_id: d for d in previous.documents}
    ids = {d["document_id"] for d in roster["documents"] if d["split"] == "development"}
    documents = []
    for doc in roster["documents"]:
        if doc["document_id"] not in ids:
            continue
        known = old[doc["document_id"]].model_dump()
        if any(doc[k] != known[k] for k in known if k != "references"):
            raise ValueError("沿用开发报告的身份/原文/集合发生变化")
        documents.append(known)  # 官方缓存沿用原审批字节；不重新抓取覆盖。
    return documents, [f.model_dump() for f in previous.facts if f.document_id in ids]


def prepare(
    roster_path: Path,
    previous_path: Path,
    approval_path: Path,
    plan_path: Path,
    out: Path,
    reference_dir: Path,
) -> dict:
    inputs = {p: digest(p) for p in (roster_path, previous_path, approval_path, plan_path)}
    roster = verify_roster(roster_path)
    if fingerprint() != roster["production_sha256"]:
        raise ValueError("原文冻结后生产候选改变，新保留包须重新审视冻结边界")
    previous, previous_sha = load_manifest(previous_path)
    Approval.model_validate_json(approval_path.read_bytes()).verify(
        previous_sha, frozen_at=previous.frozen_at, started_at=datetime.now(UTC).isoformat()
    )
    plan = json.loads(plan_path.read_bytes())
    documents, facts = retained(roster, previous)
    retained_count = len(facts)
    fresh = [d for d in roster["documents"] if d["split"] == "holdout"]
    if set(plan) != {d["document_id"] for d in fresh}:
        raise ValueError("独立标注计划与冻结保留成员不一致")
    # 不按可评分结果替换成员；准备失败也保留原冻结选择。
    out.mkdir(parents=True, exist_ok=False)
    reference_dir = reference_dir.resolve()
    if not reference_dir.is_relative_to(ROOT / "backend/var"):
        raise ValueError("官方参考目录须在仓库 backend/var 下")
    reference_dir.mkdir(parents=True, exist_ok=False)
    proofs, diagnostics = [], []
    sec_documents, sec_facts, sec_proofs = [], [], []
    with httpx.Client(timeout=120, headers={"User-Agent": UA}, follow_redirects=False) as client:
        for doc in fresh:
            if doc["market"] == "SEC":
                url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(doc['entity_key']):010d}.json"
                response = client.get(url)
                response.raise_for_status()
                payload = response.json()
                if str(int(payload["cik"])) != doc["entity_key"]:
                    raise ValueError("官方参考主体与冻结原文不同")
                path = reference_dir / (doc["entity_key"] + "-companyfacts.json")
                path.write_bytes(response.content)
                accession = re.search(r"/edgar/data/\d+/(\d{18})/", doc["artifact"]["source_url"])
                if accession is None:
                    raise ValueError("原文归档 URL 无唯一 accession")
                acc = accession[1]
                doc = {
                    **doc,
                    "references": [
                        {
                            "path": path.relative_to(ROOT).as_posix(),
                            "sha256": digest(path),
                            "source_url": url,
                            "kind": "sec_companyfacts",
                            "statement": None,
                            "accession": f"{acc[:10]}-{acc[10:12]}-{acc[12:]}",
                        }
                    ],
                }
                sec.MAIN_TABLES[doc["document_id"]] = set(plan[doc["document_id"]]["tables"])
                rows, proof, errors = sec.annotate(doc)
                sec_documents.append(doc)
                sec_facts.extend(rows)
                sec_proofs.extend(proof)
            else:
                rows, proof, errors = annotate_pdf(doc, plan[doc["document_id"]])
            facts.extend(rows)
            documents.append(doc)
            proofs.extend(proof)
            diagnostics.extend(errors)
    manifest = GoldManifest.model_validate(
        {
            "schema_version": "p2-gold-v1",
            "dataset_id": "p2-gold-v1",
            "purpose": "core",
            "frozen_at": datetime.now(UTC).isoformat(),
            "documents": documents,
            "facts": facts,
        }
    )
    state = ConsumptionRegistry().inspect(manifest)
    if state["consumed"] or len(state["fresh"]) != len(fresh):
        raise ValueError("新保留报告已被消费；禁止继续宣称未见")
    manifest.verify_artifacts(ROOT)
    if fingerprint() != roster["production_sha256"] or any(
        digest(p) != expected for p, expected in inputs.items()
    ):
        raise ValueError("独立准备期间候选或冻结输入改变")
    manifest_path = out / "manifest.json"
    manifest_path.write_bytes(manifest.model_dump_json(indent=2).encode() + b"\n")
    original = audit(manifest_path)
    if original["counts"]["mismatch"]:
        raise ValueError("新候审包独立原格回读未通过")
    summary = {
        "status": "labels_pending_human_approval",
        "manifest_sha256": digest(manifest_path),
        "baseline_manifest_sha256": previous_sha,
        "roster_sha256": digest(roster_path),
        "plan_sha256": digest(plan_path),
        "production_sha256": fingerprint(),
        "facts": len(facts),
        "retained_facts": retained_count,
        "per_document": dict(Counter(f["document_id"] for f in facts)),
        "consumption": state,
        "readiness": manifest.readiness(approved=False),
        "original_cell_audit": original["counts"],
        "annotation_diagnostics": diagnostics,
        "official_original_audit": official_audit(
            {"documents": sec_documents, "facts": sec_facts, "original_proofs": sec_proofs}
        ),
        "boundary": "独立原文标签及参考准备；未运行生产解析、查询或评分；未创建人工审批",
    }
    for name, payload in (
        ("audit", summary),
        ("original-cell-audit", original),
        ("new-proofs", proofs),
    ):
        write_json(out / (name + ".json"), payload)
    print(
        json.dumps(
            {
                k: summary[k]
                for k in (
                    "status",
                    "facts",
                    "retained_facts",
                    "per_document",
                    "consumption",
                    "readiness",
                )
            },
            ensure_ascii=False,
        )
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--previous", type=Path, required=True)
    parser.add_argument("--previous-approval", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--reference-dir", type=Path, required=True)
    args = parser.parse_args()
    prepare(
        args.roster,
        args.previous,
        args.previous_approval,
        args.plan,
        args.out_dir,
        args.reference_dir,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
