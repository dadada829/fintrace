"""从已消费 P2 源文档制作公开契约样例；独立原文 DOM 选引用，不读取新 Holdout。"""

from __future__ import annotations

import argparse
import json
import sys
from copy import deepcopy
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ingest.parser import parse_document
from app.rag.hydration import normalize_quote
from scripts.p2_original_html import OriginalDOM, text_of
from scripts.p3_gold_contract import GoldManifest, content_sha256, write_schemas

ROOT = Path(__file__).resolve().parents[1]


def build_public_fixture() -> dict:
    p2_bytes = (ROOT / "docs/reviews/p2-core-labels-v5/manifest.json").read_bytes()
    if (
        content_sha256(p2_bytes)
        != "a96d3f09981308749720c77de211695786609921a796451df08161869efaebe7"
    ):
        raise ValueError("P2 参考版本变化，必须显式迁移")
    manifest = json.loads(p2_bytes)
    doc = next(d for d in manifest["documents"] if d["document_id"] == "aapl-2025")
    raw = (ROOT / doc["artifact"]["path"]).read_bytes()
    if content_sha256(raw) != doc["artifact"]["sha256"]:
        raise ValueError("已见源文档 hash 不一致")
    dom = OriginalDOM(raw)
    tables = list(dom.root.iter("table"))
    facts = [
        next(f for f in manifest["facts"] if f["case_id"] == f"aapl-2025-operating_income-{end}")
        for end in ("2025-09-27", "2024-09-28")
    ]

    def source(fact: dict) -> dict:
        loc = fact["sources"][0]
        table = tables[loc["table_ordinal"]]
        positions = dom.table_locations(table)
        cell = next(c for c, rc in positions.items() if rc == (loc["row"], loc["col"]))
        label = next(
            text_of(c) for c, (r, col) in positions.items() if r == loc["row"] and col == 0
        )
        year = fact["period_end"][:4]
        header = next(
            text_of(c)
            for c, (r, col) in positions.items()
            if r < loc["row"]
            and col <= loc["col"] < col + int(c.get("colspan", "1"))
            and year in text_of(c)
        )
        quote = text_of(cell)
        return {
            "document_id": doc["document_id"],
            "source_sha256": doc["artifact"]["sha256"],
            "locator": {
                "kind": "table_cell",
                "source_anchor": None,
                "page": None,
                "bbox": None,
                "table_ordinal": loc["table_ordinal"],
                "row": loc["row"],
                "col": loc["col"],
            },
            "quote": quote,
            "quote_sha256": content_sha256(normalize_quote(quote).encode()),
            "normalization_version": "quote-norm-v1",
            "row_label": label,
            "period_header": header,
        }

    def identity(fact: dict) -> dict:
        return {
            "document_id": doc["document_id"],
            "entity_key": doc["entity_key"],
            **{
                key: fact[key]
                for key in (
                    "metric_code",
                    "scope",
                    "period_type",
                    "period_start",
                    "period_end",
                    "unit",
                    "scale",
                    "currency",
                )
            },
            "authority": "statement",
        }

    truths = [{"identity": identity(f), "value": f["value"], "sources": [source(f)]} for f in facts]
    # 引用先由标注 DOM 挑选；生产解析仅迁移 locator 格式，不用抽取成败选择事实。
    quote = next(
        text_of(node)
        for node in dom.root.iter()
        if node.tag in ("span", "div")
        and 100 < len(text_of(node)) < 1200
        and "competition" in text_of(node).lower()
    )
    parsed = parse_document(raw, filename=Path(doc["artifact"]["path"]).name)
    block = next(
        b
        for b in parsed.blocks
        if b.source_anchor and normalize_quote(quote) in normalize_quote(b.text)
    )
    narrative = {
        "document_id": doc["document_id"],
        "source_sha256": doc["artifact"]["sha256"],
        "locator": {
            "kind": "html_anchor",
            "source_anchor": block.source_anchor,
            "page": None,
            "bbox": None,
            "table_ordinal": None,
            "row": None,
            "col": None,
        },
        "quote": quote,
        "quote_sha256": content_sha256(normalize_quote(quote).encode()),
        "normalization_version": "quote-norm-v1",
        "row_label": None,
        "period_header": None,
    }
    numeric_group = {
        "group_id": "operating-income",
        "space": "fact",
        "alternatives": truths[0]["sources"],
    }
    text_group = {
        "group_id": "competition-description",
        "space": "narrative",
        "alternatives": [narrative],
    }
    slot = {
        "slot_id": "operating-income",
        "carrier": "committed_fact",
        "value": facts[0]["value"],
        "unit": facts[0]["unit"],
        "scale": facts[0]["scale"],
        "currency": facts[0]["currency"],
        "fact": truths[0],
        "calculation": None,
        "cell_source": None,
    }
    base = {
        "gold_id": "public-aapl-operating-income",
        "kind": "structured",
        "annotation_stage": "acceptance_ready",
        "query": "Apple 2025 年度合并营业利润是多少？",
        "query_family": "aapl-op-income-2025",
        "split": "train",
        "document_ids": [doc["document_id"]],
        "allowed_document_ids": [doc["document_id"]],
        "intent": "fact_query",
        "route": "facts",
        "requirements": ["numeric"],
        "evidence_groups": [numeric_group],
        "financial_identities": [truths[0]["identity"]],
        "binding": {
            "state": "unbound",
            "corpus_sha256": None,
            "current_chunk_ids": [],
            "current_fact_ids": [],
            "current_cell_ids": [],
        },
        "expected_sufficiency": "sufficient",
        "answer_slots": [slot],
        "annotation_origin": "已批准 P2 v5 真值映射；原文独立 DOM 回读；"
        "仅公开契约样例，非正式评分题集",
    }
    calculation = deepcopy(base)
    calculation.update(
        {
            "gold_id": "public-aapl-operating-income-delta",
            "query": "Apple 2025 年度合并营业利润同比增长额是多少？",
            "query_family": "aapl-op-income-delta",
            "intent": "compute",
            "route": "calculation",
            "requirements": ["numeric", "calc_inputs"],
            "financial_identities": [t["identity"] for t in truths],
            "evidence_groups": [
                {"group_id": f"calc-{i}", "space": "calc", "alternatives": t["sources"]}
                for i, t in enumerate(truths)
            ],
            "answer_slots": [
                {
                    **slot,
                    "slot_id": "delta",
                    "carrier": "deterministic_calc",
                    "value": str(Decimal(facts[0]["value"]) - Decimal(facts[1]["value"])),
                    "fact": None,
                    "calculation": {
                        "formula_version": "absolute-delta-v1",
                        "formula": "current - base",
                        "inputs": truths,
                        "input_roles": ["current", "base"],
                    },
                }
            ],
        }
    )
    table = deepcopy(base)
    table.update(
        {
            "gold_id": "public-aapl-table",
            "kind": "table_single_hop",
            "query_family": "aapl-table-locator",
            "query": "定位 Apple 2025 年报利润表中 Operating income 的 2025 源格及期间表头。",
            "intent": "text_evidence",
            "route": "text_retrieval",
            "requirements": ["table"],
            "evidence_groups": [{**numeric_group, "space": "table"}],
            "answer_slots": [],
        }
    )
    text = deepcopy(base)
    text.update(
        {
            "gold_id": "public-aapl-narrative",
            "kind": "narrative_single_hop",
            "query_family": "aapl-competition",
            "query": "What does Apple's annual report say about competition?",
            "intent": "text_evidence",
            "route": "text_retrieval",
            "requirements": ["text"],
            "evidence_groups": [text_group],
            "financial_identities": [],
            "answer_slots": [],
        }
    )
    diagnostic = deepcopy(base)
    diagnostic.update(
        {
            "gold_id": "public-aapl-diagnostic",
            "kind": "diagnostic",
            "query_family": "aapl-op-income-and-competition",
            "query": "Analyse Apple's FY2025 consolidated operating income and quote "
            "the annual report's description of competition.",
            "intent": "diagnostic",
            "route": "composite",
            "requirements": ["numeric", "text"],
            "evidence_groups": [numeric_group, text_group],
        }
    )
    result = {
        "schema_version": "p3-gold-v1",
        "dataset_id": "p3-public-contract-pilot-v1",
        "purpose": "pilot",
        "quote_normalization_version": "quote-norm-v1",
        "documents": [
            {
                "document_id": doc["document_id"],
                "entity_key": doc["entity_key"],
                "market": "SEC",
                "language": "en",
                "source_kind": doc["source_kind"],
                "source_sha256": doc["artifact"]["sha256"],
                "source_url": doc["artifact"]["source_url"],
                "family_id": "sec-320193-fy2025",
                "split": "train",
                "exposure": "seen",
            }
        ],
        "cases": [base, calculation, table, text, diagnostic],
        "negative_controls": [],
    }
    return GoldManifest.model_validate(result).model_dump(mode="json")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "backend/tests/fixtures/p3/public-gold-v1.json"
    )
    args = parser.parse_args()
    write_schemas(ROOT)
    result = build_public_fixture()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()
    args.output.write_bytes(data)
    access = {
        "schema_version": "p3-gold-access-v1",
        "artifact_sha256": content_sha256(data),
        "visibility": "public_train_dev",
        "prepared_by": "engineer",
    }
    args.output.with_suffix(".access.json").write_text(
        json.dumps(access, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "cases": len(result["cases"]),
                "gold_sha256": content_sha256(data),
                "formal_acceptance": False,
            }
        )
    )


if __name__ == "__main__":
    main()
