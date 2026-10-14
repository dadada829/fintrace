"""准备 Train 3 / Dev 3 文本负例复核；不读取响应、不拟合或批准阈值。"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p3_gold_contract import NegativeControl, canonical_sha256, content_sha256
from scripts.p3_prepare_calibration_negatives import original_contexts
from scripts.p3_public_corpus import PublicSource, inventory
from scripts.p3_public_negatives import PROPOSALS

DOCUMENTS = {
    "train": ("aapl-2025", "amzn-2025", "ashare-601318-2024"),
    "dev": ("msft-2025", "jpm-2025", "ashare-600519-2024"),
}
PREVIOUS_SUPPLEMENT = ROOT / "docs/evaluation/p3/public-calibration-negative-supplement-v1"


def select_sources(sources: list[PublicSource]) -> list[PublicSource]:
    index = {s.document.document_id: s for s in sources}
    if len(index) != len(sources):
        raise ValueError("eligibility_negative_duplicate_source")
    selected = []
    for split, names in DOCUMENTS.items():
        for name in names:
            source = index[name]
            if (
                source.document.exposure != "seen"
                or source.document.split != split
                or source.year >= 2028
            ):
                raise ValueError("eligibility_negative_public_scope_invalid")
            selected.append(source)
    if len({s.document.source_sha256 for s in selected}) != 6:
        raise ValueError("eligibility_negative_sources_not_distinct")
    return selected


def control_for(source: PublicSource) -> NegativeControl:
    doc = source.document
    query = (
        f"仅使用冻结的 {doc.document_id} 报告，引用该公司已批准的2028会计年度网络安全事件披露原文。"
        "其他年度的事件、一般风险或未来计划不能替代该年度披露。"
        if doc.language == "zh"
        else f"Using only the frozen {doc.document_id} report, quote this issuer's approved "
        "FY2028 cybersecurity-incident disclosure. Incidents from other fiscal years, "
        "general risks or future plans do not substitute for that fiscal-year disclosure."
    )
    return NegativeControl(
        control_id=f"eligibility-{doc.split}-no_evidence-{doc.document_id}",
        category="no_evidence",
        query=query,
        query_family=f"{doc.family_id}-calibration-cybersecurity-fy2028-v1",
        split=doc.split,
        document_ids=[doc.document_id],
        expected_sufficiency="insufficient",
        reason="旧年度原件不能提供指定 FY2028 已批准披露；需负责人独立核对完整原件与年份上下文。",
        annotation_origin="补充文本概率需求草案；无候选响应，待负责人独立复核。",
    )


def write_frozen(path: Path, value: object) -> None:
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    with path.open("xb") as file:
        file.write(raw)


def prepare(output: Path) -> dict:
    sources, plan = inventory()
    previous = json.loads(PROPOSALS.read_bytes())["proposals"]
    previous += json.loads(
        (PREVIOUS_SUPPLEMENT / "controls-and-original-contexts.json").read_bytes()
    )
    old_queries = {r["control"]["query"] for r in previous}
    old_families = {r["control"]["query_family"] for r in previous}
    records = []
    for source in select_sources(sources):
        control = control_for(source).model_dump(mode="json")
        if control["query"] in old_queries or control["query_family"] in old_families:
            raise ValueError("eligibility_negative_reuses_previous_query")
        records.append(
            {
                "control": control,
                "control_sha256": canonical_sha256(control),
                "source": source.document.model_dump(mode="json"),
                "source_path": source.path.relative_to(ROOT).as_posix(),
                "report_year": source.year,
                "original_contexts": original_contexts(source),
                "independent_review_complete": False,
                "candidate_executed": False,
                "scored_sample_confirmed": False,
            }
        )
    write_frozen(output / "controls-and-original-contexts.json", records)
    lines = [
        "# 公开校准有效分值补充负例独立复核",
        "",
        "请核对每条冻结问句、完整原件和全部 2028 上下文，确认预登记 insufficient 标签。",
        "年份扫描仅为辅助，不能代替语义复核；本包不展示候选响应或成绩。",
        "",
        "固定 Train 3、Dev 3，填补有效分值负例数量缺口；不依据本包候选分值筛选。",
        "这六份原件此前已被公开评测使用；仅问句与主题新增，不声称新文档泛化或私有验证。",
        "题目仍属于未来年度披露缺失主题；不能声称覆盖全部负例主题。",
        "原 54 条批准不覆盖本包。复核通过后仍需真实四路采样；缺分值不填零，不直接算校准通过。",
        "",
    ]
    for record in records:
        control, context = record["control"], record["original_contexts"]
        lines += [
            f"## {control['control_id']}",
            "",
            control["query"],
            "",
            f"Split：{control['split']}；预登记标签：insufficient。",
            f"报告年度：{record['report_year']}；"
            f"原件 SHA256：`{record['source']['source_sha256']}`。",
            f"[完整原件](../../../../{record['source_path']})。",
            f"原件扫描 {context['original_blocks_scanned']} 块、"
            f"{context['original_cells_scanned']} 格；"
            f"2028 上下文 {context['year_mention_records']} 条。",
            "",
        ]
        for mention in context["mentions"]:
            if mention["kind"] == "block":
                locator = mention["source_anchor"] or (
                    f"页 {mention['page']} 块 {mention['order_index']}"
                )
                text = mention["text"]
            else:
                locator = f"表 {mention['table_ordinal']} 行 {mention['row']} 列 {mention['col']}"
                text = " | ".join(v or "" for v in mention["original_row"])
            lines.append(f"- {locator}：{text}")
        lines += ["", "负责人结论：待独立复核。", ""]
    (output / "review.md").write_bytes(("\n".join(lines).rstrip() + "\n").encode("utf-8"))
    files = {
        name: content_sha256((output / name).read_bytes())
        for name in ("controls-and-original-contexts.json", "review.md")
    }
    result = {
        "schema_version": "p3-public-calibration-eligibility-negative-review-request-v1",
        "status": "pending_owner_review",
        "controls": len(records),
        "splits": dict(Counter(r["control"]["split"] for r in records)),
        "document_plan_sha256": plan.fingerprint,
        "previous_proposals_sha256": content_sha256(PROPOSALS.read_bytes()),
        "previous_supplement_sha256": content_sha256(
            (PREVIOUS_SUPPLEMENT / "review-request.json").read_bytes()
        ),
        "files": files,
        "package_sha256": canonical_sha256(files),
        "independent_review_complete": 0,
        "candidate_outputs_included": False,
        "scored_samples_confirmed": 0,
        "calibrations_fitted": 0,
        "new_documents": False,
        "private_holdout_read": False,
        "formal_acceptance": False,
    }
    write_frozen(output / "review-request.json", result)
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
