"""从已批准 P2 原文/真值制作 50 条公开指南试点草案；不读取新报告或声明独立复核通过。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from app.ingest.parser import parse_document
from scripts.p2_original_html import OriginalDOM, text_of
from scripts.p3_evidence_match import SourceCatalog, SourceContext, SourceUnit, parse_number
from scripts.p3_gold_contract import (
    AnswerSlot,
    Calculation,
    Case,
    Document,
    FactTruth,
    FinancialIdentity,
    GoldManifest,
    Locator,
    Source,
    canonical_sha256,
    content_sha256,
    normalize_quote,
)
from scripts.p3_quote_contract import load_frozen_contract
from scripts.p3_split_contract import DocumentPlan, audit_registry, register_gold

P2_HASH = "a96d3f09981308749720c77de211695786609921a796451df08161869efaebe7"
DOCS = ("aapl-2025", "tsla-2024", "ashare-000001-2024", "ashare-000333-2024")
NAMES = {
    "aapl-2025": "Apple",
    "tsla-2024": "Tesla",
    "ashare-000001-2024": "平安银行",
    "ashare-000333-2024": "美的集团",
}
QUOTAS = {"structured": 15, "table_single_hop": 13, "narrative_single_hop": 12, "diagnostic": 10}
PRIORITY = (
    "total_revenue",
    "net_income",
    "cash_and_equivalents",
    "total_assets",
    "total_liabilities",
    "operating_cash_flow",
    "inventories",
    "net_interest_income",
)
TEXTS: dict[str, list[dict[str, Any]]] = {
    "aapl-2025": [
        {
            "prefix": "Because the industries in which the Company competes are characterized",
            "query": "How does Apple sustain a timely flow of competitive products "
            "through R&D, licensing and acquisitions?",
        },
        {
            "prefix": "The Company has international operations with sales",
            "query": "What geographic characteristics of Apple's sales and supply chain "
            "create dependence on global economic conditions?",
        },
        {
            "prefix": "In addition to Company-owned intellectual property",
            "query": "What uncertainty does Apple disclose about obtaining or renewing "
            "third-party intellectual property licences?",
        },
    ],
    "tsla-2024": [
        {
            "prefix": "We maintain extensive testing and R&D capabilities for battery cells",
            "query": "How does Tesla describe its proprietary battery-cell development "
            "in relation to supply, energy density and cost?",
        },
        {
            "prefix": "We are also expanding our manufacturing operations globally",
            "query": "How does Tesla describe localizing manufacturing and simulating "
            "capabilities before construction?",
        },
        {
            "prefix": "We leverage many of the component-level technologies from our vehicles",
            "query": "Which vehicle technologies, modular design and software capabilities "
            "does Tesla reuse in energy storage?",
        },
    ],
    "ashare-000001-2024": [
        {
            "page": 34,
            "bbox": [255, 132, 535, 169],
            "query": "平安银行在衍生品交易和投资业务中如何识别、计量、监测及控制风险？",
            "required": "衍生品",
        },
        {
            "page": 14,
            "bbox": [70, 436, 538, 578],
            "query": "平安银行全面风险治理架构在事前、事中、事后分别采取哪些控制方式？",
            "required": "风险管控机制",
        },
        {
            "page": 7,
            "bbox": [70, 100, 536, 157],
            "query": "平安银行“三数”工程涵盖哪些数字化维度，并提出哪些运营与信息安全目标？",
            "required": "信息安全管理",
        },
    ],
    "ashare-000333-2024": [
        {
            "page": 12,
            "bbox": [54, 372, 542, 553],
            "query": "美的智能建筑科技以什么平台为核心，覆盖哪些领域并打通哪些楼宇流？",
            "required": "iBUILDING",
        },
        {
            "page": 58,
            "bbox": [279, 72, 535, 331],
            "query": "美的期货与外汇资金业务披露了哪些市场风险及对应的资金和交易控制措施？",
            "required": "市场风险",
            "start": "3、市场风险",
        },
        {
            "page": 12,
            "bbox": [54, 560, 542, 765],
            "query": "美的四大战略主轴如何通过研发、用户直达、数字化智能化及区域突破落实？",
            "required": "四大战略主轴",
            "start": "面对数字互联网时代",
        },
    ],
}


def encoded(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def signature(case: Case) -> str:
    """等义题不因改 ID、分组名或改问法而增加试点题数。"""
    return canonical_sha256(
        {
            "kind": case.kind,
            "intent": case.intent,
            "route": case.route,
            "sources": sorted(
                {
                    canonical_sha256([s.document_id, s.locator.model_dump(mode="json")])
                    for s in case.sources()
                }
            ),
            "formulas": [
                slot.calculation.formula_version
                for slot in case.answer_slots or []
                if slot.calculation
            ],
        }
    )


class Replay:
    def __init__(
        self, root: Path, documents: list[Document], p2_docs: dict[str, dict[str, Any]]
    ) -> None:
        self.documents = {d.document_id: d for d in documents}
        self.raw: dict[str, bytes] = {}
        self.doms: dict[str, OriginalDOM] = {}
        self.pdfs: dict[str, pymupdf.Document] = {}
        self.positions: dict[tuple[str, int], dict[Any, tuple[int, int]]] = {}
        self.units: dict[str, SourceUnit] = {}
        self.contexts: dict[str, SourceContext] = {}
        for key, doc in self.documents.items():
            path = root / p2_docs[key]["artifact"]["path"]
            if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
                raise ValueError("源路径逃出登记工作区")
            raw = path.read_bytes()
            if content_sha256(raw) != doc.source_sha256:
                raise ValueError("已见原文字节摘要不符")
            self.raw[key] = raw
            if doc.source_kind == "html_filing":
                self.doms[key] = OriginalDOM(raw)
            else:
                self.pdfs[key] = pymupdf.open(stream=raw, filetype="pdf")

    def add(
        self,
        doc: Document,
        locator: Locator,
        quote: str,
        *,
        header: bool = False,
        span: tuple[int, int] = (1, 1),
    ) -> SourceUnit:
        unit = SourceUnit(
            document_id=doc.document_id,
            source_sha256=doc.source_sha256,
            locator=locator,
            quote=quote,
            quote_sha256=content_sha256(normalize_quote(quote).encode()),
            is_header=header,
            row_span=span[0],
            col_span=span[1],
        )
        location = canonical_sha256([doc.document_id, locator.model_dump(mode="json")])
        old = self.units.get(location)
        if old is not None and old != unit:
            raise ValueError("同一源位置出现冲突解释")
        self.units[location] = unit
        return unit

    def fact(self, row: dict[str, Any]) -> FactTruth:
        doc = self.documents[row["document_id"]]
        original = row["sources"][0]
        locator = Locator(kind="table_cell", source_anchor=None, **original)
        if doc.source_kind == "html_filing":
            dom = self.doms[doc.document_id]
            ordinal = original["table_ordinal"]
            table = list(dom.root.iter("table"))[ordinal]
            positions = self.positions.setdefault(
                (doc.document_id, ordinal), dom.table_locations(table)
            )
            cell = next(
                node for node, rc in positions.items() if rc == (original["row"], original["col"])
            )
            labels = [
                (node, rc)
                for node, rc in positions.items()
                if rc[0] == original["row"]
                and rc[1] < original["col"]
                and re.search(r"[^\W\d_]", text_of(node))
            ]
            if not labels:
                raise ValueError("原 DOM 缺失同排语义行标签")
            label, label_rc = min(labels, key=lambda item: item[1][1])
            headers = [
                (node, rc)
                for node, rc in positions.items()
                if rc[0] < original["row"]
                and rc[1] <= original["col"] < rc[1] + int(node.get("colspan", "1"))
                and row["period_end"][:4] in text_of(node)
            ]
            if not headers:
                raise ValueError("原 DOM 缺失对应列期间表头")
            header, header_rc = max(headers, key=lambda item: item[1][0])
            quote, row_label, period_header = text_of(cell), text_of(label), text_of(header)
            self.add(
                doc,
                locator,
                quote,
                span=(int(cell.get("rowspan", "1")), int(cell.get("colspan", "1"))),
            )
            for node, rc, is_header in ((label, label_rc, False), (header, header_rc, True)):
                context_loc = Locator(
                    kind="table_cell",
                    source_anchor=None,
                    page=None,
                    bbox=None,
                    table_ordinal=ordinal,
                    row=rc[0],
                    col=rc[1],
                )
                self.add(
                    doc,
                    context_loc,
                    text_of(node),
                    header=is_header,
                    span=(int(node.get("rowspan", "1")), int(node.get("colspan", "1"))),
                )
        else:
            if locator.page is None or locator.bbox is None:
                raise ValueError("PDF 原格没有物理页与坐标")
            page = self.pdfs[doc.document_id][locator.page - 1]
            quote = page.get_text("text", clip=pymupdf.Rect(locator.bbox)).strip()
            cell_unit = self.add(doc, locator, quote)
            cx0, cy0, cx1, cy1 = locator.bbox
            words = page.get_text("words")
            pdf_labels = [
                w
                for w in words
                if w[2] <= cx0 and w[1] < cy1 and cy0 < w[3] and re.search(r"[^\W\d_]", w[4])
            ]
            pdf_headers = [
                w
                for w in words
                if row["period_end"][:4] in w[4] and w[3] <= cy0 and w[0] < cx1 and cx0 < w[2]
            ]
            if not pdf_labels or not pdf_headers:
                raise ValueError("PDF 原字层缺失行标签或对应列期间，不猜测上下文")
            pdf_labels.sort(key=lambda w: (w[1], w[0]))
            pdf_header = max(pdf_headers, key=lambda w: w[3])
            row_label, period_header = "".join(w[4] for w in pdf_labels), pdf_header[4]
            keys = []
            for group in (pdf_labels, [pdf_header]):
                keys.append(
                    [
                        self.add(
                            doc,
                            Locator(
                                kind="pdf_region",
                                source_anchor=None,
                                page=locator.page,
                                bbox=list(w[:4]),
                                table_ordinal=None,
                                row=None,
                                col=None,
                            ),
                            w[4],
                        ).key
                        for w in group
                    ]
                )
            self.contexts[cell_unit.key] = SourceContext(
                cell_key=cell_unit.key,
                row_label_keys=keys[0],
                period_header_keys=keys[1],
                row_label_joiner="",
                period_header_joiner="",
            )
        expected_number = parse_number(row["value"])
        if expected_number is None or parse_number(quote) != expected_number:
            raise ValueError("冻结 P2 数值与独立原文回读不一致")
        source = Source(
            document_id=doc.document_id,
            source_sha256=doc.source_sha256,
            locator=locator,
            quote=quote,
            quote_sha256=content_sha256(normalize_quote(quote).encode()),
            normalization_version="quote-norm-v1",
            row_label=row_label,
            period_header=period_header,
        )
        identity = FinancialIdentity(
            **{
                key: row[key]
                for key in (
                    "document_id",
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
            entity_key=doc.entity_key,
            authority="statement",
        )
        return FactTruth(identity=identity, value=row["value"], sources=[source])

    def narrative(self, doc: Document, spec: dict[str, Any]) -> Source:
        if doc.source_kind == "html_filing":
            dom = self.doms[doc.document_id]
            nodes = [
                node
                for node in dom.root.iter()
                if node.tag in ("div", "p")
                and dom.ancestor(node, {"table"}) is None
                and not any(child.tag in ("div", "p") for child in list(node))
                and normalize_quote(text_of(node)).startswith(normalize_quote(spec["prefix"]))
            ]
            if len(nodes) != 1:
                raise ValueError("独立原文正文段落非唯一")
            quote = text_of(nodes[0])
            parsed = parse_document(self.raw[doc.document_id], filename=doc.document_id + ".htm")
            blocks = [b for b in parsed.blocks if normalize_quote(quote) in normalize_quote(b.text)]
            if len(blocks) != 1 or not blocks[0].source_anchor:
                raise ValueError("独立原文与可重放 HTML 锚点不唯一")
            locator = Locator(
                kind="html_anchor",
                source_anchor=blocks[0].source_anchor,
                page=None,
                bbox=None,
                table_ordinal=None,
                row=None,
                col=None,
            )
            full_quote = quote
        else:
            locator = Locator(
                kind="pdf_region",
                source_anchor=None,
                page=spec["page"],
                bbox=spec["bbox"],
                table_ordinal=None,
                row=None,
                col=None,
            )
            full_quote = (
                self.pdfs[doc.document_id][spec["page"] - 1]
                .get_text("text", clip=pymupdf.Rect(spec["bbox"]))
                .strip()
            )
            quote = full_quote
            if "start" in spec:
                quote = quote[quote.index(spec["start"]) :]
            if spec["required"] not in normalize_quote(quote):
                raise ValueError("原页缺少预登记主题文本")
        self.add(doc, locator, full_quote)
        return Source(
            document_id=doc.document_id,
            source_sha256=doc.source_sha256,
            locator=locator,
            quote=quote,
            quote_sha256=content_sha256(normalize_quote(quote).encode()),
            normalization_version="quote-norm-v1",
            row_label=None,
            period_header=None,
        )

    def close(self) -> None:
        for pdf in self.pdfs.values():
            pdf.close()


def numeric_slot(truth: FactTruth) -> dict[str, Any]:
    return {
        "slot_id": "amount",
        "carrier": "committed_fact",
        "value": truth.value,
        "unit": truth.identity.unit,
        "scale": truth.identity.scale,
        "currency": truth.identity.currency,
        "fact": truth.model_dump(mode="json"),
        "calculation": None,
        "cell_source": None,
    }


def case(
    doc: Document,
    identifier: str,
    kind: str,
    query: str,
    groups: list[dict[str, Any]],
    truths: list[FactTruth],
    slots: list[dict[str, Any]],
    *,
    calculation: bool = False,
) -> Case:
    spaces = {group["space"] for group in groups}
    requirements = (
        ["numeric", "calc_inputs"]
        if calculation
        else ["numeric", "text"]
        if kind == "diagnostic"
        else ["numeric"]
        if kind == "structured"
        else ["table"]
        if kind == "table_single_hop"
        else ["text"]
    )
    return Case.model_validate(
        {
            "gold_id": "guide50-" + identifier,
            "kind": kind,
            "annotation_stage": "acceptance_ready",
            "query": query,
            "query_family": canonical_sha256(
                [
                    doc.document_id,
                    sorted(spaces),
                    [t.identity.model_dump(mode="json") for t in truths],
                    [s["quote_sha256"] for g in groups for s in g["alternatives"]],
                ]
            ),
            "split": doc.split,
            "document_ids": [doc.document_id],
            "allowed_document_ids": [doc.document_id],
            "intent": "compute"
            if calculation
            else "diagnostic"
            if kind == "diagnostic"
            else "fact_query"
            if kind == "structured"
            else "text_evidence",
            "route": "calculation"
            if calculation
            else "composite"
            if kind == "diagnostic"
            else "facts"
            if kind == "structured"
            else "text_retrieval",
            "requirements": requirements,
            "evidence_groups": groups,
            "financial_identities": [t.identity.model_dump(mode="json") for t in truths],
            "binding": {
                "state": "unbound",
                "corpus_sha256": None,
                "current_chunk_ids": [],
                "current_fact_ids": [],
                "current_cell_ids": [],
            },
            "expected_sufficiency": "sufficient",
            "answer_slots": slots,
            "annotation_origin": "P2 v5 已批准真值；独立原文 DOM/原生 PDF 字层回读；"
            "新 P3 题目待独立复核。",
        }
    )


def group(name: str, space: str, sources: list[Source]) -> dict[str, Any]:
    return {
        "group_id": name,
        "space": space,
        "alternatives": [s.model_dump(mode="json") for s in sources],
    }


def build(root: Path, output: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError("不覆盖既有试点包")
    p2_bytes = (root / "docs/reviews/p2-core-labels-v5/manifest.json").read_bytes()
    if content_sha256(p2_bytes) != P2_HASH:
        raise ValueError("冻结 P2 参考摘要不符")
    p2 = json.loads(p2_bytes)
    approval = json.loads((root / "docs/reviews/p2-core-labels-v5/approval.json").read_bytes())
    if approval["manifest_sha256"] != P2_HASH:
        raise ValueError("旧 P2 审批不绑定同一参考")
    plan = DocumentPlan.model_validate(
        json.loads((root / "docs/evaluation/p3/document-split-v1.json").read_bytes())
    )
    p2_docs = {d["document_id"]: d for d in p2["documents"]}
    roster = {d.document_id: d for d in plan.roster.documents}
    documents = []
    for key in DOCS:
        old, registered = p2_docs[key], roster[key]
        if registered.source_sha256 is None:
            raise ValueError("已见报告缺少登记原文摘要")
        if (
            registered.exposure != "seen"
            or plan.index()[key].split != "train"
            or not old["previously_consumed"]
        ):
            raise ValueError("只允许预登记 Train 已见报告，先验资格在读取正文前核对")
        documents.append(
            Document(
                document_id=key,
                entity_key=registered.entity_key,
                market=registered.market,
                language=registered.language,
                source_kind=registered.source_kind,
                source_sha256=registered.source_sha256,
                source_url=old["artifact"]["source_url"],
                family_id=registered.family_id,
                split="train",
                exposure="seen",
            )
        )
    quote_guard = load_frozen_contract()
    replay = Replay(root, documents, p2_docs)
    try:
        rows: dict[str, list[dict[str, Any]]] = {}
        for doc in documents:
            raw_rows = [
                r
                for r in p2["facts"]
                if r["document_id"] == doc.document_id
                and r["availability"] == "available"
                and r["scope"] == "consolidated"
            ]
            latest: dict[str, dict[str, Any]] = {}
            for row in raw_rows:
                if (
                    row["metric_code"] not in latest
                    or row["period_end"] > latest[row["metric_code"]]["period_end"]
                ):
                    latest[row["metric_code"]] = row
            rows[doc.document_id] = sorted(
                latest.values(),
                key=lambda r: (
                    PRIORITY.index(r["metric_code"]) if r["metric_code"] in PRIORITY else 100,
                    r["metric_code"],
                ),
            )
        cases: list[Case] = []
        used: set[str] = set()
        trace: dict[str, list[str]] = {}

        def amount(
            doc: Document,
            kind: str,
            row: dict[str, Any],
            text: Source | None = None,
            text_query: str = "",
        ) -> None:
            truth = replay.fact(row)
            label, period = truth.sources[0].row_label, truth.identity.period_end
            if doc.language == "en":
                query = (
                    f"What is {NAMES[doc.document_id]}'s consolidated {label} for {period}, "
                    "in the report's original units?"
                )
            else:
                timing = "截至" if truth.identity.period_type == "point_in_time" else "年度结束于"
                query = (
                    f"{NAMES[doc.document_id]}{timing}{period}的合并口径{label}是多少？"
                    "请按报告原单位作答。"
                )
            groups = [
                group("amount", "table" if kind == "table_single_hop" else "fact", truth.sources)
            ]
            slots = [numeric_slot(truth)] if kind != "table_single_hop" else []
            if kind == "table_single_hop":
                query = (
                    f"Locate the source cell, row label and period header for "
                    f"{NAMES[doc.document_id]}'s consolidated {label} for {period}."
                    if doc.language == "en"
                    else f"定位{NAMES[doc.document_id]}{period}合并报表中的{label}原格，"
                    "并提供行标签及对应期间表头。"
                )
            if text is not None:
                groups.append(group("disclosure", "narrative", [text]))
                query += (
                    " Also provide the source disclosure answering: "
                    if doc.language == "en"
                    else " 同时给出原文证据回答："
                ) + text_query
            result = case(doc, kind + "-" + row["case_id"], kind, query, groups, [truth], slots)
            cases.append(result)
            used.add(row["case_id"])
            trace[result.gold_id] = [row["case_id"]]

        for doc, count in zip(documents, (3, 3, 2, 2), strict=True):
            for row in rows[doc.document_id][:count]:
                amount(doc, "structured", row)
        for key, metric in (
            ("aapl-2025", "income_tax_expense"),
            ("tsla-2024", "operating_income"),
            ("ashare-000001-2024", "total_assets"),
            ("ashare-000333-2024", "cash_and_equivalents"),
        ):
            doc = next(d for d in documents if d.document_id == key)
            pair = sorted(
                [
                    r
                    for r in p2["facts"]
                    if r["document_id"] == key
                    and r["metric_code"] == metric
                    and r["availability"] == "available"
                    and r["scope"] == "consolidated"
                ],
                key=lambda r: r["period_end"],
                reverse=True,
            )[:2]
            if len(pair) != 2:
                raise ValueError("增量计算缺少两个独立同口径输入")
            truths = [replay.fact(row) for row in pair]
            calc = Calculation(
                formula_version="absolute-delta-v1",
                formula="current - base",
                inputs=truths,
                input_roles=["current", "base"],
            )
            slot = AnswerSlot(
                slot_id="delta",
                carrier="deterministic_calc",
                value=str(calc.expected_value()),
                unit=truths[0].identity.unit,
                scale=truths[0].identity.scale,
                currency=truths[0].identity.currency,
                fact=None,
                calculation=calc,
                cell_source=None,
            )
            query = (
                f"What is the change in {NAMES[key]}'s consolidated "
                f"{truths[0].sources[0].row_label} between {pair[1]['period_end']} "
                f"and {pair[0]['period_end']}? Provide both source cells in original units."
                if doc.language == "en"
                else f"{NAMES[key]}的合并口径{truths[0].sources[0].row_label}"
                f"从{pair[1]['period_end']}到{pair[0]['period_end']}变化额是多少？"
                "给出两期原格证据。"
            )
            result = case(
                doc,
                "delta-" + key + "-" + metric,
                "structured",
                query,
                [
                    group(role, "calc", truth.sources)
                    for role, truth in zip(("current", "base"), truths, strict=True)
                ],
                truths,
                [slot.model_dump(mode="json")],
                calculation=True,
            )
            cases.append(result)
            trace[result.gold_id] = [r["case_id"] for r in pair]
            used.update(trace[result.gold_id])
        apple = documents[0]
        inputs = [
            next(
                r
                for r in p2["facts"]
                if r["document_id"] == apple.document_id
                and r["metric_code"] == metric
                and r["period_end"] == "2025-09-27"
                and r["availability"] == "available"
            )
            for metric in ("total_liabilities", "total_assets")
        ]
        truths = [replay.fact(row) for row in inputs]
        calc = Calculation(
            formula_version="metric-debt_to_assets-v1",
            formula="total_liabilities / total_assets",
            inputs=truths,
            input_roles=["total_liabilities", "total_assets"],
        )
        slot = AnswerSlot(
            slot_id="debt_to_assets",
            carrier="deterministic_calc",
            value=str(calc.expected_value()),
            unit="ratio",
            scale=1,
            currency=None,
            fact=None,
            calculation=calc,
            cell_source=None,
        )
        result = case(
            apple,
            "debt-to-assets-apple",
            "structured",
            "What is Apple's consolidated debt-to-assets ratio at 2025-09-27? "
            "Provide total-liabilities and total-assets source cells and use "
            "total liabilities / total assets.",
            [
                group(role, "calc", truth.sources)
                for role, truth in zip(calc.input_roles, truths, strict=True)
            ],
            truths,
            [slot.model_dump(mode="json")],
            calculation=True,
        )
        cases.append(result)
        trace[result.gold_id] = [r["case_id"] for r in inputs]
        used.update(trace[result.gold_id])
        for doc, count in zip(documents, (4, 3, 3, 3), strict=True):
            available = [r for r in rows[doc.document_id] if r["case_id"] not in used]
            if len(available) < count:
                raise ValueError("不同原格的表格题材料不足")
            for row in available[:count]:
                amount(doc, "table_single_hop", row)
        texts: dict[str, list[Source]] = {}
        for doc in documents:
            texts[doc.document_id] = []
            for index, spec in enumerate(TEXTS[doc.document_id]):
                source = replay.narrative(doc, spec)
                texts[doc.document_id].append(source)
                cases.append(
                    case(
                        doc,
                        f"narrative-{doc.document_id}-{index + 1}",
                        "narrative_single_hop",
                        spec["query"],
                        [group("disclosure", "narrative", [source])],
                        [],
                        [],
                    )
                )
        for doc, count in zip(documents, (3, 3, 2, 2), strict=True):
            available = [r for r in rows[doc.document_id] if r["case_id"] not in used]
            if len(available) < count:
                raise ValueError("不同数值与正文组合的诊断题材料不足")
            for index, row in enumerate(available[:count]):
                amount(
                    doc,
                    "diagnostic",
                    row,
                    texts[doc.document_id][index],
                    TEXTS[doc.document_id][index]["query"],
                )
        gold = GoldManifest(
            schema_version="p3-gold-v1",
            dataset_id="p3-guideline-pilot-50-draft-v1",
            purpose="pilot",
            quote_normalization_version="quote-norm-v1",
            documents=documents,
            cases=cases,
            negative_controls=[],
        )
        if Counter(c.kind for c in cases) != QUOTAS or len({signature(c) for c in cases}) != 50:
            raise ValueError("50 题固定类型或等义去重审计失败")
        catalog = SourceCatalog(
            schema_version="p3-match-source-v1",
            parser_version="public-independent-dom-native-pdf-v1",
            locator_version="locator-v1",
            normalization_version="quote-norm-v1",
            documents=documents,
            units=list(replay.units.values()),
            contexts=list(replay.contexts.values()),
        )
        previous = GoldManifest.model_validate(
            json.loads((root / "backend/tests/fixtures/p3/public-gold-v2.json").read_bytes())
        )
        if {signature(c) for c in previous.cases} & {signature(c) for c in cases}:
            raise ValueError("不能以改写既有公开七题增加 50 题分母")
        files = {
            "gold.json": encoded(gold.model_dump(mode="json")),
            "sources.json": encoded(catalog.model_dump(mode="json")),
            "guide.md": (root / "docs/evaluation/p3/annotation-guide-draft-v1.md").read_bytes(),
        }
        digest = content_sha256(files["gold.json"])
        files["gold.access.json"] = encoded(
            {
                "schema_version": "p3-gold-access-v1",
                "artifact_sha256": digest,
                "visibility": "public_train_dev",
                "prepared_by": "engineer",
            }
        )
        registry = audit_registry(plan, register_gold(plan, gold, digest))
        summary = {
            "schema_version": "p3-guideline-draft-v1",
            "status": "pending_independent_review",
            "questions": 50,
            "types": dict(Counter(c.kind for c in cases)),
            "splits": dict(Counter(c.split for c in cases)),
            "market_language": dict(
                Counter(
                    f"{replay.documents[c.document_ids[0]].market}/"
                    f"{replay.documents[c.document_ids[0]].language}"
                    for c in cases
                )
            ),
            "p2_manifest_sha256": P2_HASH,
            "p2_approval_sha256": content_sha256(
                (root / "docs/reviews/p2-core-labels-v5/approval.json").read_bytes()
            ),
            "document_plan_sha256": plan.fingerprint,
            "gold_sha256": digest,
            "source_catalog_sha256": catalog.fingerprint,
            "quote_contract_sha256": quote_guard["contract_sha256"],
            "required_groups": sum(len(c.evidence_groups) for c in cases),
            "source_units": len(catalog.units),
            "numeric_truth_trace": trace,
            "registry_audit": registry,
            "independent_review_complete": False,
            "corpus_binding_verified": False,
            "formal_acceptance": False,
            "task4_formal_ready": False,
        }
        files["draft.json"] = encoded(summary)
        review = [
            "# 50 条公开指南试点：待独立复核",
            "",
            "本包为四份已见 Train 报告的草案；数值继承已批准 P2 v5，并独立回读原文。"
            "新题目/正文需求待负责人复核；无真实 corpus binding，不代表检索成绩。",
            "",
            "复核每题的自然语义、标准值/单位/口径、必需组是否完整、原文与坐标是否正确；"
            "存在歧义须裁决并保留修订，未复核不得签发 reviewed 收据。",
            "",
        ]
        for index, item in enumerate(cases, 1):
            review.extend(
                [
                    f"## {index:02d}. {item.gold_id}",
                    "",
                    f"类型：`{item.kind}`；split：`{item.split}`",
                    "",
                    item.query,
                    "",
                ]
            )
            for answer in item.answer_slots or []:
                review.append(
                    f"标准数值：**{answer.value}**；单位 `{answer.unit}` × `{answer.scale}`；"
                    f"币种 `{answer.currency}`。"
                )
                if answer.calculation:
                    review.append(
                        f"公式：`{answer.calculation.formula}`；"
                        f"输入角色 `{', '.join(answer.calculation.input_roles)}`。"
                    )
            for evidence in item.evidence_groups:
                review.extend(["", f"必需组 `{evidence.group_id}`（{evidence.space}）："])
                for source in evidence.alternatives:
                    location_text = json.dumps(
                        source.locator.model_dump(mode="json"), ensure_ascii=False
                    )
                    review.extend(
                        [
                            f"- 文档 `{source.document_id}`；定位 `{location_text}`。",
                            f"- 行标签 `{source.row_label}`；期间上下文 `{source.period_header}`。",
                            "",
                            "> " + source.quote.replace("\n", "\n> "),
                            "",
                        ]
                    )
        files["review.md"] = (
            "\n".join(line.rstrip() for line in "\n".join(review).splitlines()).rstrip() + "\n"
        ).encode()
        hashes = {name: content_sha256(data) for name, data in sorted(files.items())}
        packet_hash = canonical_sha256(hashes)
        files["review-request.json"] = encoded(
            {
                "schema_version": "p3-guideline-review-request-v1",
                "status": "pending",
                "questions": 50,
                "artifact_sha256": packet_hash,
                "files": hashes,
                "independent_review_complete": False,
                "formal_acceptance": False,
            }
        )
        output.mkdir(parents=True, exist_ok=False)
        for name, data in files.items():
            (output / name).write_bytes(data)
        return {
            "questions": 50,
            "types": summary["types"],
            "splits": summary["splits"],
            "required_groups": summary["required_groups"],
            "artifact_sha256": packet_hash,
            "independent_review_complete": False,
            "formal_acceptance": False,
        }
    finally:
        replay.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build(ROOT, args.output_dir), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
