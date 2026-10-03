"""从冻结 SEC 原表、内联身份与原格独立建立候审标签，并归档官方参考。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import UTC, date, datetime
from decimal import Decimal
from io import TextIOWrapper
from pathlib import Path
from typing import cast
from xml.etree.ElementTree import Element

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
from scripts.p1_candidate_fingerprint import fingerprint
from scripts.p1_fetch_samples import UA
from scripts.p2_gold_contract import GoldFact
from scripts.p2_original_html import OriginalDOM, text_of
from scripts.p2_prepare_core_data import digest, verify_roster, write_json

# 明确会计概念 -> 指标身份；不调用待测的标签匹配或 companyfacts 适配器制造真值。
CONCEPTS = {
    "Assets": "total_assets",
    "AssetsCurrent": "total_current_assets",
    "CashAndCashEquivalentsAtCarryingValue": "cash_and_equivalents",
    "AccountsReceivableNetCurrent": "accounts_receivable_net",
    "InventoryNet": "inventories",
    "ShortTermInvestments": "short_term_investments",
    "PropertyPlantAndEquipmentNet": "property_plant_equipment",
    "Goodwill": "goodwill",
    "FiniteLivedIntangibleAssetsNet": "intangible_assets",
    "Liabilities": "total_liabilities",
    "LiabilitiesCurrent": "total_current_liabilities",
    "AccountsPayableCurrent": "accounts_payable",
    "ShortTermBorrowings": "short_term_borrowings",
    "LongTermDebtNoncurrent": "long_term_debt",
    "RetainedEarningsAccumulatedDeficit": "retained_earnings",
    "AdditionalPaidInCapital": "additional_paid_in_capital",
    "MinorityInterest": "minority_interest",
    "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest": "total_equity",
    "StockholdersEquity": "total_equity",
    "LiabilitiesAndStockholdersEquity": "total_liabilities_and_equity",
    "IncomeTaxExpenseBenefit": "income_tax_expense",
    "OperatingIncomeLoss": "operating_income",
    "EarningsPerShareBasic": "basic_eps",
    "EarningsPerShareDiluted": "diluted_eps",
    "NetCashProvidedByUsedInOperatingActivities": "cfo_operating",
    "NetCashProvidedByUsedInInvestingActivities": "cfi_investing",
    "NetCashProvidedByUsedInFinancingActivities": "cff_financing",
}

# 独立查看原文主表后固定；财报附注里的季度重述/采用前比较另建扩展，不混入年度主表。
MAIN_TABLES = {
    "aapl-2025": {22, 24, 26},
    "msft-2025": {23, 25, 26},
    "jpm-2025": {328, 332, 337},
    "tsla-2024": {22, 23, 26},
    "amzn-2025": {34, 35, 37},
    "gs-2025": {232, 235, 239},
    "meta-2024": {24, 25, 28},
    "wmt-2025": {49, 51, 53},
    "pg-2024": {29, 31, 33},
    "pep-2024": {27, 35},
    # v3 新增保留成员；ordinal 由概念签名定位探针独立确定（2026-10-03）。
    # 强生的现金流量表被排版拆成两表（83: 经营+投资；85: 筹资），见 CASHFLOW_PARTIAL_TABLES。
    "jnj-2024": {75, 77, 83, 85},
    "nke-2024": {31, 33, 34},
}

# 独立定位确认为主表的现金流量表续表：不满足完整三概念签名，但概念确属本主表。
CASHFLOW_PARTIAL_TABLES = {"jnj-2024": {83, 85}}


def annual_period(period: dict) -> bool:
    if period["period_type"] == "point_in_time":
        return True
    days = (
        date.fromisoformat(period["period_end"]) - date.fromisoformat(period["period_start"])
    ).days
    return 300 <= days <= 380


def number(raw: str) -> Decimal:
    clean = raw.replace("\u00a0", " ").strip()
    if re.fullmatch(r"\(?-?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?\)?", clean) is None:
        raise ValueError("原格不是唯一十进制数，不能剥离内部文字或拼接多值")
    if clean.startswith("(") != clean.endswith(")"):
        raise ValueError("原格括号不配对")
    clean = clean.replace(",", "")
    return -Decimal(clean[1:-1]) if clean.startswith("(") else Decimal(clean)


def original_amount(dom: OriginalDOM, cell: Element) -> tuple[Decimal, str | None]:
    original = text_of(cell)
    if not (original.startswith("(") and not original.endswith(")")):
        return number(original), None
    tr = dom.ancestor(cell, {"tr"})
    siblings = (
        [c for c in tr.iter() if c.tag in {"td", "th"} and dom.ancestor(c, {"tr"}) is tr]
        if tr is not None
        else []
    )
    index = siblings.index(cell)
    if index + 1 >= len(siblings) or text_of(siblings[index + 1]) != ")":
        raise ValueError("左括号跨格，但下一原格不能确认右括号")
    return number(original + ")"), "下一原格独立右括号"


def read_contexts(dom: OriginalDOM, cik: str) -> tuple[dict, dict]:
    contexts, units = {}, {}
    for context in dom.root.iter("xbrli:context"):
        fields = {n.tag.split(":")[-1]: text_of(n) for n in context.iter()}
        if "explicitmember" in fields or "typedmember" in fields:
            continue
        if str(int(fields.get("identifier", "0"))) != cik:
            raise ValueError("原文 context 主体与冻结 CIK 不同")
        if "instant" in fields:
            contexts[context.get("id")] = {
                "period_type": "point_in_time",
                "period_start": None,
                "period_end": fields["instant"],
            }
        elif "startdate" in fields and "enddate" in fields:
            contexts[context.get("id")] = {
                "period_type": "duration",
                "period_start": fields["startdate"],
                "period_end": fields["enddate"],
            }
    for unit in dom.root.iter("xbrli:unit"):
        measures = [text_of(n) for n in unit.iter("xbrli:measure")]
        units[unit.get("id")] = measures
    return contexts, units


def annotate(document: dict, root: Path = ROOT) -> tuple[list[dict], list[dict], list[dict]]:
    dom = OriginalDOM((root / document["artifact"]["path"]).read_bytes())
    contexts, units = read_contexts(dom, document["entity_key"])
    candidates: dict[tuple[object, ...], dict] = {}
    proofs, diagnostics = [], []
    for ordinal, table in enumerate(dom.root.iter("table")):
        if ordinal not in MAIN_TABLES[document["document_id"]]:
            continue
        inline = [n for n in table.iter("ix:nonfraction") if dom.ancestor(n, {"table"}) is table]
        concepts = {n.get("name", "").split(":")[-1] for n in inline}
        # 只选原文完整三大主表；注释/分部/母公司及维度 context 不作为合并真值。
        balance = {"Assets", "LiabilitiesAndStockholdersEquity"} <= concepts
        income = {"IncomeTaxExpenseBenefit", "EarningsPerShareDiluted"} <= concepts
        cashflow = {
            "NetCashProvidedByUsedInOperatingActivities",
            "NetCashProvidedByUsedInInvestingActivities",
            "NetCashProvidedByUsedInFinancingActivities",
        } <= concepts
        # 独立定位确认为现金流量表续表的 ordinal 按原样放行；不放宽未定位的表。
        cashflow_continuation = ordinal in CASHFLOW_PARTIAL_TABLES.get(document["document_id"], ())
        if not (balance or income or cashflow or cashflow_continuation):
            continue
        locations = dom.table_locations(table)
        for node in inline:
            concept = node.get("name", "").split(":")[-1]
            if concept not in CONCEPTS:
                continue
            if concept == "StockholdersEquity" and (
                "MinorityInterest" in concepts
                or "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"
                in concepts
            ):
                continue
            period = contexts.get(node.get("contextref"))
            if (
                period is None
                or not annual_period(period)
                or period["period_end"] > f"{document['report_year']}-12-31"
            ):
                continue
            cell = dom.ancestor(node, {"td", "th"})
            if cell is None or cell not in locations:
                continue
            try:
                metric = CONCEPTS[concept]
                expected_measures = (
                    ["iso4217:USD", "xbrli:shares"]
                    if metric in {"basic_eps", "diluted_eps"}
                    else ["iso4217:USD"]
                )
                if units.get(node.get("unitref")) != expected_measures:
                    raise ValueError("原文单位不是明确 USD / USD每股")
                original = text_of(cell)
                value, presentation = original_amount(dom, cell)
                inline_value = number(text_of(node))
                if node.get("sign") == "-":
                    inline_value = -abs(inline_value)
                if value != inline_value:
                    raise ValueError("完整原格与内联原值/符号不同")
                power = int(node.get("scale", "0"))
                unit = (
                    "per_share"
                    if metric in {"basic_eps", "diluted_eps"}
                    else {0: "元", 3: "thousand", 6: "million", 9: "billion"}.get(power)
                )
                if unit is None or power < 0 or (unit == "per_share" and power != 0):
                    raise ValueError("未知原格倍率，必须人工核对")
                row, col = locations[cell]
                fact = GoldFact.model_validate(
                    {
                        "case_id": f"{document['document_id']}-{metric}-{period['period_end']}",
                        "document_id": document["document_id"],
                        "metric_code": metric,
                        "scope": "consolidated",
                        **period,
                        "unit": unit,
                        "scale": 10**power,
                        "currency": "USD",
                        "value": format(value, "f"),
                        "availability": "available",
                        "unavailable_reason": None,
                        "sources": [
                            {
                                "table_ordinal": ordinal,
                                "row": row,
                                "col": col,
                                "page": None,
                                "bbox": None,
                            }
                        ],
                        "annotation_origin": (
                            "独立原文 DOM 格、原始内联概念/上下文/单位；待完整人工确认"
                        ),
                    }
                )
                identity = fact.identity
                if identity in candidates:
                    previous = candidates[identity]
                    if Decimal(previous["value"]) != value:
                        raise ValueError("同一原文合并身份出现不同值，不能静默选择")
                    previous["sources"].extend(fact.model_dump()["sources"])
                else:
                    candidates[identity] = fact.model_dump()
                tr = dom.ancestor(cell, {"tr"})
                proofs.append(
                    {
                        "case_id": fact.case_id,
                        "source": fact.sources[0].model_dump(),
                        "concept": node.get("name"),
                        "contextref": node.get("contextref"),
                        "period": period,
                        "unit_measures": expected_measures,
                        "scale_power": power,
                        "original_cell": original,
                        "inline_text": text_of(node),
                        "inline_sign": node.get("sign"),
                        "row_text": text_of(tr) if tr is not None else "",
                        "presentation_proof": presentation,
                        "statement_context": "balance"
                        if balance
                        else "income"
                        if income
                        else "cashflow",
                    }
                )
            except ValueError as exc:
                diagnostics.append(
                    {
                        "document_id": document["document_id"],
                        "table_ordinal": ordinal,
                        "concept": concept,
                        "cell": text_of(cell),
                        "reason": str(exc),
                    }
                )
    return list(candidates.values()), proofs, diagnostics


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--references-from", type=Path)
    args = parser.parse_args()
    roster = verify_roster(args.roster)
    out = args.out_dir.resolve()
    if not out.is_relative_to(ROOT / "backend/var"):
        parser.error("输出须位于 backend/var 下")
    out.mkdir(parents=True, exist_ok=False)
    code = fingerprint()
    facts, proofs, diagnostics, docs = [], [], [], []
    reference_snapshot = (
        json.loads(args.references_from.read_bytes()) if args.references_from else None
    )
    cached = (
        {d["document_id"]: d for d in reference_snapshot["documents"]} if reference_snapshot else {}
    )
    with httpx.Client(timeout=120, headers={"User-Agent": UA}) as client:
        for doc in roster["documents"]:
            if doc["market"] != "SEC":
                continue
            selected, evidence, warnings = annotate(doc)
            facts.extend(selected)
            proofs.extend(evidence)
            diagnostics.extend(warnings)
            source = (
                f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(doc['entity_key']):010d}.json"
            )
            if doc["document_id"] in cached:
                reference = cached[doc["document_id"]]["references"][0]
                path = ROOT / reference["path"]
                if digest(path) != reference["sha256"] or reference["source_url"] != source:
                    raise ValueError("官方参考快照 hash/主体 URL 变化")
            else:
                # --references-from 只复用已缓存成员；新成员（如 v3 新保留集）照常下载。
                response = client.get(source)
                response.raise_for_status()
                path = out / (doc["entity_key"] + "-companyfacts.json")
                with path.open("xb") as output:
                    output.write(response.content)
            payload = json.loads(path.read_bytes())
            if str(int(payload["cik"])) != doc["entity_key"]:
                raise ValueError("官方参考主体与原报告不同")
            raw_accession = re.search(r"/data/\d+/(\d{18})/", doc["artifact"]["source_url"])
            if raw_accession is None:
                raise ValueError("原报告缺 accession")
            accession = (
                raw_accession[1][:10] + "-" + raw_accession[1][10:12] + "-" + raw_accession[1][12:]
            )
            doc = {
                **doc,
                "references": [
                    {
                        "path": path.relative_to(ROOT).as_posix(),
                        "sha256": digest(path),
                        "source_url": source,
                        "kind": "sec_companyfacts",
                        "accession": accession,
                        "statement": None,
                    }
                ],
            }
            docs.append(doc)
            print(
                doc["document_id"],
                "独立原文事实",
                len(selected),
                "诊断",
                len(warnings),
                "官方缓存",
                path.stat().st_size,
            )
    if fingerprint() != code:
        raise ValueError("标注过程中生产代码发生变化")
    result = {
        "schema_version": "p2-sec-original-labels-v1",
        "status": "pending_human_review",
        "created_at": datetime.now(UTC).isoformat(),
        "roster_sha256": digest(args.roster),
        "annotator_sha256": digest(Path(__file__)),
        "dom_reader_sha256": digest(ROOT / "scripts/p2_original_html.py"),
        "production_sha256": code,
        "documents": docs,
        "facts": facts,
        "original_proofs": proofs,
        "diagnostics": diagnostics,
        "counts": {
            "documents": len(docs),
            "facts": len(facts),
            "per_document": dict(Counter(f["document_id"] for f in facts)),
            "diagnostics": len(diagnostics),
        },
    }
    write_json(out / "sec-labels.json", result)
    print(json.dumps(result["counts"], ensure_ascii=False))
    print("SEC候审包：", str(out / "sec-labels.json"))
    return 0


if __name__ == "__main__":
    cast(TextIOWrapper, sys.stdout).reconfigure(encoding="utf-8")
    raise SystemExit(main())
