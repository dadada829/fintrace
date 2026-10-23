"""从已曝光原年报准备五项补充复核；不写 gold、运行快照或数据库。"""

from __future__ import annotations

import argparse
from datetime import date
from decimal import Decimal, localcontext
from html import escape
import hashlib
import json
from pathlib import Path
import re
import socket
import sys

ROOT = Path(__file__).resolve().parents[5]
OUT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]


def forbidden(*args, **kwargs):
    raise RuntimeError("D2 复核准备禁止网络连接")


socket.socket.connect = forbidden
socket.create_connection = forbidden

from app.ingest.layout import html_blocks
from app.ingest.normalize import parse_number
from scripts.p5_prepare_turnover_review import parsed_tables

BASE = "docs/evaluation/p5/development-expansion-v3/"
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


def fragment(blocks, ordinal):
    block = blocks[ordinal]
    return {"block_ordinal": ordinal, "text": block.text,
            "text_sha256": sha(block.text.encode()), "source_anchor": block.source_anchor}


def cell(parsed, digest, ordinal, row, col, period, concept, scale):
    tables, contexts, tags = parsed
    table = next(t for t in tables if t.ordinal == ordinal)
    loc = (row, col)
    value = parse_number(table.grid[row][col])
    context = table.cell_context_refs.get(loc)
    attrs = tags.get((context, concept, value), [])
    if (value is None or table.cell_periods.get(loc) != (period["end"], period["start"])
            or table.cell_concepts.get(loc) != concept
            or table.cell_currencies.get(loc) != "USD" or context not in contexts
            or re.search(r"<(?:xbrli:segment|xbrldi:(?:explicit|typed)member)\b",
                         contexts[context], re.IGNORECASE)
            or not attrs or any(a.get("scale") != str(scale) or a.get("sign") for a in attrs)):
        raise ValueError("源格金额/期间/概念/合并范围/币种/量级不符")
    return {"source_sha256": digest, "table_ordinal": ordinal, "row": row, "col": col,
            "row_text": table.grid[row], "table_header_rows": table.grid[:4],
            "table_sha256": sha(jb(table.grid)), "raw_text": table.raw_text_at(row, col),
            "concept": concept, "context_ref": context,
            "context_sha256": sha(contexts[context].encode()), "period": period,
            "value": str(value), "currency": "USD", "scale": 10**scale,
            "scope": "consolidated"}


def period(start, end):
    return {"kind": "duration", "start": start, "end": end}


def grow(spec, parsed, blocks, display, current, prior, cols, locs, scale, context_orders):
    revenue_col, cfo_col, prior_revenue_col, prior_cfo_col = cols
    revenue_table, revenue_row, cfo_table, cfo_row = locs
    concept = "RevenueFromContractWithCustomerExcludingAssessedTax"
    facts = {
        "current_revenue": cell(parsed, spec["source_sha256"], revenue_table, revenue_row,
                                revenue_col, current, concept, scale),
        "prior_revenue": cell(parsed, spec["source_sha256"], revenue_table, revenue_row,
                              prior_revenue_col, prior, concept, scale),
        "current_cfo": cell(parsed, spec["source_sha256"], cfo_table, cfo_row, cfo_col,
                            current, "NetCashProvidedByUsedInOperatingActivities", scale),
        "prior_cfo": cell(parsed, spec["source_sha256"], cfo_table, cfo_row, prior_cfo_col,
                          prior, "NetCashProvidedByUsedInOperatingActivities", scale),
    }
    def days(p):
        return (date.fromisoformat(p["end"]) - date.fromisoformat(p["start"])).days + 1
    with localcontext() as ctx:
        ctx.prec = 28
        ctx.rounding = "ROUND_HALF_EVEN"
        a, b, x, y = (Decimal(facts[key]["value"]) for key in
                      ["prior_revenue", "current_revenue", "prior_cfo", "current_cfo"])
        if min(a, x) <= 0:
            raise ValueError("本批普通增速拒绝非正基数")
        revenue, cfo = (b-a)/a, (y-x)/x
        difference = revenue-cfo
    if abs(days(current)-days(prior)) > 1 or difference >= 0:
        raise ValueError("本批只准备期间合格且现金流增速更快的反向候选")
    tables = {t.ordinal: t for t in parsed[0]}
    return {
        "display_id": display, "case_id": f"supplement:{spec['source_id']}:R06:{current['end']}",
        "source_id": spec["source_id"], "source_url": spec["source_url"],
        "source_sha256": spec["source_sha256"], "rule_code": "R06", "period": current,
        "prior_period": prior, "current_days": days(current), "prior_days": days(prior),
        "day_count_difference": abs(days(current)-days(prior)), "facts": facts,
        "decimal_policy": {"precision": 28, "rounding": "ROUND_HALF_EVEN"},
        "revenue_growth": str(revenue), "cfo_growth": str(cfo),
        "growth_difference": str(difference), "preparation_actor": "codex",
        "event_dependency_key": f"entity:{spec['entity_key']}:R06:{current['start']}:{current['end']}",
        "source_family_dependency": spec["family"],
        "comparison_period_dependency": [prior, current],
        "source_context": [fragment(blocks, n) for n in context_orders],
        "statement_tables": [{"ordinal": n, "grid": tables[n].grid}
                             for n in [revenue_table, cfo_table]],
        "preparation_observation": "现金流增速高于收入增速；是否构成当前单向R06的无需提醒案例由独立人员判断。其他经营风险不由该算式排除。",
        "review_actor": None, "rule_gold_label": None, "is_gold": False,
        "runtime_input_admitted": False,
    }


def make_outputs():
    consumed = load(BASE + "batches/r11-positive-audits-v1/dataset-with-audits.json")["documents"]
    allowed = {d["file_sha256"] for d in consumed if d["split"] == "dev" and d["content_exposed"]}
    specs = {s["source_id"]: s for s in load(BASE + "batches/r08-retailer-incidents-v1/sources.json")}
    specs.update({s["source_id"]: s for s in load(BASE + "batches/r12-negative-scope-v1/sources.json")})
    selected = [specs[key] for key in ["dg-2024", "kss-2021", "adbe-2022"]]
    parsed, blocks = {}, {}
    for spec in selected:
        if spec["source_sha256"] not in allowed:
            raise PermissionError("只接受已登记曝光开发原件；在正文读取前拒绝")
        path = (ROOT / spec["local_path"]).resolve(strict=True)
        if not path.is_relative_to((ROOT / "backend/var").resolve()):
            raise PermissionError("原件不在登记缓存")
        raw = read(spec["local_path"])
        if sha(raw) != spec["source_sha256"]:
            raise ValueError("原件摘要漂移")
        key = spec["source_id"]
        parsed[key] = parsed_tables(raw)
        blocks[key] = html_blocks(raw.decode("utf-8"))
    cases = [
        grow(specs["dg-2024"], parsed["dg-2024"], blocks["dg-2024"], "Q1",
             period("2024-02-03", "2025-01-31"), period("2023-02-04", "2024-02-02"),
             (3, 2, 6, 5), (44, 4, 47, 18), 3, (638, 639)),
        grow(specs["kss-2021"], parsed["kss-2021"], blocks["kss-2021"], "Q2",
             period("2021-01-31", "2022-01-29"), period("2020-02-02", "2021-01-30"),
             (1, 1, 2, 2), (31, 4, 33, 20), 6, (414, 415, 416, 417)),
        grow(specs["kss-2021"], parsed["kss-2021"], blocks["kss-2021"], "Q3",
             period("2020-02-02", "2021-01-30"), period("2019-02-03", "2020-02-01"),
             (2, 2, 3, 3), (31, 4, 33, 20), 6, (414, 415, 416, 417)),
    ]
    old_policy = load(BASE + "batches/r12-negative-scope-v1/cases.json")
    for display, old_display in [("Q4", "O1"), ("Q5", "O2")]:
        old = next(c for c in old_policy if c["display_id"] == old_display)
        source_blocks = blocks[old["source_id"]]
        for section in old["sections"]:
            for bound in section["blocks"] + [section["following_block"]]:
                if fragment(source_blocks, bound["block_ordinal"]) != bound:
                    raise ValueError("完整政策范围/边界与真实原件不符")
        for bound in [old["anchor"], *old["additional_evidence"]]:
            if fragment(source_blocks, bound["block_ordinal"]) != bound:
                raise ValueError("关键原文与原件不符")
        cases.append({**old, "display_id": display, "parent_display_id": old_display,
                      "rule_code": "R12", "rule_gold_label": None, "review_actor": None,
                      "source_family_dependency": specs[old["source_id"]]["family"],
                      "applicable_timing_policy": "current_and_announced_future",
                      "limitation": "原句不等于整年报负例；仍需独立核对其他附注、已宣布未来变更及重大性。"})
    # 明确排除已有本人意见和已采纳助手复核；不换编号重新索要同一案例。
    reviewed = set()
    for path in sorted((ROOT / BASE / "reviews").rglob("review.json")):
        rel = path.relative_to(ROOT).as_posix()
        data = load(rel)
        for row in data if isinstance(data, list) else [data]:
            if "case_id" in row:
                reviewed.add(row["case_id"])
    if reviewed & {c["case_id"] for c in cases}:
        raise ValueError("不得将已有意见案例重新加入复核待办")
    assert len({c["case_id"] for c in cases}) == 5
    assert len({c["event_dependency_key"] for c in cases}) == 5
    # Q2/Q3 共用原件和相邻比较期，绝不能据五项案例声称五个独立来源。
    dependencies = {"shared_source_groups": {"kss-2021": ["Q2", "Q3", "Q5"]},
                    "shared_comparison_periods": [["Q2", "Q3"]],
                    "independent_sources": 3, "unseen_eligible": False}
    gold = load(BASE + "reviews/supplemental/round-001/combined-development-gold.json")
    read("docs/adr/0058-p5-policy-change-timing.md")
    read("docs/implementation/2026-10-23-p2-p5-completion-plan.md")
    read("scripts/p5_prepare_turnover_review.py")
    for name in ["layout.py", "html_tables.py", "inline_xbrl.py", "normalize.py"]:
        read("backend/app/ingest/" + name)
    read(OUT.relative_to(ROOT).as_posix() + "/prepare.py")
    summary = {"date_local": "2026-10-23", "cases": len(cases), "rules": {"R06": 3, "R12": 2},
               "source_files_replayed": 3, "new_source_files": 0, "new_review_packets": 1,
               "existing_reviews_reasked": 0, "new_independent_gold": 0,
               "current_independent_gold": len(gold), "dependencies": dependencies,
               "model_sends": 0, "database_connections": 0, "runtime_inputs_modified": 0,
               "unseen_contents_read": 0, "review_status": "pending_independent_review"}
    template = [{"display_id": c["display_id"], "case_id": c["case_id"],
                 "source_sha256": c["source_sha256"], "review_actor": None,
                 "source_consistency": None, "period_scope_consistency": None,
                 "rule_notice_judgment": None, "reason": None, "rule_gold_label": None} for c in cases]
    rows = []
    for c in cases[:3]:
        f = c["facts"]
        amounts = " | ".join(f[k]["value"] for k in ["prior_revenue", "current_revenue", "prior_cfo", "current_cfo"])
        rows.append(f"| {c['display_id']} | {c['source_id']} / {c['period']['end']} | {amounts} | "
                    f"{Decimal(c['revenue_growth'])*100:.2f}% | {Decimal(c['cfo_growth'])*100:.2f}% | "
                    f"{Decimal(c['growth_difference'])*100:.2f} |")
    markdown = """# D2 首批五项独立复核材料

状态：待独立判断，未新增 gold。Q1～Q3 为新整理的 R06 案例；Q4/Q5 为尚无独立意见的
O1/O2 后继展示，适用 ADR-0058 的“当期及已宣布未来重大变更”政策。已有 G/H/I/J/K/P
本人意见或已采纳助手核对均不重新提问。完整源格、原文及期间见 cases.json，浏览入口 review.html。

## Q1～Q3：仅判断当前单向 R06 的提醒价值

差距 = 收入增速 − 经营现金流增速，单位百分点，保留正负号。
Q1 金额单位千美元；Q2/Q3 单位百万美元，全部为合并口径；不跨单位直接相加。

| 编号 | 原件/本期末 | 上期收入 | 本期收入 | 上期CFO | 本期CFO | 收入增长 | CFO增长 | 差距 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
""" + "\n".join(rows) + "\n\n"
    for c in cases[:3]:
        p, q = c["prior_period"], c["period"]
        markdown += (f"- {c['display_id']}：上期 {p['start']}～{p['end']}（{c['prior_days']}天）；"
                     f"本期 {q['start']}～{q['end']}（{c['current_days']}天），差{c['day_count_difference']}天。\n")
    markdown += """
Q2 的现金流说明包含所得税退税等影响，Q3 为疫情年度比较；算式方向不证明现金质量或其他
风险都无问题，不能从现金流增长更快直接替本人写负标签。请分别判断原文/期间是否一致，
以及是否值得以“收入增长明显快于经营现金流增长”的 R06 提醒；若仅值得作其他提醒，明确说明。
Q2/Q3 共用原件及相邻比较期，Q5 也同源；保持来源家族依赖，不声称五份独立来源。

## Q4/Q5：当期及已宣布未来重大变更

- Q4：Adobe FY2022，期间 2021-12-04～2022-12-02。准则说明无重要或潜在重要新指引；
  广告费用重分类另有无损益影响说明。完整关键政策及 Note 1 已核对，其他附注仍需独立复核。
- Q5：Kohl’s FY2021，期间 2021-01-31～2022-01-29。所得税简化准则采用明确无重大影响；
  Sephora 新业务会计处理另保留，不自动当成重大政策改变。不能用该税务原句概括整份年报。

两项都是待判断的负例草案，重大性未知或其他附注未核清时可以答证据不足；
尚无完整性依据时只认可原句，不会自动生成整期 R12 负标签。

## 回复格式与边界

逐项回复 Q1～Q5：①原文/数字一致、不一致或未核；②期间/口径可比、不可比或未核；
③当前规则值得提醒、无需提醒或证据不足；④理由及实际核对范围。
Q4/Q5 请特别说明是否核过其他附注及已宣布未来重大变更；只核原句时保持整体标签未决。
无需强行统一结论，review-template.json 的本人/标签字段均为空，不代写意见。

原件链接和完整定位在 cases.json/review.html。原始意见将在独立后继目录转录，
不会修改本展示快照、自动准入运行输入、配置阈值、授权付费或启用生产。

复跑：仓库根 `backend/.venv/Scripts/python.exe docs/evaluation/p5/development-followup-20261023/d2-contrast-v1/prepare.py --check`。
"""
    cards = []
    for c in cases:
        body = f"<h2>{c['display_id']} · {c['rule_code']} · {escape(c['source_id'])}</h2>"
        body += f"<p><a href='{escape(c['source_url'], quote=True)}' target='_blank' rel='noreferrer'>发行人 SEC 原年报</a> · SHA-256 <code>{c['source_sha256']}</code></p>"
        if c["rule_code"] == "R06":
            body += "<p>完整期间、四个金额和精确算式见下；金额单位：" + ("千美元" if c["facts"]["current_cfo"]["scale"] == 1000 else "百万美元") + "。</p>"
            p, q = c["prior_period"], c["period"]
            body += (f"<p>上期：{p['start']}～{p['end']}（{c['prior_days']}天）<br>"
                     f"本期：{q['start']}～{q['end']}（{c['current_days']}天）</p>"
                     f"<p><strong>收入增长 {Decimal(c['revenue_growth'])*100:.2f}% · "
                     f"经营现金流增长 {Decimal(c['cfo_growth'])*100:.2f}% · "
                     f"差距 {Decimal(c['growth_difference'])*100:.2f} 个百分点</strong></p>")
            body += "<table><tr><th>金额</th><th>数值</th><th>表/行/列（零起）</th></tr>"
            labels = {"current_revenue": "本期收入", "prior_revenue": "上期收入",
                      "current_cfo": "本期经营现金流", "prior_cfo": "上期经营现金流"}
            for k, f in c["facts"].items():
                body += f"<tr><td>{labels[k]}</td><td>{Decimal(f['value']):,}</td><td>{f['table_ordinal']}/{f['row']}/{f['col']}</td></tr>"
            body += "</table>"
            for part in c["source_context"]:
                body += f"<p><small>块{part['block_ordinal']} · {escape(part['source_anchor'])}</small><br>{escape(part['text'])}</p>"
            for t in c["statement_tables"]:
                body += f"<details><summary>完整原表 {t['ordinal']}</summary><table>"
                for row in t["grid"]:
                    body += "<tr>" + "".join(f"<td>{escape(v or '')}</td>" for v in row) + "</tr>"
                body += "</table></details>"
        else:
            body += f"<p>{escape(c['reason'])}</p><blockquote>{escape(c['anchor']['text'])}</blockquote>"
            body += f"<p>{escape(c['limitation'])}</p>"
            for s in c["sections"]:
                body += f"<details><summary>完整 {s['kind']} · 块{s['start']}～{s['end_exclusive']-1}</summary>"
                for p in s["blocks"]:
                    body += f"<p><small>块{p['block_ordinal']} · {escape(p['source_anchor'])}</small><br>{escape(p['text'])}</p>"
                body += "<p>下一节边界：" + escape(s["following_block"]["text"]) + "</p></details>"
            body += "<h3>另需核对的上下文</h3>" + "".join(f"<p>{escape(p['text'])}</p>" for p in c["additional_evidence"])
        cards.append("<section>" + body + "</section>")
    page = """<!doctype html><html lang='zh-CN'><meta charset='utf-8'><title>P5 D2 五项独立复核</title>
<style>body{max-width:1080px;margin:35px auto;padding:0 24px;font:16px/1.7 system-ui;background:#fafafa;color:#172334}section{background:white;padding:24px;margin:24px 0;border:1px solid #ddd;border-radius:10px}table{border-collapse:collapse;display:block;overflow:auto}td,th{border:1px solid #ddd;padding:6px 10px;white-space:nowrap}pre{white-space:pre-wrap}small,code{overflow-wrap:anywhere}small{color:#586779}details{margin:15px 0}blockquote{border-left:4px solid #789;padding-left:15px}h1,h2{line-height:1.3}</style>
<h1>P5 D2：五项独立复核</h1><p>待本人判断 · 未新增参考标签 · 三份已曝光原件 · 零模型调用</p>
<p>请逐项回复 Q1～Q5：原文/数字是否一致；期间/口径是否可比；当前规则值得提醒、无需提醒或证据不足；理由及实际核对范围。R12 仅认可摘句不能自动推成整年报负例，须核对其他附注及已宣布未来重大变更。</p>
<p>Q2/Q3 共用原件与相邻比较期，Q5 也同源。已有本人或已采纳助手意见不重新提问。本页未预填本人标签，不含自动批准或提交操作。</p>
""" + "".join(cards) + "</html>\n"
    return {"cases.json": jb(cases), "sources.json": jb(selected), "summary.json": jb(summary),
            "review-template.json": jb(template), "README.md": markdown.encode("utf-8"),
            "review.html": page.encode("utf-8"), "input-manifest.json": jb({"files": sorted(INPUTS.values(), key=lambda r: r["path"])})}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, raw in make_outputs().items():
        if args.check:
            if (OUT / name).read_bytes() != raw:
                raise ValueError("封存展示或来源不一致：" + name)
        else:
            target = OUT / name
            if target.exists() and target.read_bytes() != raw:
                raise ValueError("不覆盖已有不同快照：" + name)
            target.write_bytes(raw)
    print("D2五项复核材料核对通过：R06三项/R12两项、三份原件，新独立标签0、模型发送0。")
