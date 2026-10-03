"""将 P1 已人工确认的真实 PDF 网格送入 P2 两条抽取路径；不写数据库。"""

from __future__ import annotations

import hashlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.facts.extractor import extract_table, resolve_scopes
from app.facts.llm_extractor import MetricSuggestion, SuggestionBatch, ground_suggestions
from app.facts.metric_dict import all_metrics, match_metric
from app.facts.models import Scope
from app.ingest.models import TableData
from app.ingest.normalize import parse_number
from app.ingest.parser import parse_pdf


def original_review_grid(table: TableData) -> list[list[str | None]]:
    """按已记录的修复前原格复现人工冻结网格，实际两通道仍使用当前生产网格。"""
    original = [list(row) for row in table.grid]
    for proof in table.numeric_cell_repairs:
        row, col = proof["row"], proof["col"]
        if table.grid[row][col] != proof["original_word"]:
            raise ValueError("负数修复记录与当前生产网格不一致")
        original[row][col] = proof["raw_fragment"]
    return original


def load_cases() -> list[tuple[str, str, TableData, Scope | None]]:
    fixture = ROOT / "backend/tests/fixtures/p1/pdf-review-candidates-v1.json"
    approval = json.loads(
        (ROOT / "backend/tests/fixtures/p1/pdf-review-approval-v1.json").read_bytes()
    )
    if hashlib.sha256(fixture.read_bytes()).hexdigest() != approval["candidate_sha256"]:
        raise ValueError("人工确认包 hash 不一致")
    cases = json.loads(fixture.read_bytes())["cases"]
    result = []
    for source_path in dict.fromkeys(c["source_path"] for c in cases):
        selected = [c for c in cases if c["source_path"] == source_path]
        source = ROOT / source_path
        case = selected[0]
        if hashlib.sha256(source.read_bytes()).hexdigest() != case["source_sha256"]:
            raise ValueError("真实原 PDF hash 不一致")
        parsed = parse_pdf(
            source.read_bytes(),
            filename=source.name,
            page_numbers={page for c in selected for page in c["pages"]},
        )
        scopes = resolve_scopes(parsed.tables, parsed.blocks)
        for case in selected:
            matches = [
                t
                for t in parsed.tables
                if original_review_grid(t) == case["grid"]
                and t.pages == case["pages"]
                and t.extractor.value == case["extractor"]
            ]
            if len(matches) != 1:
                raise ValueError(f"{case['case_id']} 不能唯一重现已确认的真实网格")
            table = matches[0]
            result.append(
                (
                    case["case_id"],
                    approval["labels"][case["case_id"]],
                    table,
                    scopes.get(table.ordinal),
                )
            )
    return result


def independent_suggestions(table: TableData) -> SuggestionBatch:
    """只读取真实网格与词典，不从规则候选取坐标；碎表同样收到非空建议。"""
    metrics = [
        m for m in all_metrics() if not m.is_computed and m.statement == table.statement_kind
    ]
    fallback = metrics[0].code if metrics else "total_assets"
    suggestions = []
    for row, cells in enumerate(table.grid):
        if row < table.header_rows:
            continue
        metric = match_metric(cells[table.label_column] or "")
        for col, value in enumerate(cells):
            if col != table.label_column and parse_number(value) is not None:
                suggestions.append(
                    MetricSuggestion(
                        metric_code=metric.code if metric else fallback, row=row, col=col
                    )
                )
    if not suggestions:
        suggestions.append(MetricSuggestion(metric_code=fallback, row=table.header_rows, col=0))
    return SuggestionBatch(suggestions=suggestions[:150])


def main() -> int:
    leaked = []
    counts = {
        "healthy": 0,
        "fragmented": 0,
        "fragmented_with_rule_candidates": 0,
        "fragmented_with_grounded_llm_candidates": 0,
        "healthy_rejected_by_gate": 0,
        "fragmented_received_suggestions": 0,
    }
    for case_id, label, table, scope in load_cases():
        result = extract_table(table, scope=scope)
        batch = independent_suggestions(table)
        grounded, rejected = ground_suggestions(table, batch, scope=scope)
        counts[label] += 1
        if label == "fragmented":
            counts["fragmented_received_suggestions"] += bool(batch.suggestions)
            counts["fragmented_with_rule_candidates"] += bool(result.candidates)
            counts["fragmented_with_grounded_llm_candidates"] += bool(grounded)
            if result.candidates or grounded:
                leaked.append(case_id)
        else:
            counts["healthy_rejected_by_gate"] += table.quality.needs_review
        print(
            json.dumps(
                {
                    "case": case_id,
                    "human_label": label,
                    "needs_review": table.quality.needs_review,
                    "rule_candidates": len(result.candidates),
                    "llm_candidates": len(grounded),
                    "independent_suggestions": len(batch.suggestions),
                    "rejected_suggestions": len(rejected),
                    "example": [
                        {
                            "metric": c.metric_code,
                            "value": str(c.value),
                            "source_cell": c.source_cell,
                        }
                        for c in result.candidates[:2]
                    ],
                },
                ensure_ascii=False,
            )
        )
    passed = (
        not leaked
        and counts["healthy"] >= 20
        and counts["fragmented"] >= 20
        and counts["fragmented_received_suggestions"] == counts["fragmented"]
        and counts["healthy_rejected_by_gate"] * 20 <= counts["healthy"]
    )
    print(
        json.dumps(
            {
                "counts": counts,
                "fragment_leaks": leaked,
                "status": "passed" if passed else "failed",
            },
            ensure_ascii=False,
        )
    )
    return int(not passed)


if __name__ == "__main__":
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
