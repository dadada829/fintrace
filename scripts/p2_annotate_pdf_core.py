"""P2 独立 PDF 候审标注：原页行名、期间列、金额原词及原生格框。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from io import TextIOWrapper
from pathlib import Path
from typing import Any, cast

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
from app.facts.metric_dict import by_code
from scripts.p1_candidate_fingerprint import fingerprint
from scripts.p2_gold_contract import GoldFact
from scripts.p2_prepare_core_data import digest, verify_roster, write_json
from scripts.p2_validate_legacy_labels import cell_text, compact, number

# 原页独立审阅所得的物理页码；不是打印页码，也不参考生产定位或事实输出。
PAGES = {
    "600036": [134, 138],
    "000333": [156],
    "002594": [142],
    "600276": [144],
    "600031": [90, 94],
    "600887": [87],
    "601088": [136],
    # v3 新增保留成员；物理页由独立原字层核对确定（2026-10-03，
    # 见 docs/reviews/2026-10-03-p2-next-core-data.md 的 inspect-native-v3-pages）。
    "600690": [117, 118, 119],
    "601633": [171, 172],
    # 000001/600519/601318 无条目是刻意的：其原格标签经 p2-data-pilot-v2
    # 原样保留进 manifest（build 的 preserved 路径），在此重标会产生重复身份。
}
# 每股票的双年度表头 y 窗口覆盖（原页实测证据，2026-10-03）：
# 海尔智家 p117 列头在 y≈435.5、p119 在 y≈686.5（页首审计块把表推到下方）；
# 各页另有的标题日期行孤立"2024"（y≈393/644）无同排"2023"，成对唯一性校验拦住误配。
HEADER_Y_WINDOWS = {
    "600690": (250, 750),
}
# 续页 -> 声明页：续页不重复打印"合并/人民币/年度头"，列锚点与单位声明继承声明页。
# 海尔智家 BS 跨 p117-119；p118 无年份词（实测），p119 表头 x 与 p117 相同（350.5/447）
# 但页内无"合并"字样，统一走继承更一致且 proof 如实记录。
CONTINUATION_PAGES = {
    "600690": {118: 117, 119: 117},
}
# 合并/母公司报表同页时的合并段上界（原页实测：母公司标题 y，2026-10-03）。
# 海尔智家 p119 下半页开始母公司资产负债表（其货币资金 8,721,089,765.37 与合并口径
# 55,583,842,589.70 同身份异值——标注器的同身份冲突护栏当场拦下，正是设计行为）。
BALANCE_SCOPE_MAX_Y = {
    "600690": {119: 624.0},
}
LABELS = {
    "货币资金": "cash_and_equivalents",
    "应收账款": "accounts_receivable_net",
    "存货": "inventories",
    "其他应收款": "other_receivables",
    "其他流动资产": "other_current_assets",
    "流动资产合计": "total_current_assets",
    "固定资产": "property_plant_equipment",
    "无形资产": "intangible_assets",
    "商誉": "goodwill",
    "递延所得税资产": "deferred_tax_assets",
    "非流动资产合计": "total_noncurrent_assets",
    "资产总计": "total_assets",
    "资产合计": "total_assets",
    "合同资产": "contract_assets",
    "其他资产": "other_assets",
    "贷款和垫款": "total_loans",
    "客户存款": "deposits",
    "短期借款": "short_term_borrowings",
    "应付账款": "accounts_payable",
    "其他应付款": "other_payables",
    "流动负债合计": "total_current_liabilities",
    "负债合计": "total_liabilities",
    "未分配利润": "retained_earnings",
    "利息收入": "interest_income",
    "利息支出": "interest_expense",
    "净利息收入": "net_interest_income",
    "手续费及佣金收入": "fee_commission_income",
    "手续费及佣金支出": "fee_commission_expense",
    "净手续费及佣金收入": "net_fee_commission_income",
    "营业收入合计": "total_revenue",
    "营业总收入": "total_operating_revenue",
}


def amount_cells(words: list, boxes: list, numeric_left: float) -> list:
    result = []
    for col, bbox in enumerate(boxes):
        if bbox is None or col == 0:
            continue
        try:
            raw_number = cell_text(words, list(bbox))
        except ValueError:
            continue
        box = pymupdf.Rect(bbox)
        token = next(
            w for w in words if box.contains(pymupdf.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2))
        )
        # 以原词的位置划分附注/金额列；原生格框可能宽到跨过年度头的左边界。
        center = (token[0] + token[2]) / 2
        if center >= numeric_left:
            result.append((center, col, list(bbox), raw_number))
    return sorted(result)


def in_scope_row(statement: str, label_bbox: list | None, scope_y: float) -> bool:
    return not scope_y or (
        statement == "income_statement" and label_bbox is not None and label_bbox[1] >= scope_y
    )


def annotate(document: dict, root: Path = ROOT) -> tuple[list[dict], list[dict], list[dict]]:
    stock = document["entity_key"][-6:]
    result: dict[tuple[object, ...], dict] = {}
    proofs, diagnostics = [], []
    pages = PAGES[stock]
    ordinal = 0
    declaration_anchor: dict[int, float] = {}
    declared_scale_unit: dict[int, tuple[int, str]] = {}
    with pymupdf.open(root / document["artifact"]["path"]) as pdf:
        currency_evidence = ""
        if stock == "002594":
            currency_evidence = re.sub(r"\s+", "", pdf[157].get_text())
            phrase = "本公司记账本位币和编制本财务报表所采用的货币均为人民币"
            if phrase not in currency_evidence or "人民币千元为单位表示" not in currency_evidence:
                raise ValueError("比亚迪本财务报表的人民币千元声明不能确认")
            currency_evidence = currency_evidence[currency_evidence.index(phrase) :][:210]
        for page_index in range(max(pages)):
            page = pdf[page_index]
            page_no = page_index + 1
            words = page.get_text("words") if page_no in pages else []
            raw_text = page.get_text() if page_no in pages else ""
            text = re.sub(r"\s+", "", raw_text)
            if page_no in pages:
                # 续页（如海尔 BS p118）不重复"合并/人民币/年度头"打印，列锚点继承声明页；
                # 声明页必须先行处理（页序升序）并通过全部独立检查。续页映射须指向本股票
                # PAGES 内的声明页，防止把任意页当成已声明报表的一部分。
                continuation_of = CONTINUATION_PAGES.get(stock, {}).get(page_no)
                scope_y = 0.0
                if continuation_of is None:
                    if stock == "600031" and page_no == 94:
                        titles = [w for w in words if w[4] == "合并利润表"]
                        if len(titles) != 1:
                            raise ValueError("同页合并利润表标题不唯一")
                        scope_y = titles[0][1]
                    if "合并" not in text or "2024" not in text or "2023" not in text:
                        raise ValueError("声明原页缺少合并报表/双年度依据")
                    if stock == "000333" and not (
                        "合并及公司资产负债表" in text and "合并合并公司公司" in text
                    ):
                        raise ValueError("美的并列主体列不能确认为前两列合并、后两列公司")
                    if stock != "002594" and "人民币" not in text:
                        raise ValueError("原页未声明人民币，不能默认 CNY")
                    scale = 1_000_000 if "百万元" in text else 1000 if "千元" in text else 1
                    unit = {1: "元", 1000: "千", 1_000_000: "百万"}[scale]
                    y_lo, y_hi = (
                        (scope_y, scope_y + 125)
                        if scope_y
                        else HEADER_Y_WINDOWS.get(stock, (100, 240))
                    )
                    years = [
                        w
                        for w in words
                        if re.fullmatch(r"202[34](?:年)?", w[4])
                        and y_lo < w[1] < y_hi
                        and w[0] > page.rect.width * 0.4
                    ]
                    pairs = [
                        (a, b)
                        for a in years
                        if "2024" in a[4]
                        for b in years
                        if "2023" in b[4] and a[0] < b[0] and abs(a[1] - b[1]) < 4
                    ]
                    if not pairs:
                        raise ValueError("原页双年度列不唯一或无法确认")
                    current, previous = min(pairs, key=lambda pair: pair[0][0])
                    numeric_left = current[0] - 20
                    header_proof: list[list[Any] | str] = [list(current), list(previous)]
                    declaration_anchor[page_no] = numeric_left
                    declared_scale_unit[page_no] = (scale, unit)
                else:
                    anchor = declaration_anchor.get(continuation_of)
                    inherited = declared_scale_unit.get(continuation_of)
                    if anchor is None or inherited is None:
                        raise ValueError("续页的声明页未先通过双年度定位")
                    numeric_left = anchor
                    scale, unit = inherited
                    header_proof = [f"继承声明页 {continuation_of} 的双年度列锚点"]
            for strategy in ("lines", "text"):
                finder = page.find_tables(strategy=strategy)
                for table in finder.tables:
                    table_ordinal = ordinal
                    ordinal += 1
                    if page_no not in pages:
                        continue
                    grid = table.extract()
                    for row_index, row in enumerate(grid):
                        label = compact(row[0] or "") if row else ""
                        metric_code = LABELS.get(label)
                        if metric_code is None:
                            continue
                        metric = by_code(metric_code)
                        if metric is None:
                            raise ValueError("人工行名映射引用未知指标")
                        if not in_scope_row(
                            metric.statement.value, table.rows[row_index].cells[0], scope_y
                        ):
                            continue
                        balance_max_y = BALANCE_SCOPE_MAX_Y.get(stock, {}).get(page_no)
                        if (
                            balance_max_y is not None
                            and metric.statement.value == "balance_sheet"
                            and table.rows[row_index].cells[0] is not None
                            and table.rows[row_index].cells[0][1] >= balance_max_y
                        ):
                            # 本页合并段上界之外的同类行属于母公司报表，不冒充合并口径。
                            continue
                        native_cells = amount_cells(
                            words, table.rows[row_index].cells, numeric_left
                        )
                        if len(native_cells) < 2:
                            diagnostics.append(
                                {
                                    "document_id": document["document_id"],
                                    "page": page_no,
                                    "table_ordinal": table_ordinal,
                                    "strategy": strategy,
                                    "row": row_index,
                                    "label": label,
                                    "reason": "两个独立金额原词/格框不足",
                                }
                            )
                            continue
                        # 金额列的顺序由原页年度头和美的合并/公司头独立确认；不按期望数值寻找格。
                        for year, (_, col, box, raw_number) in zip(
                            (2024, 2023), native_cells[:2], strict=True
                        ):
                            period_type = metric.period_type.value
                            fact = GoldFact.model_validate(
                                {
                                    "case_id": f"{document['document_id']}-{metric_code}-{year}",
                                    "document_id": document["document_id"],
                                    "metric_code": metric_code,
                                    "scope": "consolidated",
                                    "period_type": period_type,
                                    "period_start": f"{year}-01-01"
                                    if period_type == "duration"
                                    else None,
                                    "period_end": f"{year}-12-31",
                                    "unit": unit,
                                    "scale": scale,
                                    "currency": "CNY",
                                    "value": format(number(raw_number), "f"),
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
                                        "独立原页行名/期间/主体列与金额原词中心；待完整人工确认"
                                    ),
                                }
                            )
                            if fact.identity in result:
                                existing = result[fact.identity]
                                if Decimal(existing["value"]) != Decimal(cast(str, fact.value)):
                                    raise ValueError("原页同身份出现不同金额，不能按策略优先级猜测")
                                existing["sources"].extend(fact.model_dump()["sources"])
                            else:
                                result[fact.identity] = fact.model_dump()
                            proofs.append(
                                {
                                    "case_id": fact.case_id,
                                    "label": label,
                                    "source": fact.sources[0].model_dump(),
                                    "original_word": raw_number,
                                    "native_cell_text": grid[row_index][col],
                                    "strategy": strategy,
                                    "header_words": header_proof,
                                    "scope_region_y_min": scope_y,
                                    "statement_opening": (
                                        raw_text[raw_text.index("合并利润表") :][:650]
                                        if scope_y
                                        else raw_text[:650]
                                    ),
                                    "unit": unit,
                                    "scale": scale,
                                    "currency_evidence": currency_evidence
                                    or (
                                        f"继承声明页 {continuation_of} 的人民币/单位声明"
                                        if continuation_of is not None
                                        else "原页明确人民币单位声明"
                                    ),
                                }
                            )
            if page_no in pages:
                print(document["document_id"], "原页", page_no, "累计独立身份", len(result))
    return list(result.values()), proofs, diagnostics


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    roster = verify_roster(args.roster)
    out = args.out_dir.resolve()
    if not out.is_relative_to(ROOT / "backend/var"):
        parser.error("输出须位于 backend/var 下")
    out.mkdir(parents=True, exist_ok=False)
    code = fingerprint()
    facts, proofs, diagnostics = [], [], []
    for document in roster["documents"]:
        if document["entity_key"][-6:] not in PAGES or document["market"] != "A_SHARE":
            continue
        chosen, evidence, warnings = annotate(document)
        facts.extend(chosen)
        proofs.extend(evidence)
        diagnostics.extend(warnings)
    if fingerprint() != code:
        raise ValueError("标注过程中生产代码指纹变化")
    result = {
        "schema_version": "p2-pdf-original-labels-v1",
        "status": "pending_human_review",
        "created_at": datetime.now(UTC).isoformat(),
        "roster_sha256": digest(args.roster),
        "annotator_sha256": digest(Path(__file__)),
        "production_sha256": code,
        "facts": facts,
        "original_proofs": proofs,
        "diagnostics": diagnostics,
        "counts": {
            "facts": len(facts),
            "per_document": dict(Counter(f["document_id"] for f in facts)),
            "diagnostics": len(diagnostics),
        },
    }
    write_json(out / "pdf-labels.json", result)
    print(json.dumps(result["counts"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    cast(TextIOWrapper, sys.stdout).reconfigure(encoding="utf-8")
    raise SystemExit(main())
