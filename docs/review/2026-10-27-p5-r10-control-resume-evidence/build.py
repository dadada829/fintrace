"""固定原件的控制上下文及可得性分量；不自动产生经济集团或画像收据。"""

# ruff: noqa: E402, T201
import copy
import gzip
import hashlib
import importlib.util
import json
import sys
from datetime import date
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
PRIVATE = ROOT / "backend/var/p5-r10-control-resume-20261027"
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
from app.ingest.html_tables import TableCollector


def load(path):
    return json.loads(path.read_bytes())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def old_module():
    spec = importlib.util.spec_from_file_location(
        "fixed_proxy_source_helper",
        ROOT / "docs/review/2026-10-26-p5-r10-proxy-source-evidence/collect.py",
    )
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def sources():
    helper = old_module()
    helper.guard()
    records = load(BASE / "acquisition.json")
    if len(records) != 4 or {r["ticker"] for r in records} != set(helper.ROSTER):
        raise ValueError("不是固定四案")
    metadata = load(helper.PREP / "filing-metadata.json")
    result = {}
    for record in records:
        ticker = record["ticker"]
        body = gzip.decompress((BASE / f"{ticker.lower()}-def14a.htm.gz").read_bytes())
        expected = metadata[ticker]["proxy_candidates"][0]
        if (
            not record["complete_original"]
            or record["status"] != 200
            or sha(body) != record["sha256"]
        ):
            raise ValueError("代理原件摘要或完整性变化")
        if (
            record["url"] != helper.checked_url(ticker, expected)
            or record["accession"] != expected["accession"]
            or record["filing_date"] != expected["filing_date"]
        ):
            raise ValueError("申报版本／日期变化")
        if date.fromisoformat(record["filing_date"]) > date(2026, 10, 18):
            raise ValueError("代理晚于固定信息截止日")
        if not body.rstrip().lower().endswith(b"</html>"):
            raise ValueError("代理正文未完整闭合")
        text = helper.document_text(body)
        if sha(text.encode()) != record["text_sha256"]:
            raise ValueError("规范化文本变化")
        collector = TableCollector()
        decoded, warnings = helper._decode_html(body)
        if warnings:
            raise ValueError("原件解码降级")
        collector.feed(decoded)
        collector.close()
        result[ticker] = {
            "receipt": record,
            "text": text,
            "tables": {t.ordinal: t for t in collector.tables},
        }
    return result


def witness(source, anchor, *, after=0):
    text = source["text"]
    start = text.find(anchor, after)
    if start < 0:
        raise ValueError("原文锚点缺失：" + anchor)
    return {
        "start": start,
        "end": start + len(anchor),
        "anchor_sha256": sha(anchor.encode()),
        "context_sha256": sha(text[max(0, start - 100) : start + len(anchor) + 250].encode()),
        "normalization": "HTMLParser_visible_whitespace_v1",
    }


def table_row(source, ordinal, label, required):
    table = source["tables"][ordinal]
    rows = [(i, row) for i, row in enumerate(table.rows) if label in (row[0] or "")]
    if len(rows) != 1 or not set(required) <= set(rows[0][1]):
        raise ValueError("持股表行／列未对齐")
    index, row = rows[0]
    return {
        "table_ordinal": ordinal,
        "row_index": index,
        "cells": row,
        "row_sha256": sha(json.dumps(row, ensure_ascii=False).encode()),
    }


def build():
    src = sources()
    dates = {
        "OKTA": ("2026-04-01", "2026-04-22"),
        "CRWD": ("2026-04-03", "2026-04-24"),
        "S": ("2026-04-30", "2026-04-30"),
        "RBRK": ("2026-03-31", "2026-04-07"),
    }
    rows = {
        "OKTA": [
            table_row(src["OKTA"], 189, "Todd McKinnon", ["368,707", "6,512,134", "26.7%"]),
            table_row(src["OKTA"], 189, "J. Frederic", ["1,089,931", "4.6%"]),
        ],
        "CRWD": [
            table_row(src["CRWD"], 65, "George Kurtz", ["2,384,082"]),
            table_row(src["CRWD"], 65, "All executive", ["4,262,065", "1.67%"]),
        ],
        "S": [
            table_row(src["S"], 28, "Tomer Weingarten", ["7,715,230", "29.18%"]),
            table_row(src["S"], 28, "Shares subject to voting proxy", ["4,243,987"]),
        ],
        "RBRK": [
            table_row(src["RBRK"], 43, "Bipul Sinha", ["14,068,144", "25.2"]),
            table_row(src["RBRK"], 43, "All executive", ["25,716,052", "53.7", "46.2"]),
        ],
    }
    plans = {
        "OKTA": [
            (
                "trustee_rights",
                "128,247",
                "脚注13：受益持股包含由配偶掌握票权的不可撤销信托，不能全部算作本人实际票权。",
            ),
            (
                "other_managers",
                "157,668",
                "脚注12：两个LLC的份额由所列经理掌握票权，不全部归为Kerrest本人。",
            ),
            (
                "table_footnote_quantity_discrepancy",
                "277,624",
                "A股表列368707与脚注97083+277624=374707相差6000；保留源差异，不猜修订或据此计算最终控制。",
            ),
        ],
        "CRWD": [
            (
                "current_class_structure",
                "no shares of our Class B common stock were outstanding",
                "持股表基准日B股为零，当前治理摘要说明一股一票；不能恢复过时双重股权假设。",
            ),
            (
                "holder_date_override",
                "as of December 31, 2023",
                "机构行采用另列13G基准日及投票/处分权，不全部视为2026年同日实际票权。",
            ),
            (
                "appendix_scope",
                "APPENDIX B Proposed Amended and Restated Charter",
                "附录B属于拟议章程对照；其中旧Class B/Founder及豁免条款"
                "不能不加区分地当作当前控制事实。",
            ),
        ],
        "S": [
            (
                "outstanding_vs_options",
                "6,300,444",
                "实际已发行B股6300444，与含可行权期权的受益持股7715230口径不同，不直接用后者作当前实发票权。",
            ),
            (
                "proxy_delegation",
                "Irrevocable Proxy Agreement",
                "创始人持有Cohen相关证券的不可撤销投票代理；文件说不构成所述13条group，不是不存在票权委托。",
            ),
            (
                "option_components",
                "3,406,920",
                "创始人受益持股含3406920份60日内可行权B股期权；不能混同实发股份。",
            ),
        ],
        "RBRK": [
            (
                "share_class_vs_total",
                "53.7",
                "管理层组合53.7%是B股比例，所列总票权46.2%；不能以B股比例判单一最终控制。",
            ),
            (
                "institutional_reorganisation",
                "the reduction to zero shares resulted from an internal realignment",
                "Vanguard零申报源于内部拆分申报，不直接当作股份全部出售或控制权变化。",
            ),
            (
                "shared_fund_managers",
                "share voting and dispositive power",
                "基金相关脚注明确多人共享权限，不能将全部基金股份归给单个发行人董事。",
            ),
        ],
    }
    propositions = []
    for ticker, entries in plans.items():
        for code, anchor, statement in entries:
            propositions.append(
                {
                    "id": ticker + ":" + code,
                    "ticker": ticker,
                    "source_sha256": src[ticker]["receipt"]["sha256"],
                    "finding": statement,
                    "witness": witness(src[ticker], anchor),
                    "annotation_actor": "codex",
                    "human_verified": False,
                    "ultimate_control_verified": False,
                }
            )
    appendix = src["CRWD"]["text"].rfind("APPENDIX B Proposed Amended and Restated Charter")
    after = witness(src["CRWD"], "No Reliance on the Controlled Company Exemption", after=appendix)
    if appendix < 0 or after["start"] <= appendix:
        raise ValueError("拟议附录范围没有冻结")
    controls = {
        "okta_class_a_table": 368707,
        "okta_class_a_note_components": [97083, 277624],
        "okta_class_a_note_sum": 97083 + 277624,
        "okta_unresolved_difference": 97083 + 277624 - 368707,
        "okta_class_b_parts": [6383887, 128247],
        "okta_class_b_sum": 6383887 + 128247,
        "s_outstanding_class_b": 6300444,
        "s_beneficial_including_options": 7715230,
        "s_future_options": 3406920,
        "crwd_appendix_start": appendix,
        "crwd_no_reliance_clause": after,
        "calculated_actual_ultimate_voting_percent": None,
    }
    if controls["okta_unresolved_difference"] != 6000 or controls["okta_class_b_sum"] != 6512134:
        raise ValueError("数量诊断变化")
    parent = ROOT / "docs/review/2026-10-26-p5-r10-business-review-evidence/profile-dossiers.json"
    dossiers = copy.deepcopy(load(parent))
    for dossier in dossiers:
        ticker = dossier["ticker"]
        record = src[ticker]["receipt"]
        dossier.update(
            remaining_proxy_body_work=False,
            supplemental_proxy_source={
                "source_sha256": record["sha256"],
                "url": record["url"],
                "accession": record["accession"],
                "filing_date": record["filing_date"],
                "ownership_table_as_of": dates[ticker][0],
                "meeting_record_date": dates[ticker][1],
                "proxy_component_availability_bound": True,
                "original_annual_PDF_byte_equivalence_claimed": False,
            },
            control_context_proposition_ids=[
                c["id"] for c in propositions if c["ticker"] == ticker
            ],
        )
        if (
            dossier["runtime_profile"] is not None
            or dossier["profile_receipt"] is not None
            or dossier["economic_group_verified"]
            or dossier["business_peer_admitted"]
            or dossier["candidate_profile_fields"]["economic_group"] is not None
            or dossier["candidate_profile_fields"]["available_on"] is not None
        ):
            raise ValueError("补证不能自动签发完整画像／可得日或集团")
        if ticker == "OKTA":
            dossier["blocking_reasons"].append("ownership_quantity_discrepancy_unresolved")
    dataset_path = (
        ROOT / "docs/review/2026-10-26-p5-r12-cvx-timing-evidence/dataset-with-r12-timing.json"
    )
    dataset = copy.deepcopy(load(dataset_path))
    before = len(dataset["documents"])
    for source in src.values():
        record = source["receipt"]
        family = f"SEC-{record['entity_key']}-fy2026"
        if family not in {d["family"] for d in dataset["documents"]}:
            raise ValueError("不得扩展固定开发家族")
        dataset["documents"].append(
            {
                "doc_id": str(uuid5(NAMESPACE_URL, record["url"] + ":" + record["sha256"])),
                "file_sha256": record["sha256"],
                "family": family,
                "split": "dev",
                "roles": ["annotation"],
                "content_exposed": True,
                "public_source_url": record["url"],
                "license_basis": "SEC公开申报，仅本地开发控制上下文核对。",
                "dependency_keys": [
                    family,
                    f"entity:{record['entity_key']}:development-consumed",
                    "proxy-control:" + record["accession"],
                ],
                "derived_from": [],
            }
        )
    if before != 60 or len(dataset["documents"]) != 64:
        raise ValueError("来源账本数量与基线不一致")
    sources_public = {
        ticker: {
            "receipt_sha256": sha((BASE / f"{ticker.lower()}-acquisition.json").read_bytes()),
            "source_sha256": source["receipt"]["sha256"],
            "ownership_table_as_of": dates[ticker][0],
            "meeting_record_date": dates[ticker][1],
            "filing_date": source["receipt"]["filing_date"],
            "selected_table_rows": rows[ticker],
        }
        for ticker, source in src.items()
    }
    availability = {}
    for ticker, source in src.items():
        values = (*dates[ticker], source["receipt"]["filing_date"])
        evidence = []
        for raw_date in values:
            parsed = date.fromisoformat(raw_date)
            label = f"{parsed:%B} {parsed.day}, {parsed.year}"
            evidence.append({"date": raw_date, "source_witness": witness(source, label)})
        availability[ticker] = {
            "source_sha256": source["receipt"]["sha256"],
            "ownership_record_publication_dates": evidence,
            "scope": "fixed_SEC_proxy_component_only_not_complete_profile_available_on",
        }
    return {
        "availability-witnesses.json": availability,
        "source-records.json": sources_public,
        "control-propositions.json": propositions,
        "quantity-and-scope-diagnostics.json": controls,
        "profile-dossiers.json": dossiers,
        "dataset-with-control-proxies.json": dataset,
        "input-bindings.json": {
            path.relative_to(ROOT).as_posix(): sha(path.read_bytes())
            for path in [
                parent,
                dataset_path,
                ROOT
                / "docs/review/2026-10-26-p5-r10-profile-preparation-evidence/filing-metadata.json",
                ROOT
                / "docs/review/2026-10-26-p5-r10-exposure-resolution-evidence"
                / "exposure-exclusions.json",
            ]
        },
    }


if __name__ == "__main__":
    helper = old_module()
    for name, data in build().items():
        helper.save(BASE / name, data)
    print("四份原件、12条控制来源命题和64文件/48家族后继已冻结；完整画像/集团准入仍0")
