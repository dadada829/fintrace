"""R11 真实异常审计候选：完整报告、意见范围、图片及来源依赖分账。"""

from __future__ import annotations

import argparse
import json
import re
import socket
import sys
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urljoin, urlparse
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.datasets import DatasetManifest
from app.ingest.html_tables import extract_tables
from app.ingest.layout import html_blocks
from scripts import p5_apply_policy_timing as timing
from scripts.p3_public_corpus import inventory
from scripts.p5_development_data import json_bytes, write_new
from scripts.p5_prepare_turnover_review import CACHE
from scripts.p5_record_assisted_direction_review import PACKET, frozen_files, sha

OUT = PACKET / "batches/r11-positive-audits-v1"
# 边界是标题到下一份审计报告/报表的起点，包含签名、审计日期、CAM 和表格。
PROFILES = (
    ("ffie-2023", 1182, 1199, 1185, 1187, "December 31, 2023", "May 28, 2024"),
    ("goev-2023", 986, 1027, 989, 991, "December 31, 2023", "April 1, 2024"),
    ("muln-2023", 1362, 1416, 1365, 1367, "September 30, 2023", "January 16, 2024"),
    ("agba-2023", 967, 989, 970, 972, "December 31, 2023", "March 28, 2024"),
    ("spwr-2022-amendment", 825, 846, 828, 831, "January 1, 2023", "December 18, 2023"),
)
ENTITIES = {
    "ffie-2023": "1805521",
    "goev-2023": "1750153",
    "muln-2023": "1499961",
    "agba-2023": "1769624",
    "spwr-2022-amendment": "867773",
    "ltry-2022": "1673481",
}


def protected_entities():
    _, plan = inventory()
    return {
        d.entity_key
        for d in plan.roster.documents
        if plan.index()[d.document_id].split == "holdout"
    }


def guarded_path(spec, protected, *, asset=False):
    key = spec["parent_source_id"] if asset else spec["source_id"]
    entity = spec["entity_key"]
    url = urlparse(spec["source_url"])
    if (
        ENTITIES.get(key) != entity
        or entity in protected
        or url.scheme != "https"
        or url.hostname != "www.sec.gov"
        or not url.path.startswith(f"/Archives/edgar/data/{entity}/")
    ):
        raise ValueError("审计候选主体、官方来源或保护边界不符")
    filename = spec["asset_id"] if asset else key + ".html"
    path = ROOT / spec["local_path"]
    if path.resolve() != (CACHE / filename).resolve() or not path.resolve().is_relative_to(
        CACHE.resolve()
    ):
        raise ValueError("审计原件路径超出登记范围")
    return path


def read_source(spec, protected, *, asset=False):
    raw = guarded_path(spec, protected, asset=asset).read_bytes()
    if sha(raw) != spec["source_sha256"]:
        raise ValueError("审计原件或图片摘要变化")
    return raw


def fetch_registered_sources():
    """只拉取已经登记摘要的公开原件；不搜索新材料或覆盖现有不同字节。"""
    import httpx

    from scripts.p1_fetch_samples import HEADERS

    specs = [(s, False) for s in json.loads((OUT / "sources.json").read_bytes())]
    specs += [(a, True) for a in json.loads((OUT / "image-assets.json").read_bytes())]
    protected = protected_entities()
    for spec, asset in specs:
        guarded_path(spec, protected, asset=asset)
    downloaded = 0
    with httpx.Client(timeout=35, headers=HEADERS, follow_redirects=False) as client:
        for spec, asset in specs:
            path = guarded_path(spec, protected, asset=asset)
            if path.exists():
                read_source(spec, protected, asset=asset)
                continue
            bound = spec["bytes"] if asset else spec["original_bytes"]
            chunks, size = [], 0
            with client.stream("GET", spec["source_url"]) as response:
                response.raise_for_status()
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > bound:
                        raise ValueError("下载字节超出登记上限")
                    chunks.append(chunk)
            raw = b"".join(chunks)
            if sha(raw) != spec["source_sha256"]:
                raise ValueError("下载原件与已登记摘要不一致")
            write_new(path, raw)
            downloaded += 1
    return downloaded


def classify_financial_opinion(opinion, emphasis, *, scope="financial_statements"):
    if scope != "financial_statements":
        raise ValueError("不能以内控意见或管理层风险文字替代财报审计意见")
    if not re.search(r"In our opinion", opinion, re.IGNORECASE):
        raise ValueError("缺少明确财报审计意见句")
    sentence = re.split(r"In our opinion", opinion, flags=re.IGNORECASE)[1]
    if "financial statements" not in sentence.lower() or "present fairly" not in sentence.lower():
        raise ValueError("本批未覆盖无法表示/否定意见，不按关键词猜测")
    modified = "except for" in sentence.lower()
    going = "substantial doubt" in emphasis.lower() and "going concern" in emphasis.lower()
    # 保留两个维度；一个正例不代表只存在一种异常。
    return {
        "financial_statement_opinion": "qualified" if modified else "unmodified",
        "going_concern_emphasis": going,
        "proposed_classification": "qualified"
        if modified
        else "going_concern"
        if going
        else "unmodified",
        "proposed_rule_label": modified or going,
    }


def fragment(blocks, ordinal, tables):
    b = blocks[ordinal]
    row = {
        "block_ordinal": ordinal,
        "block_type": str(b.block_type),
        "text": b.text,
        "text_sha256": sha(b.text.encode()),
        "source_anchor": b.source_anchor,
    }
    if b.source_table_ordinal is not None:
        table = tables[b.source_table_ordinal]
        if table.ordinal != b.source_table_ordinal:
            raise ValueError("审计表格与版面范围未对齐")
        row.update(
            table_ordinal=table.ordinal,
            table_grid=table.grid,
            table_grid_sha256=sha(json_bytes(table.grid)),
        )
    return row


def report_scope(blocks, tables, start, end, *, signed_literal, financial=True):
    if not 0 <= start < end < len(blocks) or not re.match(
        r"^Report of Independent", blocks[start].text, re.IGNORECASE
    ):
        raise ValueError("审计报告缺少真实标题边界")
    rows = [fragment(blocks, i, tables) for i in range(start, end)]
    text = "\n".join(r["text"] for r in rows)
    if "/s/" not in text or signed_literal not in text:
        raise ValueError("审计范围未覆盖签名及完整签署日期")
    if financial and "Opinion on" not in text:
        raise ValueError("缺少财报审计意见标题")
    following = fragment(blocks, end, tables)
    if not (
        re.match(
            r"^Report of Independent|^Consolidated Balance Sheets",
            following["text"],
            re.IGNORECASE,
        )
        or (
            following.get("table_grid")
            and "Consolidated Balance Sheets" in json.dumps(following["table_grid"])
        )
    ):
        raise ValueError("审计范围不是报告/报表的真实下一边界")
    return {
        "start": start,
        "end_exclusive": end,
        "blocks": rows,
        "blocks_sha256": sha(json_bytes(rows)),
        "following_block": following,
    }


def build_payloads():
    parent_sha = frozen_files(timing.OUT)
    frozen_files(timing.negatives.events.PARENT)
    sources = json.loads((OUT / "sources.json").read_bytes())
    assets = json.loads((OUT / "image-assets.json").read_bytes())
    transcript = json.loads((OUT / "lottery-visual-transcription.json").read_bytes())
    if len(sources) != len(ENTITIES) or {s["source_id"] for s in sources} != set(ENTITIES):
        raise ValueError("仅接受登记的六份审计来源")
    protected = protected_entities()
    exposure = json.loads((OUT / "web-research-exposure.json").read_bytes())
    old_exposure = json.loads(
        (timing.negatives.events.PARENT / "web-research-exposure.json").read_bytes()
    )
    exposed = set(old_exposure["exposed_entity_keys"]) | set(ENTITIES.values())
    exposed.update(exposure["conservatively_excluded_query_entity_keys"])
    exposed.update(r["entity_key"] for r in exposure["records"] if r["exclude_entity_from_unseen"])
    for dependency in exposure["ambiguous_name_dependencies"]:
        exposed.update(dependency["excluded_entity_keys"])
    if exposed & protected:
        raise ValueError("公开审计研究与保护主体重叠，停止读取正文")
    # 先完成全部主体、路径守卫，再读取任何正文。
    for s in sources:
        guarded_path(s, protected)
    for a in assets:
        guarded_path(a, protected, asset=True)
    source_map = {s["source_id"]: s for s in sources}
    parsed, html = {}, {}
    for s in sources:
        text = read_source(s, protected).decode(s["encoding"])
        html[s["source_id"]] = text
        # 审计报告可用单行表格排版；不能沿用财务数据表的最少行列过滤。
        tables = {t.ordinal: t for t in extract_tables(text, min_rows=0, min_cols=0)}
        parsed[s["source_id"]] = (html_blocks(text), tables)
        periods = set(
            re.findall(
                r"<xbrli:startDate>\s*([^<]+)</xbrli:startDate>\s*<xbrli:endDate>\s*([^<]+)</xbrli:endDate>",
                text,
                re.IGNORECASE,
            )
        )
        if (s["period"]["start"], s["period"]["end"]) not in periods:
            raise ValueError("候选完整年度期间未见于原件上下文")
    cases = []
    for ordinal, profile in enumerate(PROFILES, 1):
        key, start, end, opinion_order, emphasis_order, period_literal, signed = profile
        blocks, tables = parsed[key]
        scope = report_scope(blocks, tables, start, end, signed_literal=signed)
        opinion, emphasis = blocks[opinion_order].text, blocks[emphasis_order].text
        if not start < opinion_order < emphasis_order < end:
            raise ValueError("意见或持续经营段落在审计报告之外")
        audited = re.split("In our opinion", opinion, flags=re.IGNORECASE)[0]
        if period_literal not in audited:
            raise ValueError("审计意见不是本候选期间；不能挪用前任审计师报告")
        classification = classify_financial_opinion(opinion, emphasis)
        source = source_map[key]
        cases.append(
            {
                "display_id": f"P{ordinal}",
                "case_id": f"supplement:{key}:R11:{source['period']['end']}",
                "source_id": key,
                "source_sha256": source["source_sha256"],
                "source_url": source["source_url"],
                "period": source["period"],
                "rule_code": "R11",
                "evidence_kind": "html_text_and_tables",
                "report_scope": scope,
                "opinion": fragment(blocks, opinion_order, tables),
                "going_concern": fragment(blocks, emphasis_order, tables),
                **classification,
            }
        )
    # 图片并非空白报告：绑定 HTML 中真实 img 地址及两页摘要，视觉转录另列责任。
    key = "ltry-2022"
    source = source_map[key]
    links = {
        urljoin(source["source_url"], p)
        for p in re.findall(r'<img[^>]+src="([^"]+)"', html[key], re.IGNORECASE)
    }
    if len(assets) != 2 or {a["source_url"] for a in assets} != links:
        raise ValueError("图片与 HTML 审计报告附件链接不完整或不一致")
    for a in assets:
        if not read_source(a, protected, asset=True).startswith(b"\xff\xd8"):
            raise ValueError("审计图片不是登记的 JPEG 原件")
    if (
        transcript["actor"] != "codex"
        or transcript["independent_verification"]
        or transcript["image_sha256"] != [a["source_sha256"] for a in assets]
    ):
        raise ValueError("图片转录不等于独立复核，或已脱离原图")
    classification = classify_financial_opinion(transcript["opinion_text"], "")
    if classification["proposed_classification"] != "qualified":
        raise ValueError("图片中的真实保留意见未得到保留")
    cases.append(
        {
            "display_id": "P6",
            "case_id": "supplement:ltry-2022:R11:2022-12-31",
            "source_id": key,
            "source_sha256": source["source_sha256"],
            "source_url": source["source_url"],
            "period": source["period"],
            "rule_code": "R11",
            "evidence_kind": "embedded_audit_images",
            "image_assets": assets,
            "visual_transcription": transcript,
            **classification,
        }
    )
    for case in cases:
        if not case["proposed_rule_label"]:
            raise ValueError("本批必须有明确的异常审计依据，不能把准备状态当正例")
        case.update(
            annotation_actor="codex",
            authorized_by="user",
            independent_review_actor=None,
            rule_gold_label=None,
            is_gold=False,
            included_in_original_192_cases=False,
            runtime_input_admitted=False,
            runtime_gaps=[
                "尚无逐案独立复核",
                "原件及段落未进入登记的运行文档/chunk 范围",
                "附注引用等全部数字尚未取得运行分类资格",
            ],
        )
        case["event_dependency_key"] = (
            f"entity:{ENTITIES[case['source_id']]}:R11:{case['period']['end']}"
        )
    spwr_blocks, spwr_tables = parsed["spwr-2022-amendment"]
    muln_blocks, muln_tables = parsed["muln-2023"]
    boundaries = {
        "sunpower_financial_and_icfr": {
            "financial_opinion": fragment(spwr_blocks, 828, spwr_tables),
            "financial_going_concern": fragment(spwr_blocks, 831, spwr_tables),
            "icfr_adverse_cross_reference": fragment(spwr_blocks, 829, spwr_tables),
            "icfr_report": report_scope(
                spwr_blocks,
                spwr_tables,
                846,
                868,
                signed_literal="December 18, 2023",
                financial=False,
            ),
            "financial_statement_adverse_label_allowed": False,
            "financial_r11_candidate_basis": "财报意见本身为无保留，但审计师另有持续经营疑虑；内控否定意见不改写为财报否定意见",  # noqa: E501
        },
        "mullen_prior_auditor": {
            "prior_period_opinion": fragment(muln_blocks, 1421, muln_tables),
            "current_period_opinion": fragment(muln_blocks, 1365, muln_tables),
            "prior_report_counts_as_additional_current_case": False,
        },
        "lottery_image_scope": {
            "html_parser_missing_opinion_text_is_negative": False,
            "visual_transcription_is_qualified_runtime_source": False,
        },
        "version_scope": "判断仅绑定各份冻结申报版本；包含修订和重述，不宣称已核验所有后继版本或代表当前财务状况",  # noqa: E501
    }
    dataset = json.loads(
        (timing.negatives.events.PARENT / "dataset-with-retailers.json").read_bytes()
    )
    source_ids = {}
    for source in sources:
        key = source["source_id"]
        doc_id = str(
            uuid5(
                NAMESPACE_URL,
                source["source_url"] + "#sha256=" + source["source_sha256"],
            )
        )
        source_ids[key] = doc_id
        dataset["documents"].append(
            {
                "doc_id": doc_id,
                "file_sha256": source["source_sha256"],
                "family": source["family"],
                "split": "dev",
                "roles": ["annotation"],
                "content_exposed": True,
                "public_source_url": source["source_url"],
                "license_basis": "SEC 公开申报，仅本地开发核对。",
                "dependency_keys": [
                    source["family"],
                    f"entity:{source['entity_key']}:development-consumed",
                ],
            }
        )
    for asset in assets:
        parent = source_map[asset["parent_source_id"]]
        dataset["documents"].append(
            {
                "doc_id": str(
                    uuid5(
                        NAMESPACE_URL,
                        asset["source_url"] + "#sha256=" + asset["source_sha256"],
                    )
                ),
                "file_sha256": asset["source_sha256"],
                "family": parent["family"],
                "split": "dev",
                "roles": ["annotation"],
                "content_exposed": True,
                "public_source_url": asset["source_url"],
                "license_basis": "SEC 年报嵌入审计页，随父原件保存。",
                "derived_from": [source_ids[parent["source_id"]]],
                "dependency_keys": [
                    parent["family"],
                    f"entity:{parent['entity_key']}:development-consumed",
                ],
            }
        )
    DatasetManifest.model_validate(dataset)
    parent = json.loads((timing.OUT / "summary.json").read_bytes())
    summary = {
        "date_local": "2026-10-19",
        "new_annual_filing_files": len(sources),
        "new_audit_image_assets": len(assets),
        "new_positive_audit_candidates": len(cases),
        "going_concern_candidates": sum(c["going_concern_emphasis"] for c in cases),
        "qualified_opinion_candidates": sum(
            c["financial_statement_opinion"] == "qualified" for c in cases
        ),
        "supplemental_candidate_cases": parent["supplemental_candidate_cases"] + len(cases),
        "consumed_local_files": len(dataset["documents"]),
        "consumed_annual_filing_files": parent["consumed_local_files"] + len(sources),
        "consumed_local_report_families": len({d["family"] for d in dataset["documents"]}),
        "original_packet_reviewed_cases": parent["original_packet_reviewed_cases"],
        "original_packet_unreviewed_cases": parent["original_packet_unreviewed_cases"],
        "independent_gold_cases": parent["independent_gold_cases"],
        "independent_gold_added": 0,
        "parent_manifest_sha256": parent_sha,
        "runtime_reports_changed": False,
        "thresholds_calibrated": False,
        "model_send_attempts": 0,
    }
    return {
        name: json_bytes(value)
        for name, value in {
            "cases.json": cases,
            "audit-boundaries.json": boundaries,
            "dataset-with-audits.json": dataset,
            "summary.json": summary,
            "threshold-readiness.json": timing.negatives.events.label_readiness(),
            "exposure-exclusions.json": {
                "exposed_entity_keys": sorted(exposed),
                "protected_subject_overlap": [],
                "unresolved_entity_dependencies": exposure["unresolved_entity_dependencies"],
                "new_web_records": len(exposure["records"]),
                "index_metadata_only_records": sum(
                    not r["content_exposed"] for r in exposure["records"]
                ),
                "parent_web_records": len(old_exposure["records"]),
                "new_annual_files": len(sources),
                "new_embedded_image_assets": len(assets),
                "web_results_are_not_additional_annual_files": True,
            },
            "reviewer-blind.json": [
                {
                    k: c[k]
                    for k in (
                        "display_id",
                        "case_id",
                        "source_id",
                        "source_url",
                        "source_sha256",
                        "period",
                        "evidence_kind",
                    )
                }
                | (
                    {"report_scope": c["report_scope"]}
                    if "report_scope" in c
                    else {
                        "image_assets": c["image_assets"],
                        "transcription_reference": "lottery-visual-transcription.json",
                        "transcription_independently_verified": False,
                    }
                )
                for c in cases
            ],
            "review-form.json": [
                {
                    "display_id": c["display_id"],
                    "case_id": c["case_id"],
                    "source_sha256": c["source_sha256"],
                    "original_matches": None,
                    "r11_requires_notice": None,
                    "reason": None,
                    "review_actor": None,
                }
                for c in cases
            ],
        }.items()
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--fetch-sources", action="store_true")
    args = parser.parse_args()
    if (OUT / "manifest.json").exists():
        frozen_files(OUT)
    if args.fetch_sources:
        fetch_registered_sources()
    with patch.object(socket.socket, "connect", side_effect=AssertionError("审计候选核对禁止 TCP")):
        payloads = build_payloads()
    for name, raw in payloads.items():
        if args.verify_only:
            if (OUT / name).read_bytes() != raw:
                raise ValueError("审计候选、边界或依赖发生变化")
        else:
            write_new(OUT / name, raw)
    print(payloads["summary.json"].decode(), end="")
