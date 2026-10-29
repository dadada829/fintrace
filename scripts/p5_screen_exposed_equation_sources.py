"""仅筛查已曝光、SHA命中当前开发清单的原件，不触碰未见或冻结产品代码。"""

import argparse
import json
import socket
import sys
from collections import defaultdict
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from app.diligence.datasets import DatasetManifest
from app.facts.extractor import extract_facts
from app.ingest.parser import parse_document
from scripts.p3_public_corpus import inventory, verified_bytes
from scripts.p5_prepare_positive_audits import protected_entities
from scripts.p5_prepare_sap_additional_equations import sha
from scripts.p5_register_sap_subtotal_sources import save

MANIFEST = (
    ROOT
    / "docs/review/2026-10-29-p5-reviewed-label-registration-evidence"
    / "dataset-with-reviewed-labels.json"
)
CACHE = ROOT / "backend/var/p5-development-source-research/2026-10-19"
BASE = ROOT / "docs/review/2026-10-29-p5-exposed-equation-screen-evidence"
MONETARY_UNITS = json.loads((ROOT / "docs/evaluation/p5/equation-policy-v1.json").read_bytes())[
    "monetary_units"
]
ROLES = {
    "R01": (("total_assets",), ("total_liabilities",), ("total_equity",)),
    "R02": (("total_assets",), ("total_current_assets",), ("total_noncurrent_assets",)),
    "R03": (
        ("total_liabilities",),
        ("total_current_liabilities",),
        ("total_noncurrent_liabilities",),
    ),
    "R04": (
        ("total_revenue", "net_sales", "total_operating_revenue"),
        ("cost_of_revenue",),
        ("gross_profit",),
    ),
}


def sources():
    manifest = DatasetManifest.model_validate_json(MANIFEST.read_bytes())
    protected = protected_entities()
    allowed = {
        d.file_sha256: d for d in manifest.documents if d.split == "dev" and d.content_exposed
    }
    paths = {}
    for source in inventory()[0]:
        digest = source.document.source_sha256
        if digest in allowed:
            paths[digest] = (source.document.document_id, source.path, verified_bytes(source))
    # 此目录已登记开发研究缓存；读取后仍须完整SHA命中允许集，绝不解析未命中的原件。
    for path in sorted(CACHE.glob("*.html")):
        raw = path.read_bytes()
        digest = sha(raw)
        if digest in allowed:
            paths.setdefault(digest, (path.stem, path, raw))
    result = []
    for digest, (key, path, raw) in sorted(paths.items()):
        document = allowed[digest]
        family = document.family
        entity = family.split("-")[1]
        if entity in protected or sha(raw) != digest:
            raise ValueError("禁止分析保护主体或SHA不符的原件")
        result.append((key, path, raw, document))
    return result


def screen(key, raw, document):
    parsed = parse_document(raw, filename=key + ".html")
    candidates, gaps = extract_facts(parsed.tables, parsed.blocks)
    groups = defaultdict(list)
    for candidate in candidates:
        if str(candidate.scope) != "consolidated" or candidate.source_cell is None:
            continue
        group = (
            candidate.source_table_ordinal,
            str(candidate.period_type),
            str(candidate.period_start),
            str(candidate.period_end),
            candidate.currency,
            candidate.unit,
            candidate.scale,
        )
        groups[group].append(candidate)
    rows = []
    for group, pool in groups.items():
        for code, requirements in ROLES.items():
            selected = [[c for c in pool if c.metric_code in roles] for roles in requirements]
            if any(len(c) != 1 for c in selected):
                continue
            facts = [r[0] for r in selected]
            if group[5] not in MONETARY_UNITS or not group[4]:
                continue
            if group[1] != ("duration" if code == "R04" else "point_in_time"):
                continue
            if code == "R04" and facts[0].period_start is None:
                continue
            values = [c.value * c.scale for c in facts]
            residual = values[0] - sum(values[1:])
            tolerance = Decimal("0.000001") * max(abs(values[0]), abs(sum(values[1:])))
            rows.append(
                {
                    "source_id": key,
                    "source_sha256": document.file_sha256,
                    "dataset_doc_id": str(document.doc_id),
                    "rule": code,
                    "period_start": group[2],
                    "period_end": group[3],
                    "table_ordinal": group[0],
                    "currency": group[4],
                    "residual": str(residual),
                    "existing_tolerance": str(tolerance),
                    "outside_tolerance": abs(residual) > tolerance,
                    "native_candidates": [asdict(c) for c in facts],
                    "human_label": None,
                    "same_table_same_period_only": True,
                    "diagnostic_only": (
                        "候选筛查；仍需逐格原文、XBRL语义、完整表及舍入限定核对；不直接加Gold"
                    ),
                }
            )
    return rows, {
        "source_id": key,
        "source_sha256": document.file_sha256,
        "family": document.family,
        "source_bytes": len(raw),
        "parser_tables": len(parsed.tables),
        "native_candidates": len(candidates),
        "native_gaps": len(gaps),
        "complete_equation_views": len(rows),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=BASE)
    output = parser.parse_args().output.resolve()
    if not output.is_relative_to((ROOT / "docs/review").resolve()):
        raise ValueError("输出必须位于本仓库复核目录")
    output.mkdir(exist_ok=True)
    rows, processed = [], []
    with patch.object(socket.socket, "connect", side_effect=AssertionError("筛查禁止联网")):
        for key, path, raw, document in sources():
            found, record = screen(key, raw, document)
            record["registered_cache_path"] = path.relative_to(ROOT).as_posix()
            rows.extend(found)
            processed.append(record)
    result = {
        "manifest_sha256": sha(MANIFEST.read_bytes()),
        "implementation": {
            path.relative_to(ROOT).as_posix(): sha(path.read_bytes())
            for path in (
                Path(__file__),
                ROOT / "backend/app/facts/source_semantics.py",
                ROOT / "backend/app/facts/extractor.py",
            )
        },
        "sources": processed,
        "equation_views": rows,
        "source_count": len(processed),
        "complete_equation_views": len(rows),
        "outside_tolerance_views": sum(r["outside_tolerance"] for r in rows),
        "new_gold": 0,
        "database_writes": 0,
        "model_calls": 0,
        "holdout_read": False,
        "product_code_changed": False,
    }
    save(output / "result.json", result)
    print(json.dumps({k: v for k, v in result.items() if k not in ("sources", "equation_views")}))
    for row in rows:
        if row["outside_tolerance"]:
            print(json.dumps({k: v for k, v in row.items() if k != "native_candidates"}))


if __name__ == "__main__":
    main()
