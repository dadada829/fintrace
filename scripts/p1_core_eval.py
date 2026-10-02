"""固定 manifest 输出 P1 逐文档分母；人工标注未确认时退出 2，不能关闭阶段。"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pymupdf
from p1_candidate_fingerprint import fingerprint

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ingest.header import header_path_levels
from app.ingest.models import BBox, Extractor, StatementKind, TableData
from app.ingest.parser import parse_html_filing
from app.ingest.pdf_quality import source_word_fragments
from app.ingest.quality import compute_quality


def main() -> int:
    candidate = fingerprint()
    path = ROOT / "backend/tests/fixtures/p1/core-v1.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    totals = {
        "statements": [0, 0],
        "classified_header": [0, 0],
        "other_multi_header": [0, 0],
    }
    failures = []
    rows = []
    for document in manifest["documents"]:
        data = (ROOT / document["path"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != document["sha256"]:
            raise ValueError(f"文档 hash 不一致：{document['key']}")
        if document["source_kind"] != "html_filing":
            continue
        parsed = parse_html_filing(data, filename=Path(document["path"]).name)
        by_ordinal = {table.ordinal: table for table in parsed.tables}
        located = []
        for expected in document["expected_tables"]:
            table = by_ordinal.get(expected["ordinal"])
            located.append(
                {
                    "expected": expected["statement_kind"],
                    "ordinal": expected["ordinal"],
                    "actual": table.statement_kind.value if table else None,
                    "found": table is not None
                    and table.statement_kind.value == expected["statement_kind"],
                }
            )
        main_found = sum(item["found"] for item in located)
        classified = [0, 0]
        other = [0, 0]
        for table in parsed.tables:
            counts = table.numeric_column_counts()
            columns = [index for index, count in enumerate(counts) if count >= 2]
            paths = header_path_levels(table)
            usable = any(paths.get(index) for index in columns)
            if table.statement_kind is not StatementKind.OTHER:
                classified[1] += 1
                classified[0] += usable
            elif len(columns) >= 2:
                other[1] += 1
                other[0] += usable
        row = {
            "key": document["key"],
            "split": document["split"],
            "sha256": document["sha256"],
            "statements": [main_found, len(located)],
            "locations": located,
            "classified_header": classified,
            "other_multi_header": other,
            "tables": len(parsed.tables),
        }
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
        for metric, pair in (
            ("statements", row["statements"]),
            ("classified_header", classified),
            ("other_multi_header", other),
        ):
            totals[metric] = [totals[metric][index] + pair[index] for index in range(2)]
        if not main_found:
            failures.append(f"{document['key']} 三表全部漏失")
    for metric, target in (
        ("statements", 0.98),
        ("classified_header", 0.9),
        ("other_multi_header", 0.95),
    ):
        numerator, denominator = totals[metric]
        if not denominator or numerator / denominator < target:
            failures.append(f"{metric} 未达 {target}：{numerator}/{denominator}")
    holdout = sum(document["split"] == "holdout" for document in manifest["documents"])
    if holdout / len(manifest["documents"]) < 0.2:
        failures.append("文档级 holdout 少于20%")
    review_path = ROOT / manifest["pdf_quality_gold"]
    review_bytes = review_path.read_bytes()
    if hashlib.sha256(review_bytes).hexdigest() != manifest["pdf_quality_gold_sha256"]:
        raise ValueError("PDF 候选标注包与 manifest 的冻结 hash 不一致")
    review = json.loads(review_bytes)
    approval_path = ROOT / "backend/tests/fixtures/p1/pdf-review-approval-v1.json"
    approval = (
        json.loads(approval_path.read_text(encoding="utf-8")) if approval_path.exists() else None
    )
    if approval and (
        approval.get("candidate_sha256") != hashlib.sha256(review_bytes).hexdigest()
        or not approval.get("reviewer")
    ):
        raise ValueError("人工确认与候选包 hash/审阅人不匹配")
    if approval and set(approval.get("labels", {})) != {
        case["case_id"] for case in review["cases"]
    }:
        raise ValueError("人工确认必须覆盖候选包的全部 case_id")
    healthy = [0, 0]
    fragmented = [0, 0]
    pdf_rows = []
    for case in review["cases"]:
        source = ROOT / case["source_path"]
        if hashlib.sha256(source.read_bytes()).hexdigest() != case["source_sha256"]:
            raise ValueError("PDF gold 来源 hash 不一致")
        table = TableData(
            grid=case["grid"],
            extractor=Extractor(case["extractor"]),
            spans={(r, c): (rs, cs) for r, c, rs, cs in case["spans"]},
        )
        with pymupdf.open(source) as doc:
            for number in case["pages"]:
                page_table = TableData(
                    grid=case["grid"],
                    page_no=number,
                    cell_bboxes={
                        (row, col): BBox(*bbox)
                        for row, col, bbox in case["cell_bboxes"]
                        if number in case["row_pages"][row]
                    },
                )
                table.source_fragments.extend(
                    source_word_fragments(page_table, doc[number - 1].get_text("words"))
                )
        quality = compute_quality(table)
        label = approval["labels"][case["case_id"]] if approval else case["candidate_label"]
        if label not in {"healthy", "fragmented"}:
            raise ValueError("人工标签只能是 healthy/fragmented")
        pair = healthy if label == "healthy" else fragmented
        pair[1] += 1
        pair[0] += quality.needs_review
        row = {
            "case": case["case_id"],
            "label": label,
            "human_reviewed": approval is not None,
            "rejected": quality.needs_review,
            "reasons": quality.rejection_reasons,
            "source_fragments": quality.source_fragments,
        }
        pdf_rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
        if quality.needs_review and not quality.rejection_reasons:
            failures.append(f"{case['case_id']} 拒收没有解释原因")
    if (
        healthy[1] < 20
        or fragmented[1] < 20
        or healthy[0] / healthy[1] > 0.05
        or fragmented[0] != fragmented[1]
    ):
        failures.append(f"PDF闸门未达线：健康误拒{healthy}，碎裂召回{fragmented}")
    result = {
        "candidate_sha256": candidate,
        "manifest_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "metrics": totals,
        "split_metrics": {
            split: {
                metric: [
                    sum(row[metric][index] for row in rows if row["split"] == split)
                    for index in range(2)
                ]
                for metric in totals
            }
            for split in ("development", "holdout")
        },
        "holdout_documents": [holdout, len(manifest["documents"])],
        "pdf_healthy_rejection": healthy,
        "pdf_fragment_recall": fragmented,
        "human_review": "confirmed" if approval else "pending",
        "failures": failures,
        "status": "failed" if failures else "passed" if approval else "awaiting_human_review",
        "documents": rows,
        "pdf_cases": pdf_rows,
    }
    if fingerprint() != candidate:
        raise RuntimeError("运行期间生产候选变化，不能混合评测结果")
    (ROOT / "backend/var/p1-review/core-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        json.dumps(
            {key: value for key, value in result.items() if key not in {"documents", "pdf_cases"}},
            ensure_ascii=False,
        ),
        flush=True,
    )
    return 1 if failures else 0 if approval else 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
