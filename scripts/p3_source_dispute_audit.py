"""离线复核两条 Train 许可题的替代原文；只产出复核包，不更改 Gold。"""

from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.rag.original_html import read_html_regions
from scripts.p3_corpus_guard import file_sha
from scripts.p3_evidence_match import (
    MatchCandidate,
    SourceCatalog,
    SourceReference,
    SourceUnit,
    covers,
)
from scripts.p3_gold_contract import (
    Case,
    Locator,
    Source,
    canonical_sha256,
    content_sha256,
    normalize_quote,
)
from scripts.p3_public_binding import unique_subquote
from scripts.p3_split_gold import write_new
from scripts.p3_support_semantic_audit import frozen_run, original_train_row

QUERY_IDS = (
    "guide50-narrative-aapl-2025-3",
    "guide50-diagnostic-aapl-2025-cfo_operating-2025-09-27",
)
ANCHORS = ("html[1]>body[1]>div[126]#1", "html[1]>body[1]>div[190]#1", "html[1]>body[1]>div[191]#1")


def train_case(raw: bytes, query_id: str, allowed: set[str]) -> Case:
    """先用已冻结 Train 白名单拒绝，随后只解码一个对象，禁止加载整份 Gold。"""
    if query_id not in allowed:
        raise ValueError("source_dispute_non_train_query_forbidden")
    matches = list(
        re.finditer(rb'"gold_id"\s*:\s*' + re.escape(json.dumps(query_id).encode()), raw)
    )
    if len(matches) != 1:
        raise ValueError("source_dispute_case_not_unique")
    start = raw.rfind(b"{", 0, matches[0].start())
    depth, in_string, escaped = 0, False, False
    for offset in range(start, len(raw)):
        char = raw[offset]
        if in_string:
            if escaped:
                escaped = False
            elif char == 92:
                escaped = True
            elif char == 34:
                in_string = False
        elif char == 34:
            in_string = True
        elif char == 123:
            depth += 1
        elif char == 125:
            depth -= 1
            if depth == 0:
                case = Case.model_validate_json(raw[start : offset + 1])
                if case.gold_id != query_id or case.split != "train":
                    raise ValueError("source_dispute_train_identity_mismatch")
                return case
    raise ValueError("source_dispute_case_not_closed")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--train-run", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    bindings = json.loads((args.binding / "files.sha256.json").read_bytes())
    for name in ("gold.json", "gold.access.json", "sources.json"):
        if file_sha(args.binding / name) != bindings[name]:
            raise ValueError("source_dispute_binding_digest_mismatch")
    access = json.loads((args.binding / "gold.access.json").read_bytes())
    raw_gold = (args.binding / "gold.json").read_bytes()
    if access["visibility"] != "public_train_dev" or access["artifact_sha256"] != content_sha256(
        raw_gold
    ):
        raise ValueError("source_dispute_non_public_gold_forbidden")
    manifest = frozen_run(args.train_run, "support-verification-train-v3")
    plans = json.loads((args.train_run / "plan.json").read_bytes())["cases"]
    allowed = {p["query_id"] for p in plans if p["split"] == "train"}
    cases = [train_case(raw_gold, qid, allowed) for qid in QUERY_IDS]
    catalog = SourceCatalog.model_validate_json((args.binding / "sources.json").read_bytes())
    document = next(d for d in catalog.documents if d.document_id == "aapl-2025")
    data = args.original.read_bytes()
    regions = read_html_regions(data, source_sha256=document.source_sha256)
    paragraphs = []
    for anchor in ANCHORS:
        found = [r for r in regions if r.source_anchor == anchor]
        if len(found) != 1:
            raise ValueError("source_dispute_original_anchor_not_unique")
        paragraphs.append({"source_anchor": anchor, "quote": found[0].quote})
    locator = Locator(
        kind="html_anchor",
        source_anchor=ANCHORS[2],
        page=None,
        bbox=None,
        table_ordinal=None,
        row=None,
        col=None,
    )
    source = Source(
        document_id=document.document_id,
        source_sha256=document.source_sha256,
        locator=locator,
        quote=paragraphs[2]["quote"],
        quote_sha256=content_sha256(normalize_quote(paragraphs[2]["quote"]).encode()),
        normalization_version="quote-norm-v1",
        row_label=None,
        period_header=None,
    )
    unit = SourceUnit(
        document_id=source.document_id,
        source_sha256=source.source_sha256,
        locator=locator,
        quote=source.quote,
        quote_sha256=source.quote_sha256,
        is_header=False,
        row_span=1,
        col_span=1,
    )
    if any(u.document_id == unit.document_id and u.locator == locator for u in catalog.units):
        raise ValueError("source_dispute_expected_unregistered_source_already_present")
    proposed_catalog = SourceCatalog.model_validate(
        {**catalog.model_dump(), "units": [*catalog.units, unit]}
    )
    proposals, windows = [], []
    for case in cases:
        group = next(g for g in case.evidence_groups if g.group_id == "disclosure")
        if (
            len(group.alternatives) != 1
            or group.alternatives[0].locator.source_anchor != ANCHORS[0]
            or normalize_quote(group.alternatives[0].quote)
            != normalize_quote(paragraphs[0]["quote"])
        ):
            raise ValueError("source_dispute_existing_reference_changed")
        new_group = group.model_copy(update={"alternatives": [*group.alternatives, source]})
        new_case = case.model_copy(
            update={
                "evidence_groups": [
                    new_group if g.group_id == group.group_id else g for g in case.evidence_groups
                ]
            }
        )
        proposals.append(
            {
                "gold_id": case.gold_id,
                "query": case.query,
                "split": "train",
                "group_id": group.group_id,
                "existing_alternatives": [s.model_dump(mode="json") for s in group.alternatives],
                "proposed_addition": source.model_dump(mode="json"),
            }
        )
        selected = [p for p in plans if p["query_id"] == case.gold_id]
        if len(selected) != 4 or len({p["path"] for p in selected}) != 4:
            raise ValueError("source_dispute_four_path_population_changed")
        for plan in selected:
            original = original_train_row(plan, args.baseline)
            if plan["bundle"]["query"] != case.query:
                raise ValueError("source_dispute_original_question_changed")
            matches = []
            for i, item in enumerate(plan["bundle"]["items"]):
                if item["source_type"] != "narrative":
                    continue
                for j, f in enumerate(item["source_fragments"]):
                    if f["document_hash"] != source.source_sha256 or not any(
                        loc["source_anchor"] == ANCHORS[2] for loc in f["locators"]
                    ):
                        continue
                    part = unique_subquote(f["quote"], source.quote)
                    if (
                        part is None
                        or f["quote_normalized"] != normalize_quote(f["quote"])
                        or f["quote_hash"] != content_sha256(normalize_quote(f["quote"]).encode())
                    ):
                        continue
                    candidate = MatchCandidate(
                        candidate_id=item["evidence_id"],
                        catalog_sha256=proposed_catalog.fingerprint,
                        parser_version=proposed_catalog.parser_version,
                        locator_version="locator-v1",
                        normalization_version="quote-norm-v1",
                        space="narrative",
                        table_kind=None,
                        references=[SourceReference(unit_key=unit.key, quote=part)],
                        fact=None,
                        calculation=None,
                    )
                    if not covers(
                        candidate, new_group, case=new_case, catalog=proposed_catalog
                    ).hit:
                        raise ValueError("source_dispute_proposed_reference_replay_failed")
                    matches.append({"item_index": i, "fragment_index": j, "fragment": f})
            frozen_groups = original["full_source_score"]["matched_groups"]
            windows.append(
                {
                    "query_id": case.gold_id,
                    "path": plan["path"],
                    "sample_file": plan["sample_file"],
                    "sample_sha256": plan["sample_sha256"],
                    "frozen_support_label": plan["support_label"],
                    "frozen_matched_groups": frozen_groups,
                    "proposed_source_matches": matches,
                    "hypothetical_complete_if_owner_approves": bool(matches)
                    and {*frozen_groups, "disclosure"}
                    == {g.group_id for g in case.evidence_groups},
                }
            )
    args.output.mkdir(parents=True, exist_ok=False)
    write_new(
        args.output / "alternatives.json",
        {
            "status": "proposed_not_applied",
            "base_gold_sha256": content_sha256(raw_gold),
            "base_source_catalog_sha256": bindings["sources.json"],
            "proposals": proposals,
            "proposed_source_unit": unit.model_dump(mode="json"),
        },
    )
    write_new(
        args.output / "original-paragraphs.json",
        {"document": document.model_dump(mode="json"), "paragraphs": paragraphs},
    )
    write_new(
        args.output / "window-audit.json",
        {
            "windows": windows,
            "train_cases_parsed": len(cases),
            "dev_label_rows_parsed": 0,
            "original_windows_checked": len(windows),
            "frozen_negative_windows": sum(w["frozen_support_label"] == 0 for w in windows),
            "windows_with_exact_original_alternative": sum(
                bool(w["proposed_source_matches"]) for w in windows
            ),
            "hypothetical_complete_if_owner_approves": sum(
                w["hypothetical_complete_if_owner_approves"] for w in windows
            ),
            "source_catalog_missing_proposed_anchor": True,
            "gold_or_labels_changed": False,
            "new_model_calls": 0,
            "new_database_connections": 0,
            "formal_acceptance": False,
        },
    )
    with zipfile.ZipFile(
        args.output / "original.zip", "x", compression=zipfile.ZIP_DEFLATED
    ) as archive:
        archive.writestr("aapl-2025-original.htm", data)
    lines = [
        "# Apple 许可披露等价来源复核",
        "",
        "本包只展示冻结问句、原文和来源登记，不展示任何候选响应、判定或分数。工程提议不能代替负责人语义结论。",
        "",
        "拟保留原第126段，给以下两道 Train 题的 disclosure 组增补第191段为可选等价来源，"
        "并同步登记该真实来源单元。第190段仅作上下文，不单独作为新答案依据。",
        "",
        f"完整原件 SHA256：`{document.source_sha256}`。"
        "[原件归档](original.zip)；"
        "[打开本机完整原件](../../../../backend/var/samples/html/aapl-10k.htm)。",
        "",
        "请独立判断：原问句的 or 是否允许第191段关于获取许可不确定性的原文成为等价依据；"
        "如不同意，请说明还缺少哪项原问句要求。"
        "复合题金额来源保持原登记，不能用文字来源替代金额。",
        "",
    ]
    for proposal in proposals:
        lines += [
            f"## {proposal['gold_id']}",
            "",
            proposal["query"],
            "",
            "拟增补组：disclosure；金额、期间、范围和原有来源不改。负责人结论：待复核。",
            "",
        ]
    for i, p in enumerate(paragraphs):
        heading = ("原登记依据", "相邻标题，仅作上下文", "拟增补依据")[i]
        lines += [
            f"## {heading}：{p['source_anchor']}",
            "",
            p["quote"],
            "",
        ]
    (args.output / "review.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    if (
        any(file_sha(args.train_run / name) != digest for name, digest in manifest.items())
        or any(
            file_sha(args.binding / name) != bindings[name]
            for name in ("gold.json", "gold.access.json", "sources.json")
        )
        or file_sha(args.original) != document.source_sha256
    ):
        raise ValueError("source_dispute_input_changed")
    files = {p.name: file_sha(p) for p in sorted(args.output.iterdir()) if p.is_file()}
    write_new(
        args.output / "review-request.json",
        {
            "status": "pending_owner_review",
            "schema_version": "p3-source-alternative-review-request-v1",
            "files": files,
            "packet_sha256": canonical_sha256(files),
            "question_ids": list(QUERY_IDS),
            "independent_owner_approval_required": True,
        },
    )
    print(
        json.dumps(
            {
                "windows": len(windows),
                "exact_source_windows": sum(bool(w["proposed_source_matches"]) for w in windows),
                "frozen_negative_windows": sum(w["frozen_support_label"] == 0 for w in windows),
                "new_model_calls": 0,
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
