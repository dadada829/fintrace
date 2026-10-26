"""只读复核既有 Alphabet／NVIDIA 原件及八项年度主表输入，不重复业务判断。"""

# 固定根目录先加入模块路径；仅输出最终计数。
# ruff: noqa: E402, T201

from __future__ import annotations

import hashlib
import json
import socket
import sys
from dataclasses import asdict
from datetime import date
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
from scripts.p3_public_corpus import inventory

from app.facts.extractor import extract_facts
from app.ingest.parser import parse_document

PRIOR = ROOT / "docs/review/2026-10-25-p5-r06-r12-review-evidence"
DATASET = ROOT / "docs/review/2026-10-26-p5-r12-cvx-timing-evidence/dataset-with-r12-timing.json"
CIKS = {"GOOG": "1652044", "NVDA": "1045810"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n").encode()


def save(path, value):
    raw = encoded(value)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError(f"冻结材料变化：{path.name}")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)


def source_guard(case, protected, dataset):
    source = case["source"]
    matched = [d for d in dataset["documents"] if d["file_sha256"] == source["sha256"]]
    if (
        source["cik"] in protected
        or len(matched) != 1
        or not (matched[0]["content_exposed"] and matched[0]["split"] == "dev")
    ):
        raise ValueError("仅可读取已曝光且排除保护主体的固定原件")
    path = (ROOT / source["local_path"]).resolve(strict=True)
    if not path.is_relative_to((ROOT / "backend/var").resolve()):
        raise ValueError("原件路径越界")
    raw = path.read_bytes()
    if len(raw) != source["bytes"] or sha(raw) != source["sha256"]:
        raise ValueError("冻结原件字节不符")
    return raw


def validate_candidates(expected, actual):
    def order(candidate):
        return candidate["source_table_ordinal"], candidate["source_cell"]

    if len(actual) != 4 or sorted(expected, key=order) != sorted(actual, key=order):
        raise ValueError("双年度四项原生候选未与原复核源格全字段一致")
    for candidate in actual:
        if candidate["source_authority"] != "statement" or (
            candidate["currency"],
            candidate["scale"],
            candidate["scope"],
            candidate["period_type"],
            candidate["period_precision"],
        ) != ("USD", 1_000_000, "consolidated", "duration", "exact"):
            raise ValueError("年度主表的币种、期间、主体或量级不符")


def arithmetic(candidates, periods):
    if len(candidates) != 4:
        raise ValueError("双年度指标缺失或重复")
    values = {(c["metric_code"], c["period_end"]): Decimal(c["value"]) for c in candidates}
    ends = [p["end"] for p in periods]
    if set(values) != {
        (metric, end) for metric in ("total_revenue", "cfo_operating") for end in ends
    }:
        raise ValueError("双年度指标缺失或重复")
    with localcontext() as context:
        context.prec = 28
        growth, exact = {}, {}
        for metric in ("total_revenue", "cfo_operating"):
            previous, current = [values[(metric, end)] for end in ends]
            if previous <= 0:
                raise ValueError("增速分母必须为正")
            growth[metric] = (current - previous) / previous
            exact[metric] = (Fraction(current) - Fraction(previous)) / Fraction(previous)
        difference = growth["total_revenue"] - growth["cfo_operating"]
        fraction = exact["total_revenue"] - exact["cfo_operating"]
        once = Decimal(fraction.numerator) / Decimal(fraction.denominator)
        if abs(difference - once) > Decimal("1e-26"):
            raise ValueError("独立有理数与 Decimal28 重算差异超过舍入边界")
    return {
        "growth_decimal": {k: str(v) for k, v in growth.items()},
        "difference_decimal": str(difference),
        "independent_fraction": str(fraction),
        "fraction_decimal28": str(once),
        "sequential_rounding_delta": str(difference - once),
    }


def build():
    _, registry = inventory()
    protected = {
        d.entity_key
        for d in registry.roster.documents
        if registry.index()[d.document_id].split == "holdout"
    }
    prior = load(PRIOR / "candidates.json")
    dataset = load(DATASET)
    response = load(PRIOR / "review-response.json")
    records = []
    for ticker, cik in CIKS.items():
        case = next(c for c in prior if c["source"]["cik"] == cik and c["rule_code"] == "R06")
        raw = source_guard(case, protected, dataset)
        parsed = parse_document(raw, filename=case["source"]["file"])
        facts, gaps = extract_facts(parsed.tables, parsed.blocks)
        expected = [c["candidate"] for c in case["cells"]]
        periods = [{k: p[k] for k in ("kind", "start", "end")} for p in case["periods"]]
        tables = {c["source_table_ordinal"] for c in expected}
        actual_facts = [
            f
            for f in facts
            if f.metric_code in {"total_revenue", "cfo_operating"}
            and f.source_table_ordinal in tables
            and f.source_authority == "statement"
            and (str(f.period_start), str(f.period_end))
            in {(p["start"], p["end"]) for p in periods}
        ]
        if not all(f.is_complete() for f in actual_facts):
            raise ValueError("真实候选不是完整事实输入")
        actual = json.loads(encoded([asdict(f) for f in actual_facts]))
        validate_candidates(expected, actual)
        lengths = [
            (date.fromisoformat(p["end"]) - date.fromisoformat(p["start"])).days + 1
            for p in periods
        ]
        if (
            case["case_id"] not in response["case_ids_in_question"]
            or not response["user_source_checked"]
        ):
            raise ValueError("既有复核意见未覆盖本案")
        records.append(
            {
                "ticker": ticker,
                "case_id": case["case_id"],
                "source": case["source"] | {"ticker": ticker, "entity_key": cik},
                "periods": periods,
                "period_days": lengths,
                "expected": actual,
                "candidate_count": 4,
                "parsed_tables": len(parsed.tables),
                "parsed_blocks": len(parsed.blocks),
                "total_native_candidates": len(facts),
                "total_extraction_gaps": len(gaps),
                "diagnostic_calculation": arithmetic(actual, periods),
                "review_response_sha256": sha((PRIOR / "review-response.json").read_bytes()),
                "existing_notice": response["response_exact"],
                "rule_gold_projection": "deferred_direction_mismatch"
                if ticker == "GOOG"
                else "existing_source_positive",
                "new_gold": 0,
                "new_judgment": False,
                "comparison_policy_adopted_for_this_case": False,
                "threshold_selected": False,
            }
        )
    return {
        "producer_commit": "116d54d",
        "baseline_commit": "71057dc",
        "protected_overlap": 0,
        "cases": records,
        "dataset_sha256": sha(DATASET.read_bytes()),
        "new_source_families": 0,
        "new_gold": 0,
        "database_writes": 0,
        "model_send_attempts": 0,
        "cadence": (
            "完成可独立验收阶段后本地提交并自动推进下一授权阶段；业务决策及冻结边界仍需原有条件"
        ),
    }


if __name__ == "__main__":
    with patch.object(socket.socket, "connect", side_effect=ValueError("本阶段禁止网络")):
        result = build()
    save(BASE / "source-spec.json", result)
    print("两份既有原件、八项年度主表候选全字段复核通过；数据库写入、模型、新 Gold 均为 0")
