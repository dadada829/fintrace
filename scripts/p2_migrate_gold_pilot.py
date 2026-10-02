"""迁移既有真实标签形成候审 pilot；不调用待测解析器、不伪造人工审批/holdout。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from p2_gold_contract import GoldManifest

from app.facts.metric_dict import by_code


def digest(path: str) -> str:
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def build_pilot() -> dict:
    fixtures = ROOT / "backend/tests/fixtures"
    core = json.loads((fixtures / "p1/core-v1.json").read_bytes())
    msft_source = next(d for d in core["documents"] if d["key"] == "msft")
    references = []
    for statement in ("资产负债表", "利润表", "现金流量表"):
        path = f"backend/tests/fixtures/p2/sina-600519-{statement}.json"
        references.append(
            {
                "path": path,
                "sha256": digest(path),
                "kind": "sina",
                "statement": statement,
                "accession": None,
                "source_url": "https://vip.stock.finance.sina.com.cn/corp/go.php/"
                "vFD_FinanceSummary/stockid/600519/displaytype/4.phtml",
            }
        )
    msft_ref = "backend/tests/fixtures/p2/789019-companyfacts.json"
    documents = [
        {
            "document_id": "msft-2025",
            "entity_key": "789019",
            "market": "SEC",
            "industry": "软件",
            "report_year": 2025,
            "report_type": "annual",
            "split": "development",
            "previously_consumed": True,
            "source_kind": "html_filing",
            "artifact": {k: msft_source[k] for k in ("path", "sha256", "source_url")},
            "references": [
                {
                    "path": msft_ref,
                    "sha256": digest(msft_ref),
                    "source_url": "https://data.sec.gov/api/xbrl/companyfacts/CIK0000789019.json",
                    "kind": "sec_companyfacts",
                    "statement": None,
                    "accession": "0000950170-25-100235",
                }
            ],
        },
        {
            "document_id": "moutai-2024",
            "entity_key": "sh600519",
            "market": "A_SHARE",
            "industry": "食品饮料",
            "report_year": 2024,
            "report_type": "annual",
            "split": "development",
            "previously_consumed": True,
            "source_kind": "native_pdf",
            "artifact": {
                "path": "backend/var/samples/a-share/600519-annual.pdf",
                "sha256": "5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30",
                "source_url": "https://static.cninfo.com.cn/finalpage/2025-04-03/1222993920.PDF",
            },
            "references": references,
        },
    ]
    facts = []
    # 既有 SEC 源表人工审查快照中的三条合计行，逐字保存格内数字，不用生产输出制 gold。
    table = json.loads((fixtures / "p2/msft-10k-tables.json").read_bytes())[1]
    for metric, row in (("total_assets", 27), ("total_liabilities", 50), ("total_equity", 60)):
        for year, col in ((2025, 3), (2024, 7)):
            facts.append(
                {
                    "case_id": f"msft-{metric}-{year}",
                    "document_id": "msft-2025",
                    "metric_code": metric,
                    "scope": "consolidated",
                    "period_type": "point_in_time",
                    "period_start": None,
                    "period_end": f"{year}-06-30",
                    "unit": "million",
                    "scale": 1_000_000,
                    "currency": "USD",
                    "value": table["grid"][row][col].replace(",", ""),
                    "availability": "available",
                    "unavailable_reason": None,
                    "sources": [
                        {"table_ordinal": 25, "row": row, "col": col, "page": None, "bbox": None}
                    ],
                    "annotation_origin": "既有 msft-10k-tables.json 合计行；本版待人工确认",
                }
            )
    tables = json.loads((fixtures / "p2/600519-annual-financials.json").read_bytes())
    pdf_cases = json.loads((fixtures / "p1/pdf-review-candidates-v1.json").read_bytes())["cases"]
    gold = json.loads((fixtures / "p2/a-share-annual-goldens.json").read_bytes())
    for original in (g for g in gold if g["ticker"] == "600519"):
        table = next(t for t in tables if t["ordinal"] == original["table"])
        case = next(
            c
            for c in pdf_cases
            if c["source_path"].endswith("600519-annual.pdf")
            and c["grid"] == table["grid"]
            and c["candidate_label"] == "healthy"
        )
        row, col = original["cell"]
        bbox = case["row_bboxes"][row][col]
        if bbox is None or len(case["row_pages"][row]) != 1:
            raise ValueError("旧标签未提供唯一 PDF 原格几何坐标，需人工补标")
        metric = by_code(original["metric"])
        if metric is None:
            raise ValueError("旧标签包含未知指标")
        facts.append(
            {
                "case_id": f"moutai-{len(facts):03d}",
                "document_id": "moutai-2024",
                "metric_code": original["metric"],
                "scope": original["scope"],
                "period_type": metric.period_type.value,
                "period_start": original["period_start"],
                "period_end": original["period_end"],
                "unit": table["unit"],
                "scale": table["scale"],
                "currency": original["currency"],
                "value": original["pdf_value_cny"],
                "availability": "available",
                "unavailable_reason": None,
                "sources": [
                    {
                        "table_ordinal": original["table"],
                        "row": row,
                        "col": col,
                        "page": case["row_pages"][row][0],
                        "bbox": bbox,
                    }
                ],
                "annotation_origin": "既有 a-share-annual-goldens.json 值与 P1 原格几何；"
                "P1 结构确认不等于本版事实确认，本版待人工确认",
            }
        )
    return {
        "schema_version": "p2-gold-v1",
        "dataset_id": "p2-pilot-v1",
        "purpose": "pilot",
        "frozen_at": datetime.now(UTC).isoformat(),
        "documents": documents,
        "facts": facts,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    manifest = GoldManifest.model_validate(build_pilot())
    manifest.verify_artifacts(ROOT)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(manifest.model_dump_json(indent=2) + "\n")
    print(
        json.dumps(
            {
                "documents": len(manifest.documents),
                "facts": len(manifest.facts),
                "manifest_sha256": hashlib.sha256(args.out.read_bytes()).hexdigest(),
                "status": "pilot_pending_human_approval",
                "readiness": manifest.readiness(approved=False),
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
