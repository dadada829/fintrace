"""将 P1 已人工确认的真实 PDF 网格送入 P2 两条抽取路径；不写数据库。"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.facts.extractor import extract_table, resolve_scopes
from app.facts.llm_extractor import MetricSuggestion, SuggestionBatch, ground_suggestions
from app.facts.models import Scope
from app.ingest.models import TableData
from app.ingest.parser import parse_pdf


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
                if t.grid == case["grid"] and t.extractor.value == case["extractor"]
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


def main() -> int:
    leaked = []
    counts = {
        "healthy": 0,
        "fragmented": 0,
        "fragmented_with_rule_candidates": 0,
        "fragmented_with_grounded_llm_candidates": 0,
    }
    for case_id, label, table, scope in load_cases():
        result = extract_table(table, scope=scope)
        batch = SuggestionBatch(
            suggestions=[
                MetricSuggestion(
                    metric_code=c.metric_code, row=c.source_cell[0], col=c.source_cell[1]
                )
                for c in result.candidates
                if c.source_cell is not None
            ][:150]
        )
        grounded, _ = ground_suggestions(table, batch, scope=scope)
        counts[label] += 1
        if label == "fragmented":
            counts["fragmented_with_rule_candidates"] += bool(result.candidates)
            counts["fragmented_with_grounded_llm_candidates"] += bool(grounded)
            if result.candidates or grounded:
                leaked.append(case_id)
        print(
            json.dumps(
                {
                    "case": case_id,
                    "human_label": label,
                    "needs_review": table.quality.needs_review,
                    "rule_candidates": len(result.candidates),
                    "llm_candidates": len(grounded),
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
    print(
        json.dumps(
            {
                "counts": counts,
                "fragment_leaks": leaked,
                "status": "failed" if leaked else "passed",
            },
            ensure_ascii=False,
        )
    )
    return int(bool(leaked))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
