"""v5 独立原格标注：显式声明页、日期列与合并行区；不运行生产解析。"""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
from app.facts.metric_dict import by_code
from scripts import p2_build_fresh_core as fresh
from scripts.p2_annotate_pdf_core import LABELS, amount_cells
from scripts.p2_gold_contract import GoldFact
from scripts.p2_validate_legacy_labels import compact, number


def original_label(words: list, label_box: list | tuple, label_right: float) -> str:
    """原生网格可能裁掉科目左侧字，行名必须从完整原词层独立恢复。"""
    selected = [
        word
        for word in words
        if (word[0] + word[2]) / 2 < label_right
        and label_box[1] <= (word[1] + word[3]) / 2 < label_box[3]
    ]
    return compact("".join(word[4] for word in sorted(selected, key=lambda w: (w[1], w[0]))))


def annotate_pdf(document: dict, plan: dict) -> tuple[list[dict], list[dict], list[dict]]:
    """只从冻结空间计划中的原格标注；金额和生产输出不参与定位。"""
    if (plan["unit"], plan["scale"], plan["currency"], plan["scope"]) != (
        "元",
        1,
        "CNY",
        "consolidated",
    ):
        raise ValueError("本版本只标注明确人民币元的合并资产负债表")
    if len(plan["period_ends"]) != len(plan["column_regions"]):
        raise ValueError("日期与金额列数量不一致")
    facts: dict[tuple, dict] = {}
    proofs, diagnostics = [], []
    ordinal = 0
    with pymupdf.open(ROOT / document["artifact"]["path"]) as pdf:
        for page_no in plan["pages"]:
            declaration = plan["declaration_pages"][str(page_no)]
            if declaration > page_no or declaration not in plan["pages"]:
                raise ValueError("续页声明须来自同一合并主表的前页")
            text = compact(pdf[declaration - 1].get_text())
            if not all(token in text for token in plan["required_text"]):
                raise ValueError("声明页缺少固定主体、日期或人民币元证据")
            lo_y, hi_y = plan["row_regions"][str(page_no)]
            if lo_y >= hi_y:
                raise ValueError("合并行区域为空")
            # 防止续页同页母公司表进入计划中的合并区域。
            for word in pdf[page_no - 1].get_text("words"):
                if "母公司资产负债表" in word[4] and word[1] < hi_y:
                    raise ValueError("合并行区域跨入母公司资产负债表")
        for page_no, page in enumerate(pdf, start=1):
            if page_no > max(plan["pages"]):
                break
            words = page.get_text("words") if page_no in plan["pages"] else []
            for strategy in ("lines", "text"):
                for table in page.find_tables(strategy=strategy).tables:
                    table_ordinal = ordinal
                    ordinal += 1
                    if page_no not in plan["pages"]:
                        continue
                    lo_y, hi_y = plan["row_regions"][str(page_no)]
                    for row_index, row in enumerate(table.extract()):
                        label_box = table.rows[row_index].cells[0]
                        grid_label = compact(row[0] or "") if row else ""
                        label = (
                            original_label(words, label_box, plan["label_right"])
                            if label_box
                            else ""
                        )
                        code = LABELS.get(label)
                        metric = by_code(code) if code else None
                        if (
                            metric is None
                            or metric.statement.value != "balance_sheet"
                            or label_box is None
                            or not lo_y <= (label_box[1] + label_box[3]) / 2 < hi_y
                        ):
                            continue
                        cells = amount_cells(
                            words, table.rows[row_index].cells, plan["numeric_left"]
                        )
                        for end, (lo_x, hi_x) in zip(
                            plan["period_ends"], plan["column_regions"], strict=True
                        ):
                            candidates = [c for c in cells if lo_x <= c[0] <= hi_x]
                            if len(candidates) != 1:
                                diagnostics.append(
                                    {
                                        "document_id": document["document_id"],
                                        "page": page_no,
                                        "table_ordinal": table_ordinal,
                                        "row": row_index,
                                        "label": label,
                                        "period_end": end,
                                        "strategy": strategy,
                                        "reason": "固定日期列无唯一金额原词；不猜数或移向其他列",
                                    }
                                )
                                continue
                            _, col, box, raw = candidates[0]
                            fact = GoldFact.model_validate(
                                {
                                    "case_id": f"{document['document_id']}-{code}-{end}",
                                    "document_id": document["document_id"],
                                    "metric_code": code,
                                    "scope": plan["scope"],
                                    "period_type": "point_in_time",
                                    "period_start": None,
                                    "period_end": end,
                                    "unit": plan["unit"],
                                    "scale": plan["scale"],
                                    "currency": plan["currency"],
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
                                        "独立原页合并主表、声明页、日期列与唯一金额原词；待人工确认"
                                    ),
                                }
                            )
                            if fact.identity in facts:
                                existing = facts[fact.identity]
                                if Decimal(existing["value"]) != Decimal(fact.value or ""):
                                    raise ValueError(
                                        f"两种原生网格同身份异值，拒绝挑选：{fact.case_id}；"
                                        f"已有={existing['value']},来源={existing['sources']}；"
                                        f"新增={fact.value},来源={fact.sources[0].model_dump()}"
                                    )
                                existing["sources"].extend(fact.model_dump()["sources"])
                            else:
                                facts[fact.identity] = fact.model_dump()
                            proofs.append(
                                {
                                    "case_id": fact.case_id,
                                    "source": fact.sources[0].model_dump(),
                                    "original_cell": raw,
                                    "label": label,
                                    "native_grid_label": grid_label,
                                    "strategy": strategy,
                                    "declaration_page": plan["declaration_pages"][str(page_no)],
                                    "period_end": end,
                                    "column_region": [lo_x, hi_x],
                                    "row_region": [lo_y, hi_y],
                                    "declaration_text": compact(
                                        pdf[plan["declaration_pages"][str(page_no)] - 1].get_text()
                                    )[:450],
                                }
                            )
    return list(facts.values()), proofs, diagnostics


if __name__ == "__main__":
    # 复用已有冻结/旧审批沿用/官方原始行核对及独立原格审计；保留历史标注器字节。
    fresh.annotate_pdf = annotate_pdf
    raise SystemExit(fresh.main())
