"""独立核对旧 A股事实的原 PDF 与新浪缓存，生成待人工确认的统一 pilot。"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from io import TextIOWrapper
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

import pymupdf as fitz

from app.facts.a_share import SINA_FIELDS
from app.facts.metric_dict import by_code
from scripts.p2_gold_contract import GoldFact, GoldManifest

FIXTURES = ROOT / "backend/tests/fixtures"
TICKERS = {
    "000001": ("sz000001", "银行"),
    "600519": ("sh600519", "食品饮料"),
    "601318": ("sh601318", "保险"),
}
STATEMENTS = {
    "balance_sheet": "资产负债表",
    "income_statement": "利润表",
    "cash_flow": "现金流量表",
}


def read(path: Path) -> Any:
    return json.loads(path.read_bytes())


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def number(text: str) -> Decimal:
    raw = text.strip().replace("−", "-")
    if not re.fullmatch(r"(?:-?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?|\(\d[\d,]*(?:\.\d+)?\))", raw):
        raise ValueError(f"原格不是唯一有限金额：{text!r}")
    if raw.startswith("("):
        raw = "-" + raw[1:-1]
    return Decimal(raw.replace(",", ""))


def compact(text: str) -> str:
    return re.sub(r"^(?:[一二三四五六七八九十]+、|\d+[.、])", "", re.sub(r"\s+", "", text))


def cell_text(words: list, bbox: list[float]) -> str:
    """按词中心绑定原格；字形框交叠不把相邻行金额带入当前格。"""
    box = fitz.Rect(bbox)
    selected: list[str] = [
        word[4]
        for word in words
        if box.contains(fitz.Point((word[0] + word[2]) / 2, (word[1] + word[3]) / 2))
    ]
    if len(selected) != 1:
        raise ValueError("原格包含多个词或没有原词，不能唯一确认金额")
    number(selected[0])
    return selected[0]


def page_snapshot(page: Any) -> dict:
    # 立即拷贝原生网格，避免 PyMuPDF 的下一页检测覆盖上一页全局临时状态。
    cells = []
    for table in page.find_tables(strategy="text").tables:
        extracted = table.extract()
        for r, row in enumerate(table.rows):
            for c, box in enumerate(row.cells):
                if box is not None:
                    cells.append({"bbox": list(box), "text": extracted[r][c] or ""})
    return {"words": page.get_text("words"), "cells": cells, "width": page.rect.width}


def locate(table: dict, row: int, col: int, pages: dict[int, dict]) -> dict:
    """仅用旧行名/列期间找原文，期望金额不参与定位。"""
    columns = sorted(int(c) for c in table["period_labels"])
    labels = [compact("".join(r[: columns[0] - 1])) for r in table["grid"]]
    label = labels[row]
    expected_header = table["period_labels"][str(col)]
    year = re.search(r"\d{4}", expected_header)
    if year is None or not label:
        raise ValueError("旧行名或期间为空")
    found = []
    for page_no in table["pages"]:
        page = pages[page_no]
        words = page["words"]
        headers = [w for w in words if w[0] > page["width"] * 0.55 and year[0] in w[4]]
        if len(headers) != 1 or compact(headers[0][4]) != compact(expected_header):
            raise ValueError(f"原页 {page_no} 金额列期间不唯一或不同于旧标签")
        header = headers[0]
        years = [w for w in words if w[0] > page["width"] * 0.55 and re.search(r"202[34]", w[4])]
        left = min(w[0] for w in years) - 15
        groups: list[tuple[float, list]] = []
        for word in sorted(words, key=lambda w: (w[1] + w[3]) / 2):
            y = (word[1] + word[3]) / 2
            if y <= header[3] + 4:
                continue
            if groups and abs(groups[-1][0] - y) < 3:
                groups[-1][1].append(word)
            else:
                groups.append((y, [word]))
        for _, line in groups:
            raw_label = "".join(
                w[4]
                for w in sorted(line, key=lambda w: w[0])
                if w[2] < left and not re.fullmatch(r"[\d().]+", w[4])
            )
            if compact(raw_label) != label:
                continue
            tokens = [w for w in line if abs(w[2] - header[2]) < 4]
            if len(tokens) != 1:
                raise ValueError(f"原页 {page_no} 行 {label} 的金额列不唯一")
            token = tokens[0]
            center = fitz.Point((token[0] + token[2]) / 2, (token[1] + token[3]) / 2)
            boxes = [c for c in page["cells"] if fitz.Rect(c["bbox"]).contains(center)]
            if len(boxes) != 1 or number(boxes[0]["text"]) != number(token[4]):
                raise ValueError(f"原页 {page_no} 原生格框不能唯一包住目标原格")
            found.append(
                {
                    "page": page_no,
                    "bbox": boxes[0]["bbox"],
                    "word_bbox": list(token[:4]),
                    "label": raw_label,
                    "header": header[4],
                    "raw_text": token[4],
                    "geometry_origin": "独立原文行名/年份列与 PyMuPDF text 原生格框",
                }
            )
    if len(found) != labels.count(label):
        raise ValueError(
            f"原行 {label} 的出现次数不同：原文{len(found)}，旧表{labels.count(label)}"
        )
    return found[labels[:row].count(label)]


def sina_value(ticker: str, original: dict) -> Decimal:
    metric = by_code(original["metric"])
    if metric is None:
        raise ValueError("未知指标")
    statement = STATEMENTS[metric.statement.value]
    rows = read(FIXTURES / f"p2/sina-{ticker}-{statement}.json")
    values = {
        Decimal(str(r[label]))
        for r in rows
        if r.get("类型") == "合并期末"
        and r.get("币种") == original["currency"]
        and str(r["报告日"]) == original["period_end"].replace("-", "")
        for label, code in SINA_FIELDS.items()
        if code == original["metric"] and r.get(label) is not None
    }
    if len(values) != 1 or not next(iter(values)).is_finite():
        raise ValueError("同口径新浪原缓存缺失或异值，不算通过")
    result = next(iter(values))
    if result != Decimal(original["sina_value_cny"]):
        raise ValueError("旧新浪标签与原缓存不同")
    return result


def validate() -> tuple[dict, dict | None]:
    originals = read(FIXTURES / "p2/a-share-annual-goldens.json")
    cases = read(FIXTURES / "p1/pdf-review-candidates-v1.json")["cases"]
    pilot = read(FIXTURES / "p2/p2-pilot-v1.json")
    documents = [d for d in pilot["documents"] if d["market"] == "SEC"]
    facts = [f for f in pilot["facts"] if f["document_id"] in {d["document_id"] for d in documents}]
    records, errors = [], []
    inputs: set[Path] = {
        FIXTURES / "p2/a-share-annual-goldens.json",
        FIXTURES / "p2/p2-pilot-v1.json",
        FIXTURES / "p1/pdf-review-candidates-v1.json",
    }
    for ticker, (entity, industry) in TICKERS.items():
        path = ROOT / f"backend/var/samples/a-share/{ticker}-annual.pdf"
        sidecar = path.with_suffix(".json")
        metadata = read(sidecar)
        if metadata["stock"] != ticker or int(metadata["report_year"]) != 2024:
            raise ValueError("归档主体/年度与当前数据包不同")
        table_path = FIXTURES / f"p2/{ticker}-annual-financials.json"
        tables = read(table_path)
        inputs.update((path, sidecar, table_path))
        references = []
        for statement in STATEMENTS.values():
            reference = FIXTURES / f"p2/sina-{ticker}-{statement}.json"
            inputs.add(reference)
            references.append(
                {
                    "path": reference.relative_to(ROOT).as_posix(),
                    "sha256": digest(reference),
                    "source_url": "https://vip.stock.finance.sina.com.cn/corp/go.php/"
                    f"vFD_FinanceSummary/stockid/{ticker}/displaytype/4.phtml",
                    "kind": "sina",
                    "statement": statement,
                    "accession": None,
                }
            )
        doc_id = f"ashare-{ticker}-2024"
        documents.append(
            {
                "document_id": doc_id,
                "entity_key": entity,
                "market": "A_SHARE",
                "industry": industry,
                "report_year": 2024,
                "report_type": "annual",
                "split": "development",
                "previously_consumed": True,
                "source_kind": "native_pdf",
                "artifact": {
                    "path": path.relative_to(ROOT).as_posix(),
                    "sha256": metadata["sha256"],
                    "source_url": metadata["source_url"],
                },
                "references": references,
            }
        )
        with fitz.open(path) as document:
            pages = {n: page_snapshot(document[n - 1]) for t in tables for n in t["pages"]}
            for index, original in enumerate(originals):
                if original["ticker"] != ticker:
                    continue
                case_id = f"ashare-{ticker}-legacy-{index:03d}"
                try:
                    table = next(t for t in tables if t["ordinal"] == original["table"])
                    if digest(path) != table["source_sha256"] or digest(path) != metadata["sha256"]:
                        raise ValueError("源表/PDF/下载摘要不一致")
                    row, col = original["cell"]
                    metric = by_code(original["metric"])
                    if metric is None:
                        raise ValueError("旧标签指标不在词典")
                    year = original["period_end"][:4]
                    point = metric.period_type.value == "point_in_time"
                    expected_header = year + ("年12月31日" if point else "年度")
                    expected_start = None if point else year + "-01-01"
                    if (
                        compact(table["period_labels"][str(col)]) != expected_header
                        or original["period_end"] != year + "-12-31"
                        or original["period_start"] != expected_start
                        or original["scope"] != "consolidated"
                        or original["currency"] != "CNY"
                        or original["sample"] != path.name
                    ):
                        raise ValueError("旧标签主体口径、币种或精确期间与合并年度原列不一致")
                    page_text = "".join(document[n - 1].get_text() for n in table["pages"])
                    if (
                        compact(table["title"]) not in compact(page_text)
                        or "合并" not in table["title"]
                    ):
                        raise ValueError("原文不能确认合并主表标题")
                    eps = original["metric"] in {"basic_eps", "diluted_eps"}
                    scale = 1 if eps else table["scale"]
                    unit = "per_share" if eps else table["unit"]
                    unit_text = (
                        "每股收益（人民币元）"
                        if eps
                        else "人民币百万元"
                        if scale == 1_000_000
                        else "元"
                    )
                    if unit_text not in page_text:
                        raise ValueError("原页单位声明与标签不一致")
                    if ticker == "600519":
                        matches = [
                            c
                            for c in cases
                            if c["source_path"].endswith(path.name)
                            and c["grid"] == table["grid"]
                            and c["candidate_label"] == "healthy"
                        ]
                        if len(matches) != 1 or matches[0]["source_sha256"] != digest(path):
                            raise ValueError("既存原格几何匹配不唯一或原文不同")
                        case = matches[0]
                        if len(case["row_pages"][row]) != 1 or case["row_bboxes"][row][col] is None:
                            raise ValueError("既存页码/原格矩形不唯一")
                        page = case["row_pages"][row][0]
                        box = case["row_bboxes"][row][col]
                        source = {
                            "page": page,
                            "bbox": box,
                            "geometry_origin": "既存 P1 原格框，原 PDF 独立回读",
                        }
                    else:
                        source = locate(table, row, col, pages)
                    page = document[source["page"] - 1]
                    box = fitz.Rect(source["bbox"])
                    if not page.rect.contains(box):
                        raise ValueError("原格矩形越过页面")
                    raw_text = cell_text(pages[source["page"]]["words"], source["bbox"])
                    clip_text = page.get_textbox(box)
                    value = number(raw_text)
                    grid_value = number(table["grid"][row][col])
                    expected = Decimal(original["pdf_value_cny"])
                    if value != grid_value or value * scale != expected:
                        raise ValueError("原 PDF 数字、旧源格与换算标签不同")
                    auxiliary = sina_value(ticker, original)
                    if abs(auxiliary - expected) > Decimal("0.000001") * max(
                        abs(expected), Decimal(1)
                    ):
                        raise ValueError("新浪辅助金额差异超出 1e-6 容差")
                    fact = {
                        "case_id": case_id,
                        "document_id": doc_id,
                        "metric_code": original["metric"],
                        "scope": original["scope"],
                        "period_type": metric.period_type.value,
                        "period_start": original["period_start"],
                        "period_end": original["period_end"],
                        "unit": unit,
                        "scale": scale,
                        "currency": original["currency"],
                        "value": format(value, "f"),
                        "availability": "available",
                        "unavailable_reason": None,
                        "sources": [
                            {
                                "table_ordinal": original["table"],
                                "row": row,
                                "col": col,
                                "page": source["page"],
                                "bbox": source["bbox"],
                            }
                        ],
                        "annotation_origin": "旧标签经原 PDF 与新浪缓存核对；待人工事实确认",
                    }
                    facts.append(fact)
                    records.append(
                        {
                            "case_id": case_id,
                            "ticker": ticker,
                            "metric": original["metric"],
                            "scope": original["scope"],
                            "period_start": original["period_start"],
                            "period_end": original["period_end"],
                            "source_path": path.relative_to(ROOT).as_posix(),
                            "source_sha256": digest(path),
                            "table_ordinal": original["table"],
                            "row": row,
                            "col": col,
                            **source,
                            "raw_pdf_text": raw_text,
                            "textbox_intersection_text": clip_text,
                            "textbox_glyph_overlap": clip_text.strip() != raw_text,
                            "unit": unit,
                            "scale": scale,
                            "raw_value": format(value, "f"),
                            "normalized_cny": format(expected, "f"),
                            "sina_cny": format(auxiliary, "f"),
                            "status": "passed_pending_human_approval",
                        }
                    )
                except (ValueError, KeyError, StopIteration, ArithmeticError) as exc:
                    errors.append(
                        {
                            "case_id": case_id,
                            "ticker": ticker,
                            "metric": original["metric"],
                            "reason": str(exc),
                        }
                    )
    merged: dict[tuple, dict] = {}
    equivalents = []
    for fact in facts:
        identity = GoldFact.model_validate(fact).identity
        if identity not in merged:
            merged[identity] = fact
        elif Decimal(merged[identity]["value"]) != Decimal(fact["value"]):
            errors.append({"case_id": fact["case_id"], "reason": "同一完整事实身份存在异值"})
        else:
            merged[identity]["sources"].extend(fact["sources"])
            equivalents.append(
                {"case_id": fact["case_id"], "merged_into": merged[identity]["case_id"]}
            )
    result: dict[str, Any] = {
        "schema_version": "p2-legacy-label-audit-v1",
        "status": "failed" if errors else "validated_pending_human_approval",
        "total_legacy_labels": len(originals),
        "verified_labels": len(records),
        "errors": errors,
        "per_company": dict(Counter(r["ticker"] for r in records)),
        "equivalent_sources": equivalents,
        "input_hashes": {p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(inputs)},
        "records": records,
    }
    if errors:
        return result, None
    manifest = GoldManifest.model_validate(
        {
            "schema_version": "p2-gold-v1",
            "dataset_id": "p2-data-pilot-v2",
            "purpose": "pilot",
            "frozen_at": datetime.now(UTC).isoformat(),
            "documents": documents,
            "facts": list(merged.values()),
        }
    )
    manifest.verify_artifacts(ROOT)
    result.update(
        documents=len(manifest.documents),
        facts=len(manifest.facts),
        readiness=manifest.readiness(approved=False),
    )
    return result, manifest.model_dump()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=False)
    started = datetime.now(UTC).isoformat()
    result, manifest = validate()
    result["environment"] = {
        "git_head": subprocess.check_output(
            [shutil.which("git") or "git", "rev-parse", "HEAD"], cwd=ROOT
        )
        .decode()
        .strip(),
        "started_at": started,
        "finished_at": datetime.now(UTC).isoformat(),
        "script_sha256": digest(Path(__file__)),
    }
    for name, data in (("audit.json", result), ("pilot.json", manifest)):
        if data is not None:
            (args.out_dir / name).write_text(
                json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
    summary = {k: v for k, v in result.items() if k not in {"records", "input_hashes"}}
    lines = [
        "# P2 原页标签验收与候审包",
        "",
        "## 运行记录",
        "",
        "| 时间 | 代码版本 | 策略 | 结论 |",
        "|---|---|---|---|",
        f"| {result['environment']['started_at']} | `{result['environment']['git_head']}`"
        f" + 核对脚本 | 独立原页与辅助来源 | {result['status']} |",
        "",
        "```json",
        json.dumps(summary, ensure_ascii=False, indent=2),
        "```",
        "",
        "## 逐项人工核对清单",
        "",
        "金额为原格值，单位倍率另行核对；事实待审批；所有报告已使用，无未见 holdout。",
        "",
        "| Case | 公司 | 指标 | 期间 | 原 PDF 页/框 | 原格数字 | 单位/倍率 | 换算 CNY | 辅助 CNY |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in result["records"]:
        lines.append(
            f"| {row['case_id']} | {row['ticker']} | {row['metric']} | {row['period_end']} | "
            f"{row['page']} / {row['bbox']} | {row['raw_value']} | "
            f"{row['unit']} / {row['scale']} | "
            f"{row['normalized_cny']} | {row['sina_cny']} |"
        )
    (args.out_dir / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(summary, ensure_ascii=False))
    print("原页核对记录：" + str((args.out_dir / "report.md").resolve()))
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    cast(TextIOWrapper, sys.stdout).reconfigure(encoding="utf-8")
    raise SystemExit(main())
