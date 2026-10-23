"""重放应收分项、商誉及库存原文，准备七项开发复核；不改运行输入或规则。"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
from decimal import Decimal, localcontext
from html import escape
import hashlib
import json
from pathlib import Path
import re
import socket
import sys
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[5]
OUT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]


def deny_network(*args, **kwargs):
    raise RuntimeError("七项候选重放禁止网络连接")


socket.socket.connect = deny_network
socket.create_connection = deny_network

from app.diligence.datasets import DatasetManifest
from app.ingest.layout import html_blocks
from app.ingest.normalize import parse_number
from scripts import p5_expand_turnover_history as history
from scripts import p5_prepare_inventory_incident as target
from scripts import p5_prepare_retailer_incidents as retail
from scripts.p3_public_corpus import inventory, verified_bytes
from scripts.p5_prepare_turnover_review import parsed_tables, source_cell

BASE = "docs/evaluation/p5/development-expansion-v3/"
READS = {}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def jb(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def read(path):
    raw = (ROOT / path).read_bytes()
    READS[path] = {"path": path, "bytes": len(raw), "sha256": sha(raw)}
    return raw


def load(path):
    return json.loads(read(path))


def fragment(blocks, n, source):
    b = blocks[n]
    return {"source_id": source["source_id"], "source_sha256": source["source_sha256"],
            "block_ordinal": n, "text": b.text, "text_sha256": sha(b.text.encode()),
            "source_anchor": b.source_anchor}


def duration(start, end):
    return {"kind": "duration", "start": start, "end": end}


def make():
    dataset = load(BASE + "batches/r11-positive-audits-v1/dataset-with-audits.json")
    old_hashes = {d["file_sha256"] for d in dataset["documents"]}
    public, plan = inventory()
    protected = {d.entity_key for d in plan.roster.documents
                 if plan.index()[d.document_id].split == "holdout"}
    tsla = next(s for s in public if s.document.document_id == "tsla-2024")
    if tsla.document.entity_key in protected or tsla.document.split != "train" or tsla.document.exposure != "seen":
        raise PermissionError("在正文读取前核对Tesla的已曝光P3 Train与保护主体边界")
    registry = {}
    parsed = {}
    blocks = {}
    raw_sources = {}

    def accept(spec, raw):
        if spec["entity_key"] in protected or sha(raw) != spec["source_sha256"]:
            raise ValueError("受保护主体或原件摘要不符")
        key = spec["source_id"]
        registry[key] = spec
        raw_sources[key] = raw
        parsed[key] = parsed_tables(raw)
        blocks[key] = html_blocks(raw.decode("utf-8"))

    tspec = {"source_id": "tsla-2024", "entity_key": tsla.document.entity_key,
             "source_sha256": tsla.document.source_sha256, "source_url": tsla.document.source_url,
             "family": tsla.document.family_id, "local_path": tsla.path.relative_to(ROOT).as_posix(),
             "p3_original_split": "train", "p3_original_exposure": "seen"}
    raw = read(tspec["local_path"])
    if raw != verified_bytes(tsla):
        raise ValueError("公开缓存与已登记原件不一致")
    accept(tspec, raw)
    if tspec["source_sha256"] in old_hashes:
        raise ValueError("本后继应仅新增一个P5已消费原件登记")
    dataset["documents"].append({
        "doc_id": str(uuid5(NAMESPACE_URL, tspec["source_url"] + "#sha256=" + tspec["source_sha256"])),
        "file_sha256": tspec["source_sha256"], "family": tspec["family"], "split": "dev",
        "roles": ["annotation"], "content_exposed": True, "public_source_url": tspec["source_url"],
        "license_basis": "既有SEC公开年报缓存，仅开发标注；不声明额外再分发许可。",
        "dependency_keys": [tspec["family"], "entity:1318605:development-consumed"]})
    DatasetManifest.model_validate(dataset)

    specs = {}
    for name in ["r07-r08-turnover-v1", "r07-r08-history-v1", "r08-inventory-incident-v1", "r08-retailer-incidents-v1"]:
        for spec in load(BASE + "batches/" + name + "/sources.json"):
            specs[spec["source_id"]] = spec
    amzn = next(s for s in public if s.document.document_id == "amzn-2025")
    specs["amzn-2025"] = {"source_id": "amzn-2025", "entity_key": amzn.document.entity_key,
                          "source_sha256": amzn.document.source_sha256, "source_url": amzn.document.source_url,
                          "family": amzn.document.family_id, "local_path": amzn.path.relative_to(ROOT).as_posix()}
    wanted = ["amzn-2025", "amzn-2024", "amzn-2023", "amzn-2022",
              "tgt-2022", "tgt-2021", "kss-2022", "kss-2021"]
    for key in wanted:
        spec = specs[key]
        if spec["source_sha256"] not in old_hashes or spec["entity_key"] in protected:
            raise PermissionError("读取正文前拒绝未登记曝光或受保护来源")
        accept(spec, read(spec["local_path"]))

    cases = []
    tmap = {t.ordinal: t for t in parsed["tsla-2024"][0]}
    assert tmap[25].grid[1][54] == "TotalEquity"
    for label, end, grow, gcol, ecol in [("S1", "2024-12-31", 27, 3, 3), ("S2", "2023-12-31", 18, 9, 9)]:
        p = {"kind": "point_in_time", "start": None, "end": end}
        goodwill = source_cell(parsed["tsla-2024"], tspec["source_sha256"], tmap[22], 16, gcol, p, "Goodwill")
        equity = source_cell(parsed["tsla-2024"], tspec["source_sha256"], tmap[25], grow, 55, p,
                             "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest")
        parent = source_cell(parsed["tsla-2024"], tspec["source_sha256"], tmap[22], 40, ecol, p, "StockholdersEquity")
        minority_code = tmap[22].cell_concepts[(41, ecol)]
        minority = source_cell(parsed["tsla-2024"], tspec["source_sha256"], tmap[22], 41, ecol, p, minority_code)
        if Decimal(equity["value"]) != Decimal(parent["value"]) + Decimal(minority["value"]):
            raise ValueError("Total Equity与归母/少数权益勾稽不符")
        with localcontext() as ctx:
            ctx.prec = 28
            ratio = Decimal(goodwill["value"]) / Decimal(equity["value"])
        cases.append({"display_id": label, "case_id": f"supplement:tsla-2024:R09:{end}",
                      "rule_code": "R09", "source_id": "tsla-2024", "source_url": tspec["source_url"],
                      "source_sha256": tspec["source_sha256"], "period": p,
                      "source_cells": {"goodwill": goodwill, "total_equity": equity,
                                       "parent_equity": parent, "noncontrolling_equity": minority},
                      "goodwill_equity_ratio": str(ratio),
                      "equity_basis": "合并Total Equity，含非控股权益，不含可赎回非控股权益；不以归母权益替代。",
                      "source_context": [fragment(blocks["tsla-2024"], 827, tspec)],
                      "event_dependency_key": f"entity:1318605:R09:{end}",
                      "family_dependency": tspec["family"], "review_actor": None, "rule_gold_label": None,
                      "runtime_input_admitted": False})

    # 两个已准备但没有本人独立风险标签的库存候选，重新重放原算式，不改父快照。
    target_payloads = target.build_payloads()
    if target_payloads["case.json"] != read(BASE + "batches/r08-inventory-incident-v1/case.json"):
        raise ValueError("Target旧候选重放不一致")
    tgt = json.loads(target_payloads["case.json"])
    selection = next(s for s in retail.SELECTION if s["current"] == "kss-2022")
    pool = [(registry[k], parsed[k]) for k in ["kss-2022", "kss-2021"]]
    kss = retail.prepare_case(selection, pool, raw_sources["kss-2022"], "M2")
    kss["source_url"] = registry["kss-2022"]["source_url"]
    old_kss = next(c for c in load(BASE + "batches/r08-retailer-incidents-v1/cases.json") if c["display_id"] == "M2")
    if kss != old_kss:
        raise ValueError("Kohl's旧候选重放不一致")
    for display, old, orders in [("S3", tgt, [251, 279]), ("S4", kss, [320, 317])]:
        spec = registry[old["source_id"]]
        cases.append({"display_id": display, "case_id": old["case_id"], "rule_code": "R08",
                      "source_id": old["source_id"], "source_url": old["source_url"],
                      "source_sha256": old["source_sha256"], "period": old["period"],
                      "prior_period": old["prior_period"], "source_cells": old["source_cells"],
                      "prior_turnover_days": old["prior_turnover_days"],
                      "current_turnover_days": old["current_turnover_days"], "days_increase": old["days_increase"],
                      "source_context": [fragment(blocks[old["source_id"]], n, spec) for n in orders],
                      "assistant_parent_case": old, "family_dependency": spec["family"],
                      "event_dependency_key": f"entity:{spec['entity_key']}:R08:{old['period']['start']}:{old['period']['end']}",
                      "review_actor": None, "rule_gold_label": None, "runtime_input_admitted": False})

    # 客户应收必须从明确的分项原句获得，绝不从混合总额减凑或改名。
    pattern = re.compile(r"As of December 31, (?P<y1>20\d{2}) and (?P<y2>20\d{2}), customer receivables, net, were \$\s*(?P<v1>\d+\.\d+) billion and \$\s*(?P<v2>\d+\.\d+) billion")
    balances = {}
    note_sources = []
    for key in ["amzn-2025", "amzn-2024", "amzn-2023", "amzn-2022"]:
        matches = [(n, pattern.search(b.text)) for n, b in enumerate(blocks[key]) if pattern.search(b.text)]
        if len(matches) != 1:
            raise ValueError("明确客户应收分项原句缺失或不唯一")
        n, match = matches[0]
        src = fragment(blocks[key], n, registry[key])
        note_sources.append(src)
        for suffix in ["1", "2"]:
            year, raw_value = match["y" + suffix], match["v" + suffix]
            point = year + "-12-31"
            span = match.span("v" + suffix)
            value = Decimal(raw_value) * Decimal(10**9)
            component = {"period": {"kind": "point_in_time", "start": None, "end": point},
                         "reported_value": raw_value, "reported_unit": "billion USD", "scale": 10**9,
                         "value_usd": str(value), "reported_decimal_places": 1,
                         "source": src, "number_start": span[0], "number_end": span[1],
                         "scope": "customer_receivables_net_only"}
            if src["text"][span[0]:span[1]] != raw_value:
                raise ValueError("金额字符区间不符")
            if point in balances and balances[point]["value_usd"] != component["value_usd"]:
                raise ValueError("跨年报客户应收余额存在重述/范围冲突")
            balances.setdefault(point, {**component, "corroborating_sources": []})
            if balances[point]["source"] != src:
                balances[point]["corroborating_sources"].append(component)
    inputs = load("docs/review/2026-10-18-p5-development-expansion/r12-admission-v1/amzn-2025/inputs.json")
    metric = inputs["policy"]["revenue_metric"]
    amount_fact = next(f for f in inputs["target"]["snapshot"]["facts"] if f["metric_code"] == metric)
    loc = amount_fact["source"]
    concept = next(t for t in parsed["amzn-2025"][0] if t.ordinal == loc["table_ordinal"]).cell_concepts[(loc["row"], loc["col"])]
    pool = [(registry[k], parsed[k]) for k in ["amzn-2025", "amzn-2024", "amzn-2023", "amzn-2022"]]
    for index, year in enumerate([2023, 2024, 2025], 5):
        current = history.income(pool, f"{year}-12-31", concept, f"{year}-01-01")
        prior = history.income(pool, f"{year-1}-12-31", concept, f"{year-1}-01-01")
        p, q = prior["period"], current["period"]
        prior_days = (date.fromisoformat(p["end"])-date.fromisoformat(p["start"])).days+1
        current_days = (date.fromisoformat(q["end"])-date.fromisoformat(q["start"])).days+1
        if abs(prior_days-current_days) > 1:
            raise ValueError("客户应收比较期间不符合既有一天容差")
        opening, shared, closing = [balances[f"{y}-12-31"] for y in [year-2, year-1, year]]
        with localcontext() as ctx:
            ctx.prec = 28
            before = ((Decimal(opening["value_usd"])+Decimal(shared["value_usd"]))/2) / (Decimal(prior["value"])*prior["scale"]) * prior_days
            after = ((Decimal(shared["value_usd"])+Decimal(closing["value_usd"]))/2) / (Decimal(current["value"])*current["scale"]) * current_days
            change = after-before
        cases.append({"display_id": f"S{index}", "case_id": f"dev:amzn-2025:R07:duration:{year}-12-31",
                      "rule_code": "R07", "source_id": "amzn-2025", "source_url": registry["amzn-2025"]["source_url"],
                      "source_sha256": registry["amzn-2025"]["source_sha256"],
                      "period": q, "prior_period": p, "actual_period_days": [prior_days, current_days],
                      "source_cells": {"prior_amount": prior, "current_amount": current},
                      "customer_receivables": {"prior_opening": opening, "shared_balance": shared, "current_closing": closing},
                      "prior_turnover_days": str(before), "current_turnover_days": str(after), "days_increase": str(change),
                      "source_context": note_sources,
                      "precision_limitation": "客户应收按原披露一位小数十亿美元计算；Decimal精度不增加原金额精度。",
                      "runtime_gap": "仅标注级来源补证。当前规则从表格快照选择指标，段落金额不自动进入；必须补合格事实/范围准入，不伪造表格源格或生产chunk身份。",
                      "event_dependency_key": f"entity:1018724:R07:{year}-01-01:{year}-12-31",
                      "family_dependency": "entity:1018724:customer-receivables-development",
                      "review_actor": None, "rule_gold_label": None, "runtime_input_admitted": False})
    # 只检查已有独立意见，助手算式核对不伪装为已独立风险判断。
    independent = set()
    for path in (ROOT / BASE / "reviews").rglob("review.json"):
        rows = load(path.relative_to(ROOT).as_posix())
        for row in rows if isinstance(rows, list) else [rows]:
            if row.get("review_actor") == "user" and row.get("case_id"):
                independent.add(row["case_id"])
    if independent & {c["case_id"] for c in cases}:
        raise ValueError("不得重新请求已有独立意见案例")
    assert len(cases) == len({c["case_id"] for c in cases}) == 7
    gold = load(BASE + "reviews/supplemental/round-001/combined-development-gold.json")
    assert len(gold) == 58
    assert len(dataset["documents"]) == 42 and len({d["family"] for d in dataset["documents"]}) == 39
    for script in ["p3_public_corpus.py", "p5_prepare_inventory_incident.py", "p5_prepare_retailer_incidents.py",
                   "p5_expand_turnover_history.py", "p5_prepare_turnover_review.py"]:
        read("scripts/" + script)
    for script in ["layout.py", "html_tables.py", "inline_xbrl.py", "normalize.py"]:
        read("backend/app/ingest/" + script)
    read("docs/evaluation/p3/public-source-completion-v1/completion-manifest.json")
    read("backend/app/diligence/datasets.py")
    read("docs/implementation/2026-10-23-p2-p5-completion-plan.md")
    read(OUT.relative_to(ROOT).as_posix() + "/prepare.py")

    summary = {"date_local": "2026-10-23", "review_cases": len(cases), "rules": {"R09": 2, "R08": 2, "R07": 3},
               "existing_original_pool_cases_referenced": 3, "independent_gold_added": 0,
               "current_independent_gold": len(gold), "consumed_files": len(dataset["documents"]),
               "consumed_annual_files": sum(not d.get("derived_from") for d in dataset["documents"]),
               "consumed_report_families": len({d["family"] for d in dataset["documents"]}),
               "new_p5_consumed_files": 1, "new_original_downloads_succeeded": 0,
               "model_sends": 0, "runtime_inputs_modified": 0, "database_connections": 0,
               "unseen_contents_read": 0, "original_192_cases_modified": 0,
               "scope_note_components": len(balances), "runtime_turnover_gap_cases_still_open": 17}
    template = [{"display_id": c["display_id"], "case_id": c["case_id"], "source_sha256": c["source_sha256"],
                 "review_actor": None, "source_consistency": None, "period_scope_consistency": None,
                 "rule_notice_judgment": None, "reason": None, "rule_gold_label": None} for c in cases]
    text = "# 余额与口径补证：七项独立复核候选\n\n状态：待独立判断；未新增 Gold、阈值或运行输入。\n\n"
    text += "## S1/S2：商誉相对合并权益\n\n金额为百万美元，分母含非控股权益，以权益表 Total Equity 为准，并与资产负债表的归母权益加非控股权益勾稽。\n\n| 编号 | 时点 | 商誉 | 合并权益 | 商誉/权益 |\n| --- | --- | ---: | ---: | ---: |\n"
    for c in cases[:2]:
        f = c["source_cells"]
        text += f"| {c['display_id']} | {c['period']['end']} | {f['goodwill']['value']} | {f['total_equity']['value']} | {Decimal(c['goodwill_equity_ratio'])*100:.4f}% |\n"
    text += "\nTesla 原件原属已曝光 P3 Train，本轮仅登记 P5 开发标注，不变更 P3 split，也不作为任何未见来源。两时点同源依赖保留；无减值披露不直接证明无需提醒。\n\n## S3～S7：库存/纯客户应收周转\n\n| 编号 | 来源/规则 | 上期天数 | 本期天数 | 变化 |\n| --- | --- | ---: | ---: | ---: |\n"
    for c in cases[2:]:
        text += f"| {c['display_id']} | {c['source_id']} / {c['rule_code']} / {c['period']['end']} | {Decimal(c['prior_turnover_days']):.4f} | {Decimal(c['current_turnover_days']):.4f} | {Decimal(c['days_increase']):+.4f} |\n"
    text += """

S3/S4 已有助手核算和库存处置披露，没有本人独立风险标签。本轮回放旧原件/算式并保存完整相关原文，
请判断库存天数增加及其报告提醒价值。Target 与 Kohl’s 成本口径不同，不混合选择统一阈值。

S5～S7 使用附注明确的 customer receivables, net：2021～2025 年末分别为 20.2、26.6、34.1、34.3、40.4 十亿美元。
跨年报重叠数值一致；没有混入供应商、卖家、其他应收和预付款，也没有用混合总额减凑。
金额仅到 0.1 十亿美元，显示的小数天数不代表原始金额有同样精度；算式没有证明收款恶化成因或重大性。
三项关联原192池同一案例，不新增三个独立案例；相邻期间共用余额与同一主体依赖。
这只是标注级补证，未将段落金额伪造为已准入表格事实，原17项运行缺口仍开放。

## 本人判断范围

S1/S2：原文金额及合并权益口径是否一致；这个商誉比例是否高到值得以 R09 提醒，或证据不足。
S3/S4：原文/期间/成本口径是否一致；库存周转天数增加是否值得以 R08 提醒，或证据不足。
S5～S7：客户应收分项、完整期间及精度是否可用于本次开发比较；天数变化是否值得以 R07 提醒，或证据不足。
“值得其他提醒”单列，不能投射成方向相反的当前规则正例；无需统一作答，不预填本人标签。

完整原文、源格及字符定位见 cases.json；review.html 提供浏览入口。来源消费清单为后继快照，旧192池、旧标签/报告保持不变。

复跑：仓库根 `backend/.venv/Scripts/python.exe docs/evaluation/p5/development-followup-20261023/balance-scope-v1/prepare.py --check`。
"""
    cards = []
    for c in cases:
        body = f"<section><h2>{c['display_id']} · {c['rule_code']} · {escape(c['source_id'])}</h2>"
        body += f"<p><a href='{escape(c['source_url'], quote=True)}' target='_blank' rel='noreferrer'>SEC 原年报</a> · 报告时点 {c['period']['end']}</p>"
        if c["rule_code"] == "R09":
            f = c["source_cells"]
            body += f"<p>商誉 {f['goodwill']['value']} 百万美元 ÷ 合并权益 {f['total_equity']['value']} 百万美元 = <strong>{Decimal(c['goodwill_equity_ratio'])*100:.4f}%</strong></p>"
            body += f"<p>{escape(c['equity_basis'])} 合并权益由 {f['parent_equity']['value']} + {f['noncontrolling_equity']['value']} 勾稽；此为金额比例，不直接证明是否发生减值。</p>"
        else:
            p, q = c["prior_period"], c["period"]
            body += f"<p>上期 {p['start']}～{p['end']}；本期 {q['start']}～{q['end']}</p>"
            body += f"<p>上期 <strong>{Decimal(c['prior_turnover_days']):.4f}</strong> 天 → 本期 <strong>{Decimal(c['current_turnover_days']):.4f}</strong> 天，变化 <strong>{Decimal(c['days_increase']):+.4f}</strong> 天</p>"
            body += "<p>算式：两端余额平均数 ÷ 对应年度收入（R07）或成本（R08）× 该年度实际天数。</p>"
            body += "<table><tr><th>算式输入</th><th>期间末</th><th>百万美元</th></tr>"
            names = {"prior_opening": "上期期初库存", "shared_balance": "上期期末/本期期初库存",
                     "current_closing": "本期期末库存", "prior_amount": "上期收入" if c["rule_code"] == "R07" else "上期成本",
                     "current_amount": "本期收入" if c["rule_code"] == "R07" else "本期成本"}
            for key, value in c["source_cells"].items():
                amount = Decimal(value["value"]) if value.get("value_unit") == "USD" else Decimal(value["value"]) * value["scale"]
                body += f"<tr><td>{names[key]}</td><td>{value['period']['end']}</td><td>{amount/Decimal(10**6):,}</td></tr>"
            body += "</table>"
            if c["rule_code"] == "R07":
                body += "<p>只用客户应收；披露精度为0.1十亿美元。未混入供应商/卖家应收及预付款；不因天数增加就认定收款恶化。段落金额尚未准入运行表格事实。</p>"
                body += "<table><tr><th>余额</th><th>日期</th><th>十亿美元</th></tr>"
                for k, title in [("prior_opening", "上期期初"), ("shared_balance", "上期期末/本期期初"), ("current_closing", "本期期末")]:
                    v = c["customer_receivables"][k]
                    body += f"<tr><td>{title}</td><td>{v['period']['end']}</td><td>{v['reported_value']}</td></tr>"
                body += "</table>"
        for f in c["source_context"]:
            body += f"<p><small>块{f['block_ordinal']} · {escape(f['source_anchor'] or '')}</small><br>{escape(f['text'])}</p>"
        body += "<details><summary>原格、完整算式及来源摘要</summary><pre>" + escape(json.dumps(c, ensure_ascii=False, indent=2)) + "</pre></details></section>"
        cards.append(body)
    html = """<!doctype html><html lang='zh-CN'><meta charset='utf-8'><title>P5 余额与口径七项复核</title>
<style>body{max-width:1050px;margin:35px auto;padding:0 24px;font:16px/1.7 system-ui;background:#fafafa;color:#172334}section{background:#fff;padding:24px;margin:24px 0;border:1px solid #ddd;border-radius:9px}small,code{overflow-wrap:anywhere}pre{white-space:pre-wrap;overflow-wrap:anywhere}small{color:#586779}td,th{padding:6px 16px;border:1px solid #ddd}table{border-collapse:collapse}h1,h2{line-height:1.3}</style>
<h1>余额与口径补证：七项复核候选</h1><p>请逐项判断原文、期间/口径，以及是否值得按本项规则提醒；也可答无需提醒或证据不足，附简短理由。未预填本人标签。</p>
<p>S1/S2 看商誉是否偏高；S3/S4 看库存天数增加及披露；S5～S7 看纯客户应收的天数变化。其他提醒与当前规则分开。相邻期间和同源依赖保留；当前材料不启用阈值、付费或生产。</p>
""" + "".join(cards) + "</html>\n"
    gate = {"date_local": "2026-10-23", "protected_subject_overlap": False,
            "new_p5_source": tspec, "p3_split_modified": False,
            "source_reused_from_existing_cache": True, "p5_holdout_eligible": False,
            "public_download_attempt": {"http_status": 403, "official_sec_url": tspec["source_url"],
                                        "treated_as_source": False, "successful_new_downloads": 0},
            "web_exposure": {"query": "site.sec.gov/Archives/edgar/data/1318605 tsla-20241231 goodwill 2024 2023 10-k",
                             "searched_entity_key": "1318605", "searched_entity_name": "Tesla",
                             "result_scope": "Tesla年报、索引/修订及关联元数据摘要；非官方结果不作为资格证明。主体及全部家族不得充P5未见。",
                             "opened_primary_url": tspec["source_url"], "unseen_filing_contents_opened": 0}}
    return {"cases.json": jb(cases), "review-template.json": jb(template), "sources.json": jb(list(registry.values())),
            "dataset-with-scope.json": jb(dataset), "customer-receivables.json": jb({"balances": balances}),
            "exposure-gate.json": jb(gate), "summary.json": jb(summary), "README.md": text.encode("utf-8"),
            "review.html": html.encode("utf-8"), "input-manifest.json": jb({"files": sorted(READS.values(), key=lambda r: r["path"])})}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, raw in make().items():
        path = OUT / name
        if args.check:
            if path.read_bytes() != raw:
                raise ValueError("封存结果与来源不符：" + name)
        else:
            if path.exists() and path.read_bytes() != raw:
                raise ValueError("不覆盖不同历史快照：" + name)
            path.write_bytes(raw)
    print("七项候选重放通过：R09两项/R08两项/R07三项；P5消费42文件39家族，新增Gold0，模型0。")
