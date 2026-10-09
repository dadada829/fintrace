"""按冻结指南/家族计划扩充 160 条公开 Train/Dev 草案；不读取 Holdout。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

import pymupdf

from app.ingest.parser import parse_document
from scripts.p2_consumption import Ledger
from scripts.p2_original_html import text_of
from scripts.p3_build_guideline_pilot import (
    P2_HASH,
    PRIORITY,
    Replay,
    case,
    encoded,
    group,
    numeric_slot,
    signature,
)
from scripts.p3_evidence_match import SourceCatalog, parse_number
from scripts.p3_gold_contract import (
    AnswerSlot,
    Calculation,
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

GUIDE_HASH = "1bc523b2492b386ab61b6469a013cb4331716ff0f95b03d151bef56030c9e837"
PLAN_HASH = "a01e59575122eb2b5ef0cfbaa73ef1aac82b7afdba51a9394e0d14cf97221f4a"
P1_GRID_HASH = "040c5592d34d5ceb5a261c962b6efc088d97aa84f6486b86dda01d551d9c7023"
ADDITIONAL = {
    "train": (
        "amzn-2025",
        "gs-2025",
        "wmt-2025",
        "intc-2024",
        "ashare-601318-2024",
        "ashare-600276-2024",
        "ashare-600031-2024",
        "ashare-600585-2024",
    ),
    "dev": (
        "msft-2025",
        "jpm-2025",
        "meta-2024",
        "adbe-2024",
        "ashare-600519-2024",
        "ashare-600036-2024",
        "ashare-002594-2024",
        "ashare-600660-2024",
    ),
}
NAMES = {
    "amzn-2025": "Amazon",
    "gs-2025": "Goldman Sachs",
    "wmt-2025": "Walmart",
    "intc-2024": "Intel",
    "ashare-601318-2024": "中国平安",
    "ashare-600276-2024": "恒瑞医药",
    "ashare-600031-2024": "三一重工",
    "ashare-600585-2024": "海螺水泥",
    "msft-2025": "Microsoft",
    "jpm-2025": "JPMorgan Chase",
    "meta-2024": "Meta",
    "adbe-2024": "Adobe",
    "ashare-600519-2024": "贵州茅台",
    "ashare-600036-2024": "招商银行",
    "ashare-002594-2024": "比亚迪",
    "ashare-600660-2024": "福耀玻璃",
}
QUOTAS = {
    "train": {
        "structured": 30,
        "table_single_hop": 25,
        "narrative_single_hop": 25,
        "diagnostic": 20,
    },
    "dev": {
        "structured": 18,
        "table_single_hop": 15,
        "narrative_single_hop": 15,
        "diagnostic": 12,
    },
}
AMOUNTS = {"train": (2, 2, 2, 2, 2, 2, 2, 1), "dev": (3, 3, 2, 2, 2, 2, 2, 2)}
TABLES = {"train": (2, 2, 2, 2, 1, 1, 1, 1), "dev": (2, 2, 2, 2, 2, 2, 2, 1)}
DIAGNOSTICS = {"train": (2, 1, 1, 1, 2, 1, 1, 1), "dev": (2, 2, 1, 1, 2, 2, 1, 1)}
CALC_DOCS = {
    "amzn-2025",
    "ashare-601318-2024",
    "msft-2025",
    "jpm-2025",
    "ashare-600519-2024",
    "ashare-600036-2024",
}
CONTINUATION_ADDENDUM = """# 跨页原表证据补充规则（待独立复核）

本补充随新增 110 题复核，不修改已经冻结的 50 题指南或旧收据。

原表在前页声明期间、后页续排金额且没有重复表头时，不在金额页补写年份。
仅在以下证据全部存在时，将前页真实表头作为同一原表的上下文：

1. 源 PDF 字节摘要与批准事实、冻结逐格几何记录完全相同。
2. 同一原表的逐行页归属唯一、行序单调、物理页连续；目标行列和 bbox 与批准定位相同。
3. 完整表的全部非空原格均由原 PDF 原生字层重新核对，金额列边界与真实表头对齐。
4. 合并主表声明可从表头页回读。金额格、同页行标签和前页期间格分别保留真实页码与 bbox。
5. 匹配必须同时提供金额、行标签、期间格；金额页不存在的期间字形不得生成。

本次贵州茅台合并资产负债表保留旧原表 ordinal 123 的完整连续网格，
2023 年末总资产位于物理页 59，2023 年期间表头位于物理页 58。
`draft.json` 保存逐表核验证据；生产解析结果不参与数值真值判定。

核对旧网格时忽略字层排版空白，仅用于验证既存格框；保存的原始引文和
`quote-norm-v1` 匹配规则不改变。跨页条款获负责人独立复核前，不进入冻结正式题集。
"""
REVIEW_GUIDE = """# 160 题复核入口

请按 [已经冻结的标注指南 v1](../annotation-guide-v1.md)逐题检查 [复核册](./review.md)，
并复核 [跨页原表证据补充规则草案](./continuation-addendum.md)。

此包中的 `guide.snapshot.md` 是冻结指南的逐字快照，其规范来源和审批链接以
上面的原指南所在目录为准。冻结指南 SHA-256 为
`1bc523b2492b386ab61b6469a013cb4331716ff0f95b03d151bef56030c9e837`。

此前 50 题的“通过”只适用于原包；新增 110 题和跨页补充规则须得到新的独立复核。
此次不读取 Holdout 正文、不运行候选检索、不签发 reviewed 收据或正式验收。
"""


class PublicReplay(Replay):
    """HTML 定位由实际 DOM 链确定；真值不因生产解析文本差异而改写。"""

    def __init__(
        self, root: Path, documents: list[Document], p2_docs: dict[str, dict[str, Any]]
    ) -> None:
        super().__init__(root, documents, p2_docs)
        self.anchor_quote_differences: list[dict[str, str]] = []
        self.root = root
        self.continuation_proofs: dict[str, dict[str, Any]] = {}

    def fact(self, row: dict[str, Any]) -> FactTruth:
        try:
            return super().fact(row)
        except ValueError as exc:
            if (
                row["document_id"] == "ashare-600519-2024"
                and str(exc) == "PDF 原字层缺失行标签或对应列期间，不猜测上下文"
            ):
                return self.continued_fact(row)
            raise ValueError(row["case_id"] + ": " + str(exc)) from exc

    def continued_fact(self, row: dict[str, Any]) -> FactTruth:
        """仅重放冻结旧表实际坐标；完整连续原表经原生字层逐格核验。"""
        doc = self.documents[row["document_id"]]
        original = row["sources"][0]
        raw = (self.root / "backend/tests/fixtures/p1/pdf-review-candidates-v1.json").read_bytes()
        if content_sha256(raw) != P1_GRID_HASH:
            raise ValueError("冻结跨页原格几何漂移")
        tables = json.loads(
            (self.root / "backend/tests/fixtures/p2/600519-annual-financials.json").read_bytes()
        )
        table = next(t for t in tables if t["ordinal"] == original["table_ordinal"])
        candidates = [
            c
            for c in json.loads(raw)["cases"]
            if c["grid"] == table["grid"]
            and c["source_sha256"] == doc.source_sha256 == table["source_sha256"]
            and c["candidate_label"] == "healthy"
        ]
        if len(candidates) != 1:
            raise ValueError("跨页几何与旧表、冻结字节不能唯一绑定")
        old = candidates[0]
        grid = old["grid"]
        pages, boxes = old["row_pages"], old["row_bboxes"]
        ri, ci = original["row"], original["col"]
        if pages[ri] != [original["page"]] or boxes[ri][ci] != original["bbox"]:
            raise ValueError("目标原格不在冻结的跨页网格位置")
        page_numbers = [ns[0] for ns in pages if len(ns) == 1]
        if len(page_numbers) != len(grid) or page_numbers != sorted(page_numbers):
            raise ValueError("跨页行序不连续或页归属歧义")
        if sorted(set(page_numbers)) != list(range(min(page_numbers), max(page_numbers) + 1)):
            raise ValueError("跨页证明存在缺页")

        def original_text(r: int, c: int) -> str:
            box = boxes[r][c]
            page = self.pdfs[doc.document_id][pages[r][0] - 1]
            if box is None or not page.rect.contains(pymupdf.Rect(box)):
                raise ValueError("冻结格框缺失或超出原页")
            return cast(str, page.get_text("text", clip=pymupdf.Rect(box))).strip()

        proof_key = f"{doc.document_id}:{table['ordinal']}"
        if proof_key not in self.continuation_proofs:
            checked = 0
            for r, cells in enumerate(grid):
                for c, expected in enumerate(cells):
                    if not expected:
                        continue
                    actual = original_text(r, c)
                    if re.sub(r"\s+", "", actual) != re.sub(r"\s+", "", expected):
                        raise ValueError(f"跨页原格回读不符：{r}/{c}")
                    if c >= 2:
                        header_box, cell_box = boxes[0][c], boxes[r][c]
                        if (
                            abs(header_box[0] - cell_box[0]) > 1
                            or abs(header_box[2] - cell_box[2]) > 1
                        ):
                            raise ValueError("跨页金额列不能与真实表头对齐")
                    checked += 1
            first_page = self.pdfs[doc.document_id][pages[0][0] - 1].get_text()
            if "合并资产负债表" not in re.sub(r"\s+", "", first_page):
                raise ValueError("跨页原表缺少合并主表声明")
            self.continuation_proofs[proof_key] = {
                "document_id": doc.document_id,
                "source_sha256": doc.source_sha256,
                "p1_grid_sha256": P1_GRID_HASH,
                "table_ordinal": table["ordinal"],
                "pages": sorted(set(page_numbers)),
                "rows": len(grid),
                "nonempty_cells_replayed": checked,
                "header_page": pages[0][0],
                "guideline_addendum_reviewed": False,
            }
        quote, label, header = (
            original_text(ri, ci),
            original_text(ri, 0),
            original_text(0, ci),
        )
        if row["period_end"][:4] not in header:
            raise ValueError("真实跨页表头与标注期间不一致")
        if parse_number(quote) != parse_number(row["value"]) or parse_number(quote) is None:
            raise ValueError("跨页原格金额与批准 P2 真值不一致")
        locator = Locator(kind="table_cell", source_anchor=None, **original)
        self.add(doc, locator, quote)
        for r, c, is_header in ((ri, 0, False), (0, ci, True)):
            self.add(
                doc,
                Locator(
                    kind="table_cell",
                    source_anchor=None,
                    page=pages[r][0],
                    bbox=boxes[r][c],
                    table_ordinal=table["ordinal"],
                    row=r,
                    col=c,
                ),
                original_text(r, c),
                header=is_header,
            )
        source = Source(
            document_id=doc.document_id,
            source_sha256=doc.source_sha256,
            locator=locator,
            quote=quote,
            quote_sha256=content_sha256(normalize_quote(quote).encode()),
            normalization_version="quote-norm-v1",
            row_label=label,
            period_header=header,
        )
        identity = FinancialIdentity(
            **{
                k: row[k]
                for k in (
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
        if doc.source_kind != "html_filing":
            return super().narrative(doc, spec)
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
            raise ValueError("独立 DOM 正文段落非唯一")
        node = nodes[0]
        quote = text_of(node)
        parts = []
        cursor = node
        while cursor is not dom.root:
            parent = dom.parents[cursor]
            siblings = list(parent)
            ordinal = (
                sum(child.tag == cursor.tag for child in siblings[: siblings.index(cursor)]) + 1
            )
            parts.append(f"{cursor.tag}[{ordinal}]")
            cursor = parent
        chain = ">".join(reversed(parts))
        parsed = parse_document(self.raw[doc.document_id], filename=doc.document_id + ".htm")
        blocks = [
            block
            for block in parsed.blocks
            if block.source_anchor and block.source_anchor.rpartition("#")[0] == chain
        ]
        if len(blocks) != 1 or not blocks[0].source_anchor:
            raise ValueError("正文 DOM 链不能唯一绑定实际发射块")
        anchor = blocks[0].source_anchor
        if normalize_quote(quote) != normalize_quote(blocks[0].text):
            self.anchor_quote_differences.append(
                {
                    "document_id": doc.document_id,
                    "source_anchor": anchor,
                    "original_quote_sha256": content_sha256(normalize_quote(quote).encode()),
                    "producer_text_sha256": content_sha256(
                        normalize_quote(blocks[0].text).encode()
                    ),
                }
            )
        locator = Locator(
            kind="html_anchor",
            source_anchor=anchor,
            page=None,
            bbox=None,
            table_ordinal=None,
            row=None,
            col=None,
        )
        self.add(doc, locator, quote)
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


def preregistered(
    root: Path,
) -> tuple[dict[str, Any], DocumentPlan, list[Document], Ledger]:
    """所有元数据/消费链先校验，随后 Replay 才允许读取已见原文件。"""
    raw = (root / "docs/reviews/p2-core-labels-v5/manifest.json").read_bytes()
    if content_sha256(raw) != P2_HASH:
        raise ValueError("冻结 P2 真值漂移")
    p2 = json.loads(raw)
    if (
        json.loads((root / "docs/reviews/p2-core-labels-v5/approval.json").read_bytes())[
            "manifest_sha256"
        ]
        != P2_HASH
    ):
        raise ValueError("批准真值来源不一致")
    if (
        content_sha256((root / "docs/evaluation/p3/annotation-guide-v1.md").read_bytes())
        != GUIDE_HASH
    ):
        raise ValueError("指南冻结后发生漂移")
    plan = DocumentPlan.model_validate_json(
        (root / "docs/evaluation/p3/holdout-qualification-v1/document-split-v2.json").read_bytes()
    )
    if plan.fingerprint != PLAN_HASH:
        raise ValueError("资格版出题前计划漂移")
    ledger = Ledger.model_validate_json(
        (root / "docs/reviews/p2-core-v5-first-run/consumption.json").read_bytes()
    )
    consumed = {
        d.document_id: d.sha256
        for e in ledger.events
        if e.claim.manifest_sha256 == P2_HASH and e.claim.mode == "acceptance"
        for d in e.claim.documents
    }
    roster = {d.document_id: d for d in plan.roster.documents}
    documents = []
    for old in p2["documents"]:
        key = old["document_id"]
        doc = roster[key]
        split = plan.index()[key].split
        if (
            doc.exposure != "seen"
            or split not in ("train", "dev")
            or consumed.get(key) != old["artifact"]["sha256"]
            or doc.source_sha256 != old["artifact"]["sha256"]
        ):
            raise ValueError("仅允许已有验收消费记录的已见 Train/Dev 原文")
        documents.append(
            Document(
                document_id=key,
                entity_key=doc.entity_key,
                market=doc.market,
                language=doc.language,
                source_kind=doc.source_kind,
                source_sha256=old["artifact"]["sha256"],
                source_url=old["artifact"]["source_url"],
                family_id=doc.family_id,
                split=split,
                exposure="seen",
            )
        )
    return p2, plan, documents, ledger


def review_markdown(gold: GoldManifest, p2: dict[str, Any]) -> bytes:
    lines = [
        "# 160 条公开 Train/Dev：正式题集准备草案",
        "",
        (
            "Train 100 / Dev 60；沿用已批准的 50 条指南试点并新增 110 条。"
            "所有原文均已见，Holdout 正文/题目未读取。新增题目待独立复核，"
            "无实际 corpus binding、检索成绩或正式验收。"
        ),
        "",
        "请同时复核 [跨页规则补充草案](./continuation-addendum.md)。",
        "",
    ]
    originals = {d["document_id"]: d for d in p2["documents"]}
    for number, item in enumerate(gold.cases, 1):
        doc = originals[item.document_ids[0]]
        lines += [
            f"## {number:03d}. {item.gold_id}",
            "",
            f"`{item.split}` / `{item.kind}`",
            "",
            item.query,
            "",
            (
                f"原文：[{item.document_ids[0]}](../../../../{doc['artifact']['path']})；"
                f"SHA `{doc['artifact']['sha256']}`。"
            ),
            "",
        ]
        for identity in item.financial_identities:
            lines.append(
                "财务身份：`"
                + json.dumps(identity.model_dump(mode="json"), ensure_ascii=False)
                + "`。"
            )
        for slot in item.answer_slots or []:
            lines.append(
                f"标准值 **{slot.value}**；单位 `{slot.unit}` × `{slot.scale}`；"
                f"币种 `{slot.currency}`。"
            )
            if slot.calculation:
                lines.append(
                    f"公式 `{slot.calculation.formula}`；"
                    f"角色 `{', '.join(slot.calculation.input_roles)}`。"
                )
        for evidence in item.evidence_groups:
            lines += ["", f"必需组 `{evidence.group_id}`（{evidence.space}）："]
            for source in evidence.alternatives:
                location = json.dumps(source.locator.model_dump(mode="json"), ensure_ascii=False)
                lines += [
                    (
                        f"文档 `{source.document_id}`；定位 `{location}`；"
                        f"行标签 `{source.row_label}`；期间 `{source.period_header}`。"
                    ),
                    "",
                    "> " + source.quote.replace("\n", "\n> "),
                    "",
                ]
    return (
        "\n".join(line.rstrip() for line in "\n".join(lines).splitlines()).rstrip() + "\n"
    ).encode()


def build(root: Path, output: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError("不覆盖既有题集")
    p2, plan, documents, ledger = preregistered(root)
    quote = load_frozen_contract()
    pilot_dir = root / "docs/evaluation/p3/guideline-pilot-50-draft-v1"
    pilot = GoldManifest.model_validate_json((pilot_dir / "gold.json").read_bytes())
    pilot_catalog = SourceCatalog.model_validate_json((pilot_dir / "sources.json").read_bytes())
    pilot_summary = json.loads((pilot_dir / "draft.json").read_bytes())
    request = json.loads((pilot_dir / "review-request.json").read_bytes())
    receipt = json.loads(
        (
            root / "docs/evaluation/p3/guideline-pilot-50-reviewed-v1/guideline-receipt.json"
        ).read_bytes()
    )
    if canonical_sha256(request["files"]) != receipt["independently_reviewed_artifact_sha256"]:
        raise ValueError("旧试点实际审批未绑定此复核包")
    if any(
        content_sha256((pilot_dir / name).read_bytes()) != digest
        for name, digest in request["files"].items()
    ):
        raise ValueError("批准试点包漂移")
    specs_raw = (root / "docs/evaluation/p3/public-train-dev-text-specs-v1.json").read_bytes()
    specs = json.loads(specs_raw)["specs"]
    if len(specs) != 28 or {s["document_id"] for s in specs} != set(NAMES):
        raise ValueError("28 条正文预登记不完整")
    p2_docs = {d["document_id"]: d for d in p2["documents"]}
    replay = PublicReplay(root, documents, p2_docs)
    try:
        for unit in pilot_catalog.units:
            replay.add(
                replay.documents[unit.document_id],
                unit.locator,
                unit.quote,
                header=unit.is_header,
                span=(unit.row_span, unit.col_span),
            )
        replay.contexts.update({c.cell_key: c for c in pilot_catalog.contexts})
        cases = list(pilot.cases)
        trace = dict(pilot_summary["numeric_truth_trace"])
        texts: dict[str, list[tuple[Source, str]]] = {}
        for spec in specs:
            doc = replay.documents[spec["document_id"]]
            source = replay.narrative(doc, spec["replay"])
            if source.quote_sha256 != spec["expected_quote_sha256"]:
                raise ValueError("正文原文摘要不符：" + spec["text_id"])
            texts.setdefault(doc.document_id, []).append((source, spec["query"]))
            item = case(
                doc,
                "public160-narrative-" + spec["text_id"],
                "narrative_single_hop",
                spec["query"],
                [group("disclosure", "narrative", [source])],
                [],
                [],
            )
            cases.append(
                item.model_copy(
                    update={
                        "gold_id": "public160-narrative-" + spec["text_id"],
                        "annotation_origin": "冻结指南 v1 后，独立已见原文回读；"
                        "新增题目待负责人复核。",
                    }
                )
            )
        used = {key for keys in trace.values() for key in keys}

        def amount(
            doc: Document,
            row: dict[str, Any],
            kind: str,
            disclosure: tuple[Source, str] | None = None,
        ) -> None:
            truth = replay.fact(row)
            label, period = truth.sources[0].row_label, truth.identity.period_end
            timing = (
                "as of"
                if truth.identity.period_type == "point_in_time"
                else "for the period ending"
            )
            if doc.language == "en":
                query = (
                    f"What is {NAMES[doc.document_id]}'s consolidated {label} "
                    f"{timing} {period}, in original report units?"
                )
            else:
                timing = "截至" if truth.identity.period_type == "point_in_time" else "年度结束于"
                query = (
                    f"{NAMES[doc.document_id]}{timing}{period}的合并口径{label}是多少？"
                    "按报告原单位作答。"
                )
            if kind == "table_single_hop":
                query = (
                    f"Locate the consolidated {label} source cell {timing} {period}, "
                    f"its row label and period header in {NAMES[doc.document_id]}."
                    if doc.language == "en"
                    else f"定位{NAMES[doc.document_id]}{timing}{period}合并报表的{label}原格"
                    "及行标签、期间表头。"
                )
            groups = [
                group(
                    "amount",
                    "table" if kind == "table_single_hop" else "fact",
                    truth.sources,
                )
            ]
            if disclosure:
                groups.append(group("disclosure", "narrative", [disclosure[0]]))
                query += (
                    " Also provide source evidence for: "
                    if doc.language == "en"
                    else " 同时提供原文证据回答："
                ) + disclosure[1]
            slots = [] if kind == "table_single_hop" else [numeric_slot(truth)]
            item = case(
                doc,
                "public160-" + kind + "-" + row["case_id"],
                kind,
                query,
                groups,
                [truth],
                slots,
            )
            item = item.model_copy(
                update={
                    "gold_id": "public160-" + kind + "-" + row["case_id"],
                    "annotation_origin": "已批准 P2 v5 数值、消费链与独立原文回读；"
                    "新增题目待负责人复核。",
                }
            )
            cases.append(item)
            trace[item.gold_id] = [row["case_id"]]
            used.add(row["case_id"])

        for split, keys in ADDITIONAL.items():
            for index, key in enumerate(keys):
                doc = replay.documents[key]
                if doc.split != split:
                    raise ValueError("额外题不能改变预登记 split")
                raw_rows = [
                    r
                    for r in p2["facts"]
                    if r["document_id"] == key
                    and r["availability"] == "available"
                    and r["scope"] == "consolidated"
                ]
                latest: dict[str, dict[str, Any]] = {}
                for row in sorted(raw_rows, key=lambda r: r["period_end"]):
                    latest[row["metric_code"]] = row
                ordered = sorted(
                    latest.values(),
                    key=lambda r: (
                        PRIORITY.index(r["metric_code"]) if r["metric_code"] in PRIORITY else 100,
                        r["metric_code"],
                    ),
                )
                count = AMOUNTS[split][index] - (key in CALC_DOCS)
                for row in ordered[:count]:
                    amount(doc, row, "structured")
                if key in CALC_DOCS:
                    pair = sorted(
                        [r for r in raw_rows if r["metric_code"] == "total_assets"],
                        key=lambda r: r["period_end"],
                        reverse=True,
                    )[:2]
                    if len(pair) != 2:
                        raise ValueError("计算缺少两个已批准同口径输入")
                    truths = [replay.fact(r) for r in pair]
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
                        f"What is the change in {NAMES[key]}'s consolidated total assets "
                        f"from {pair[1]['period_end']} to {pair[0]['period_end']}? "
                        "Provide both source cells in original units."
                        if doc.language == "en"
                        else f"{NAMES[key]}合并总资产从{pair[1]['period_end']}"
                        f"到{pair[0]['period_end']}的变化额是多少？"
                        "给出两期原格证据并按原单位作答。"
                    )
                    item = case(
                        doc,
                        "public160-delta-" + key,
                        "structured",
                        query,
                        [
                            group(role, "calc", t.sources)
                            for role, t in zip(calc.input_roles, truths, strict=True)
                        ],
                        truths,
                        [slot.model_dump(mode="json")],
                        calculation=True,
                    )
                    item = item.model_copy(
                        update={
                            "gold_id": "public160-delta-" + key,
                            "annotation_origin": "批准 P2 双期间输入独立回读；"
                            "冻结公式；新题待复核。",
                        }
                    )
                    cases.append(item)
                    trace[item.gold_id] = [r["case_id"] for r in pair]
                    used.update(trace[item.gold_id])
                available = [r for r in ordered if r["case_id"] not in used]
                needed = TABLES[split][index] + DIAGNOSTICS[split][index]
                if len(available) < needed:
                    raise ValueError("不同原格材料不足：" + key)
                for row in available[: TABLES[split][index]]:
                    amount(doc, row, "table_single_hop")
                available = [r for r in ordered if r["case_id"] not in used]
                for number, row in enumerate(available[: DIAGNOSTICS[split][index]]):
                    amount(doc, row, "diagnostic", texts[key][number])
        for split, quotas in QUOTAS.items():
            if Counter(c.kind for c in cases if c.split == split) != quotas:
                raise ValueError("公开 100/60 固定类型配额不符")
        if len({signature(c) for c in cases}) != 160:
            raise ValueError("等义题不能扩大分母")
        gold = GoldManifest(
            schema_version="p3-gold-v1",
            dataset_id="p3-public-train-dev-160-draft-v1",
            purpose="pilot",
            quote_normalization_version="quote-norm-v1",
            documents=documents,
            cases=cases,
            negative_controls=[],
        )
        catalog = SourceCatalog(
            schema_version="p3-match-source-v1",
            parser_version="public-independent-dom-native-pdf-v1",
            locator_version="locator-v1",
            normalization_version="quote-norm-v1",
            documents=documents,
            units=list(replay.units.values()),
            contexts=list(replay.contexts.values()),
        )
        files = {
            "gold.json": encoded(gold.model_dump(mode="json")),
            "sources.json": encoded(catalog.model_dump(mode="json")),
            "review.md": review_markdown(gold, p2),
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
        summary = {
            "schema_version": "p3-public-train-dev-draft-v1",
            "status": "pending_independent_review",
            "questions": 160,
            "reused_reviewed_pilot_questions": 50,
            "new_questions": 110,
            "split_types": {
                s: dict(Counter(c.kind for c in cases if c.split == s)) for s in QUOTAS
            },
            "p2_manifest_sha256": P2_HASH,
            "p2_consumption_sha256": content_sha256(
                (root / "docs/reviews/p2-core-v5-first-run/consumption.json").read_bytes()
            ),
            "p2_consumption_run_ids": [
                e.claim.run_id for e in ledger.events if e.claim.manifest_sha256 == P2_HASH
            ],
            "guideline_sha256": GUIDE_HASH,
            "document_plan_sha256": plan.fingerprint,
            "quote_contract_sha256": quote["contract_sha256"],
            "text_specs_sha256": content_sha256(specs_raw),
            "numeric_truth_trace": trace,
            "required_groups": sum(len(c.evidence_groups) for c in cases),
            "source_units": len(catalog.units),
            "html_producer_quote_differences": replay.anchor_quote_differences,
            "pdf_continuation_proofs": list(replay.continuation_proofs.values()),
            "registry_audit": audit_registry(plan, register_gold(plan, gold, digest)),
            "independent_review_complete": False,
            "corpus_binding_verified": False,
            "formal_acceptance": False,
            "task4_formal_ready": False,
            "holdout_body_read": False,
        }
        files["draft.json"] = encoded(summary)
        files["guide.snapshot.md"] = (
            root / "docs/evaluation/p3/annotation-guide-v1.md"
        ).read_bytes()
        files["guide.md"] = REVIEW_GUIDE.encode()
        files["continuation-addendum.md"] = CONTINUATION_ADDENDUM.encode()
        hashes = {name: content_sha256(data) for name, data in sorted(files.items())}
        packet_hash = canonical_sha256(hashes)
        files["review-request.json"] = encoded(
            {
                "schema_version": "p3-public-train-dev-review-request-v1",
                "status": "pending",
                "questions": 160,
                "new_questions": 110,
                "reused_reviewed_questions": 50,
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
            "questions": 160,
            "splits": {"train": 100, "dev": 60},
            "required_groups": summary["required_groups"],
            "source_units": summary["source_units"],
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
