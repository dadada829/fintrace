"""重放本轮本人意见、完整附注补查与R09来源筛查；不新增独立Gold。"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import socket
import sys

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]


def deny(*args, **kwargs):
    raise RuntimeError("离线附注补查禁止网络连接")


socket.socket.connect = deny
socket.create_connection = deny

from app.ingest.layout import html_blocks
from app.ingest.normalize import parse_number
from scripts.p5_prepare_turnover_review import parsed_tables

BASE = "docs/evaluation/p5/development-expansion-v3/"
PACKET = "docs/evaluation/p5/development-followup-20261023/d2-contrast-v1/"
INPUTS = {}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def jb(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def read(path):
    raw = (ROOT / path).read_bytes()
    INPUTS[path] = {"path": path, "sha256": sha(raw), "bytes": len(raw)}
    return raw


def load(path):
    return json.loads(read(path))


def block(bs, n):
    b = bs[n]
    return {"block_ordinal": n, "text": b.text, "text_sha256": sha(b.text.encode()),
            "source_anchor": b.source_anchor, "source_table_ordinal": b.source_table_ordinal}


def build():
    cases = load(PACKET + "cases.json")
    existing_gold = load(BASE + "reviews/supplemental/round-001/combined-development-gold.json")
    if len(existing_gold) != 58:
        raise ValueError("独立标签基线变化，须显式生成后继统计")
    page_sha = sha(read(PACKET + "review.html"))
    case_sha = INPUTS[PACKET + "cases.json"]["sha256"]
    documents = load(BASE + "batches/r11-positive-audits-v1/dataset-with-audits.json")["documents"]
    exposed = {d["file_sha256"] for d in documents if d["split"] == "dev" and d["content_exposed"]}
    policy_specs = load(BASE + "batches/r12-negative-scope-v1/sources.json")
    audit_specs = load(BASE + "batches/r11-positive-audits-v1/sources.json")
    parsed = {}
    for spec in [s for s in policy_specs if s["source_id"] in ["adbe-2022", "kss-2021"]] + audit_specs:
        if spec["source_sha256"] not in exposed:
            raise PermissionError("正文读取前排除未登记曝光来源")
        path = (ROOT / spec["local_path"]).resolve(strict=True)
        if not path.is_relative_to((ROOT / "backend/var").resolve()):
            raise PermissionError("原件不在登记缓存")
        raw = read(spec["local_path"])
        if sha(raw) != spec["source_sha256"]:
            raise ValueError("原件摘要变化")
        parsed[spec["source_id"]] = (spec, html_blocks(raw.decode("utf-8")), parsed_tables(raw))

    # 按实际答复的提问分组绑定，不补写逐行理由，不把寻找证据指令变成认可新事件。
    responses = [
        {"source": "user_message", "exact_answer": "按照你的建议来 数字一致",
         "scope": "Q1～Q3数字一致并采用已解释的比较口径；不表示规则标签"},
        {"source": "call_abaf739d24134ae5b05adfcd72da10cc:0", "exact_answer": "值得提醒",
         "case_ids": [c["case_id"] for c in cases[:3]], "scope": "问题所列Q1～Q3提醒判断"},
        {"source": "call_abaf739d24134ae5b05adfcd72da10cc:1", "exact_answer": "核过，值得提醒",
         "case_ids": [c["case_id"] for c in cases[3:]], "scope": "问题所列Q4/Q5整体意见；未提供具体触发事件或理由"},
        {"source": "call_4eca902f289f4b0e924bcd3927101707:0", "exact_answer": "你自己找一下就行",
         "scope": "授权助手寻找具体会计变更及原文；不是对尚未展示的新事件作独立确认"},
    ]
    records = []
    for c in cases:
        records.append({"display_id": c["display_id"], "case_id": c["case_id"],
                        "source_sha256": c["source_sha256"], "period": c["period"],
                        "rule_code": c["rule_code"], "review_actor": "user",
                        "annotation_actor": "codex", "notice_judgment": "worthy_of_separate_notice",
                        "source_consistency": "consistent" if c["rule_code"] == "R06" else None,
                        "period_policy_adopted": c["rule_code"] == "R06",
                        "reported_other_notes_reviewed": c["rule_code"] == "R12",
                        "additional_reason": None, "rule_gold_label": None,
                        "is_independent_gold": False,
                        "disposition": "notice_outside_current_r06_direction" if c["rule_code"] == "R06"
                        else "material_event_evidence_not_yet_independently_bound",
                        "evidence_packet_sha256": case_sha, "display_page_sha256": page_sha})
    human = {"schema_version": "p5-d2-human-notice-record-v1", "date_local": "2026-10-23",
             "responses": responses, "records": records, "independent_gold_added": 0,
             "existing_source_packets_modified": 0}

    scan = re.compile(r"change[ds]?|adopt(?:ed|ion)?|revis(?:ed|ion)|reclassif|recast|"
                      r"useful li|accounting standard|accounting polic|accounting estimat|"
                      r"retrospect|prospectiv|reassess", re.IGNORECASE)
    policy = []
    # 连续保存全部附注的块及实际表格。关键词只用于导航，不是无重大变更的证明。
    for key, start, end, count in [("adbe-2022", 797, 1260, 19), ("kss-2021", 555, 754, 7)]:
        spec, bs, tree = parsed[key]
        note_starts = [n for n in range(start, end) if re.match(r"^(?:NOTE\s+\d+\b|\d{1,2}\.\s+[A-Z])", bs[n].text)]
        if len(note_starts) != count:
            raise ValueError("附注章节数变化")
        tmap = {t.ordinal: t for t in tree[0]}
        ordinals = sorted({bs[n].source_table_ordinal for n in range(start, end)
                           if bs[n].source_table_ordinal is not None})
        tables = [{"table_ordinal": n, "grid": tmap[n].grid,
                   "table_sha256": sha(jb(tmap[n].grid))} for n in ordinals if n in tmap]
        policy.append({"source_id": key, "source_sha256": spec["source_sha256"],
                       "source_url": spec["source_url"], "notes_start": start, "end_exclusive": end,
                       "following_block": block(bs, end), "note_starts": note_starts,
                       "note_count": count, "blocks": [block(bs, n) for n in range(start, end)],
                       "tables": tables, "signal_scan_pattern": scan.pattern,
                       "navigation_hit_ordinals": [n for n in range(start, end) if scan.search(bs[n].text)],
                       "review_scope": "全部附注连续归档、关键词定位及已列候选的上下文/表格核对；不冒充人工逐字通读或证实不存在其他变更。"})
    adobe = parsed["adbe-2022"][1]
    kohl = parsed["kss-2021"][1]
    assert "not material" in adobe[957].text
    assert "no impact" in adobe[878].text.lower()
    assert "reassessed our lease term" in kohl[667].text
    assert "200" in kohl[667].text and "additional lease assets and liabilities" in kohl[667].text
    findings = {
        "Q4": {"status": "no_qualified_material_change_evidence_found_in_examined_candidates",
               "candidates": [block(adobe, n) for n in [808, 848, 878, 895, 957]],
               "conclusion": "购买价分摊估计调整明确不重大、广告分类调整无损益影响；寿命范围不是本期发生变更的证明。不推翻本人提醒意见，也不生成重大变更正例或整期负例。"},
        "Q5": {"status": "new_actual_lease_reassessment_candidate",
               "event_dependency_key": "entity:885639:R12:2021-sephora-lease-reassessment",
               "report_period": cases[4]["period"], "timing": "current_period",
               "effective_date_exact": None, "context": [block(kohl, n) for n in range(662, 681)],
               "source_page_printed": 51, "note": "Note 3 Leases",
               "identified_by": "codex", "event_specific_independent_confirmation": None,
               "materiality": None, "incremental_effect_amount": None,
               "related_tables": [47, 48, 49, 50, 51, 52],
               "conclusion": "200家Sephora店中店投资引发租赁期限重估、增加资产负债并改变部分分类。未给出本次重估的单独金额，不能把租赁总余额差或新取得融资租赁资产总额全归因于它。重大性及具体事件级独立资格尚未绑定。"},
    }
    policy_output = {"schema_version": "p5-d2-policy-followup-v1", "date_local": "2026-10-23",
                     "notes": policy, "findings": findings, "new_gold": 0}

    screen = []
    for spec in audit_specs:
        _, _, tree = parsed[spec["source_id"]]
        candidates = []
        for table in tree[0]:
            for (r, c), concept in table.cell_concepts.items():
                if concept != "Goodwill":
                    continue
                value = parse_number(table.grid[r][c])
                context = table.cell_context_refs.get((r, c))
                candidates.append({"table_ordinal": table.ordinal, "row": r, "col": c,
                                   "concept": concept, "raw_text": table.raw_text_at(r, c),
                                   "value": str(value) if value is not None else None,
                                   "period": table.cell_periods.get((r, c)), "context_ref": context,
                                   "context_sha256": sha(tree[1][context].encode()) if context in tree[1] else None,
                                   "row_text": table.grid[r], "qualified_balance": False})
        screen.append({"source_id": spec["source_id"], "source_sha256": spec["source_sha256"],
                       "goodwill_tag_cells": candidates,
                       "explicit_zero_tag_cells": sum(c["value"] == "0" for c in candidates),
                       "status": "tag_absent_not_zero" if not candidates else "candidate_cells_require_scope_period_unit_qualification",
                       "rule_label": None})
    assert sum(r["explicit_zero_tag_cells"] for r in screen) == 0
    summary = {"date_local": "2026-10-23", "human_notice_cases": len(records),
               "r06_notice_outside_direction": 3, "r12_event_binding_pending": 2,
               "new_actual_policy_change_candidates": 1,
               "policy_note_chapters_archived": sum(p["note_count"] for p in policy),
               "r09_source_files_screened": len(screen), "r09_explicit_zero_tag_cells": 0,
               "r09_missing_tag_sources": sum(r["status"] == "tag_absent_not_zero" for r in screen),
               "independent_gold_added": 0, "current_independent_gold": len(existing_gold),
               "model_sends": 0, "runtime_inputs_modified": 0, "database_connections": 0,
               "unseen_contents_read": 0}
    read(OUT.relative_to(ROOT).as_posix() + "/verify_followup.py")
    return {"human-review.json": jb(human), "policy-followup.json": jb(policy_output),
            "goodwill-source-screen.json": jb({"sources": screen,
                "limitation": "只筛Goodwill标签，不代表语义穷举；缺标签/破折号不当0，调整列/分部/母公司/重述表不冒充合并商誉余额；未新增负例。"}),
            "summary.json": jb(summary), "input-manifest.json": jb({"files": sorted(INPUTS.values(), key=lambda r: r["path"])})}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    for name, raw in build().items():
        path = OUT / name
        if args.check:
            if path.read_bytes() != raw:
                raise ValueError("意见/来源与封存结果不一致：" + name)
        else:
            if path.exists() and path.read_bytes() != raw:
                raise ValueError("禁止覆盖不同历史快照：" + name)
            path.write_bytes(raw)
    print("D2意见及补查通过：5项提醒意见、26章附注归档、1项新租赁重估候选、R09六来源筛查；新增Gold0。")
