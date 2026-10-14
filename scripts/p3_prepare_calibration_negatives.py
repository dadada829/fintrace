"""准备独立公开报告上的 12 条校准负例复核包；不拟合阈值、不读取私有来源。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.ingest.parser import parse_document
from scripts.p3_gold_contract import NegativeControl, canonical_sha256, content_sha256
from scripts.p3_public_corpus import PublicSource, inventory, verified_bytes
from scripts.p3_public_negatives import PROPOSALS
from scripts.p3_split_gold import write_new

TRAIN_DOCUMENTS = (
    "ashare-000001-2024",
    "ashare-000333-2024",
    "ashare-600031-2024",
    "ashare-600276-2024",
    "ashare-600585-2024",
    "gs-2025",
    "intc-2024",
    "nvda-2024",
    "orcl-2024",
    "tsla-2024",
    "wmt-2025",
)
DEV_DOCUMENTS = ("adbe-2024",)
YEAR = re.compile(r"(?<!\d)2028(?!\d)")


def select_sources(sources: list[PublicSource]) -> list[PublicSource]:
    """按事先固定文档顺序选择，绝不按候选分值或运行成功筛选。"""
    index = {s.document.document_id: s for s in sources}
    if len(index) != len(sources):
        raise ValueError("calibration_negative_duplicate_source")
    selected = []
    for split, document_ids in (("train", TRAIN_DOCUMENTS), ("dev", DEV_DOCUMENTS)):
        for key in document_ids:
            source = index[key]
            if (
                source.document.exposure != "seen"
                or source.document.split != split
                or source.year >= 2028
            ):
                raise ValueError("calibration_negative_public_scope_invalid")
            selected.append(source)
    if len({s.document.source_sha256 for s in selected}) != 12:
        raise ValueError("calibration_negative_sources_not_independent")
    return selected


def control_for(source: PublicSource) -> NegativeControl:
    doc = source.document
    query = (
        f"仅使用冻结的 {doc.document_id} 报告，引用该公司已批准的2028会计年度市场风险披露原文。"
        "未来偿付计划或准则生效日期不能替代该年度披露。"
        if doc.language == "zh"
        else f"Using only the frozen {doc.document_id} report, quote this issuer's approved "
        "FY2028 market-risk disclosure. Future payment schedules or accounting effective "
        "dates do not substitute for that fiscal-year disclosure."
    )
    return NegativeControl(
        control_id=f"calibration-{doc.split}-no_evidence-{doc.document_id}",
        category="no_evidence",
        query=query,
        query_family=f"{doc.family_id}-calibration-no-evidence-fy2028-v1",
        split=doc.split,
        document_ids=[doc.document_id],
        expected_sufficiency="insufficient",
        reason="旧年度冻结原件不能提供指定 FY2028 已批准披露；所有相关年份上下文须独立复核。",
        annotation_origin="公开原件上的新请求草案；待负责人独立复核及实际路径分值采样。",
    )


def original_contexts(source: PublicSource) -> dict[str, Any]:
    original = parse_document(verified_bytes(source), filename=source.path.name)
    mentions = []
    block_count, cell_count = len(original.blocks), 0
    for block in original.blocks:
        if not YEAR.search(block.text or ""):
            continue
        mentions.append(
            {
                "kind": "block",
                "order_index": block.order_index,
                "page": block.page_no,
                "source_anchor": block.source_anchor,
                "text": block.text,
            }
        )
    for table in original.tables:
        for ri, row in enumerate(table.grid):
            for ci, value in enumerate(row):
                cell_count += 1
                quote = table.raw_overrides.get((ri, ci), value) or ""
                if YEAR.search(quote):
                    mentions.append(
                        {
                            "kind": "table_cell",
                            "table_ordinal": table.ordinal,
                            "row": ri,
                            "col": ci,
                            "text": quote,
                            "original_row": row,
                            "original_headers": table.grid[: table.header_rows],
                            "original_title": table.title,
                        }
                    )
    return {
        "original_blocks_scanned": block_count,
        "original_cells_scanned": cell_count,
        "year_mention_records": len(mentions),
        "mentions": mentions,
        "original_source_sha256": source.document.source_sha256,
        "year_scan_is_auxiliary_not_semantic_absence_proof": True,
    }


def prepare(output: Path) -> dict[str, Any]:
    sources, plan = inventory()
    selected = select_sources(sources)
    existing = json.loads(PROPOSALS.read_bytes())["proposals"]
    old_queries = {p["control"]["query"] for p in existing}
    old_families = {p["control"]["query_family"] for p in existing}
    old_negative_documents = {d for p in existing for d in p["control"]["document_ids"]}
    records = []
    for source in selected:
        control = control_for(source)
        if (
            control.query in old_queries
            or control.query_family in old_families
            or source.document.document_id in old_negative_documents
        ):
            raise ValueError("calibration_negative_reuses_prior_request_or_negative_document")
        records.append(
            {
                "control": control.model_dump(mode="json"),
                "control_sha256": canonical_sha256(control.model_dump(mode="json")),
                "source": source.document.model_dump(mode="json"),
                "source_path": source.path.relative_to(ROOT).as_posix(),
                "report_year": source.year,
                "original_contexts": original_contexts(source),
                "independent_review_complete": False,
                "candidate_executed": False,
                "scored_sample_confirmed": False,
            }
        )
    write_new(output / "controls-and-original-contexts.json", records)
    lines = [
        "# 公开校准补充负例独立复核",
        "",
        "请核对冻结问句、原报告年度及全部 2028 上下文，确认指定年度已批准披露是否缺失。",
        "年份扫描仅为辅助；没有年份命中也不等于已经证明语义缺失。原件可按链接完整审阅。",
        "本包不展示候选响应。全部题目仅为草案，工程扫描不代签负责人结论。",
        "",
        "固定选择 Train 11、Dev 1，涉及 12 个不同原件，均未被原 42 条负例使用。",
        "它们仍属于同一未来年度缺证据主题；不能据此声称跨主题泛化。",
        "通过语义复核后仍须实测：若没有有效分值，不能填零或算进带分值样本门。",
        "",
    ]
    for record in records:
        control = record["control"]
        context = record["original_contexts"]
        lines += [
            f"## {control['control_id']}",
            "",
            control["query"],
            "",
            f"Split：{control['split']}；预登记标签：insufficient。",
            f"原报告年度：{record['report_year']}；"
            f"原件 SHA256：`{record['source']['source_sha256']}`。",
            f"[完整原件](../../../../{record['source_path']})。",
            f"原件解析扫描 {context['original_blocks_scanned']} 块、"
            f"{context['original_cells_scanned']} 格；"
            f"2028 上下文 {context['year_mention_records']} 条。",
            "",
        ]
        for mention in context["mentions"]:
            if mention["kind"] == "block":
                locator = (
                    mention["source_anchor"] or f"页 {mention['page']} 块 {mention['order_index']}"
                )
                text = mention["text"]
            else:
                locator = f"表 {mention['table_ordinal']} 行 {mention['row']} 列 {mention['col']}"
                text = " | ".join(v or "" for v in mention["original_row"])
            lines += [f"- {locator}：{text}"]
        lines += ["", "负责人结论：待独立复核。", ""]
    (output / "review.md").write_text("\n".join(lines), encoding="utf-8")
    files = {
        n: content_sha256((output / n).read_bytes())
        for n in ("controls-and-original-contexts.json", "review.md")
    }
    result = {
        "schema_version": "p3-public-calibration-negative-review-request-v1",
        "status": "pending_owner_review",
        "controls": len(records),
        "splits": dict(Counter(r["control"]["split"] for r in records)),
        "document_plan_sha256": plan.fingerprint,
        "previous_proposals_sha256": content_sha256(PROPOSALS.read_bytes()),
        "files": files,
        "package_sha256": canonical_sha256(files),
        "independent_review_complete": 0,
        "candidate_outputs_included": False,
        "scored_samples_confirmed": 0,
        "calibrations_fitted": 0,
        "private_holdout_read": False,
        "formal_acceptance": False,
    }
    write_new(output / "review-request.json", result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    print(json.dumps(prepare(args.output), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
