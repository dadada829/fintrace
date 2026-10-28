"""复放固定原件的控制关系、来源可得性和剩余画像资格；不写业务库。"""

# ruff: noqa: T201
from __future__ import annotations

import copy
import gzip
import importlib.util
import re
import sys
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
PREVIOUS = ROOT / "docs/review/2026-10-27-p5-r10-control-resume-evidence"
EVENTS = ROOT / "docs/review/2026-10-27-p5-r10-control-events-evidence"
OWNERSHIP = ROOT / "docs/review/2026-10-27-p5-r10-ownership-updates-evidence"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


acquire = module("r10_review_acquire", BASE / "acquire.py")
helper = acquire.helper
load, sha, save = acquire.load, acquire.sha, acquire.save


def source(receipt, archive, key):
    raw = gzip.decompress(archive.read_bytes())
    text = helper.document_text(raw)
    if sha(raw) != receipt["sha256"] or sha(text.encode()) != receipt["text_sha256"]:
        raise ValueError("来源字节或规范文本摘要变化")
    if receipt["filing_date"] > "2026-10-18":
        raise ValueError("来源晚于固定截止日")
    if not acquire.complete_html(raw):
        raise ValueError("来源HTML或SEC封装未完整闭合")
    return {
        "key": key,
        "ticker": receipt["ticker"],
        "text": text,
        "source_sha256": receipt["sha256"],
        "text_sha256": receipt["text_sha256"],
        "url": receipt["url"],
        "filing_date": receipt["filing_date"],
        "archive": archive.relative_to(ROOT).as_posix(),
    }


def sources():
    helper.guard()
    if acquire.plan() != load(BASE / "source-plan.json"):
        raise ValueError("年报登记与固定元数据不符")
    if acquire.charter_plan() != load(BASE / "exhibit-plan.json"):
        raise ValueError("章程引用与固定年报原格不符")
    result = {}
    for receipt in load(PREVIOUS / "acquisition.json"):
        key = "proxy:" + receipt["ticker"]
        result[key] = source(receipt, PREVIOUS / f"{receipt['ticker'].lower()}-def14a.htm.gz", key)
    for receipt in load(BASE / "acquisition.json"):
        if not receipt["complete_original"]:
            raise ValueError("年报索引未完整取得")
        key = "annual:" + receipt["ticker"]
        result[key] = source(receipt, BASE / f"{receipt['key']}.htm.gz", key)
    for validation in load(BASE / "charter-validation.json"):
        receipt = load(BASE / f"{validation['key']}-receipt.json")
        if (
            sha((BASE / f"{validation['key']}-receipt.json").read_bytes())
            != validation["acquisition_receipt_sha256"]
            or receipt["sha256"] != validation["source_sha256"]
            or not validation["complete_original_validated"]
        ):
            raise ValueError("章程重验与采集收据不符")
        parent = next(
            row for row in load(BASE / "exhibit-plan.json") if row["ticker"] == receipt["ticker"]
        )
        if any(receipt[k] != parent[k] for k in ("ticker", "url", "filing_date", "parent_sha256")):
            raise ValueError("章程不是年报引用的固定版本")
        key = "charter:" + receipt["ticker"]
        result[key] = source(receipt, BASE / f"{receipt['key']}.htm.gz", key)
    receipt = load(EVENTS / "exhibit-acquisition.json")["receipt"]
    result["charter:CRWD"] = source(
        receipt, EVENTS / "crwd-effective-charter.htm.gz", "charter:CRWD"
    )
    for receipt in load(EVENTS / "event-acquisition.json") + load(
        EVENTS / "governance-acquisition.json"
    ):
        key = "event:" + receipt["key"]
        result[key] = source(receipt, EVENTS / f"{receipt['key']}.htm.gz", key)
    return result


def witness(data, definition):
    source_data = data[definition["source_key"]]
    exact = definition["exact"]
    text = source_data["text"]
    after = definition.get("after", 0)
    start = text.find(exact, after)
    if start < 0 or source_data["ticker"] != definition["ticker"]:
        raise ValueError("命题原文或发行人不匹配：" + definition["id"])
    return {
        **definition,
        "start": start,
        "end": start + len(exact),
        "source_sha256": source_data["source_sha256"],
        "text_sha256": source_data["text_sha256"],
        "quote_sha256": sha(exact.encode()),
        "applicable_from": definition.get("effective_from"),
        "applicable_through": None,
        "valid_until_cutoff_proved": False,
        "annotation_actor": "codex",
        "human_verified": False,
        "economic_group_approved": False,
    }


def ownership_timeline():
    reader = module("r10_review_ownership_reader", OWNERSHIP / "build.py")
    rows = [
        reader.parse(r)
        for r in load(OWNERSHIP / "acquisition.json")
        if r["kind"] == "ownership_xml"
    ]
    if rows != load(OWNERSHIP / "ownership-source-fields.json"):
        raise ValueError("持股原件逐字段回放不一致")
    return [{k: v for k, v in row.items() if k != "all_leaf_witnesses"} for row in rows]


def quantities(data):
    definitions = {
        "OKTA:class_a_note": ("proxy:OKTA", [97083, 277624], 374707),
        "OKTA:class_b_note": ("proxy:OKTA", [6383887, 128247], 6512134),
        "OKTA:kerrest_class_b": ("proxy:OKTA", [843487, 157668, 88776], 1089931),
        "S:founder_class_b": ("proxy:S", [3884681, 423629, 3406920], 7715230),
        "RBRK:sinha_class_b": ("proxy:RBRK", [11234839, 2833305], 14068144),
        "CRWD:kurtz_beneficial": ("proxy:CRWD", [1804119, 111099, 16875, 351989, 100000], 2384082),
    }
    result = []
    for key, (source_key, components, total) in definitions.items():
        if sum(components) != total or any(
            f"{n:,}" not in data[source_key]["text"] for n in components
        ):
            raise ValueError("份额分量与原件不符")
        result.append(
            {
                "id": key,
                "source_key": source_key,
                "components": components,
                "sum": total,
                "is_voting_power_calculation": False,
            }
        )
    return {
        "source_component_checks": result,
        "okta_class_a_reported_table": 368707,
        "okta_class_a_note_sum": 374707,
        "okta_unresolved_source_difference": 374707 - 368707,
        "s_issued_founder_class_b_components": 3884681 + 423629,
        "s_unexercised_options_class_b": 3406920,
        "rbrk_issued_sinha_class_b": 11234839,
        "rbrk_unexercised_options_class_b": 2833305,
        "actual_ultimate_voting_percent": None,
        "related_reporters_summed": False,
    }


def dataset(data):
    parent = load(OWNERSHIP / "dataset-with-ownership-updates.json")
    result = copy.deepcopy(parent)
    existing = {row["file_sha256"] for row in result["documents"]}
    for key, row in data.items():
        if not key.startswith(("annual:", "charter:")) or key == "charter:CRWD":
            continue
        if row["source_sha256"] in existing:
            raise ValueError("新来源已在父账本中，不重复登记")
        family = f"SEC-{helper.ROSTER[row['ticker']]}-fy2026"
        if family not in {doc["family"] for doc in parent["documents"]}:
            raise ValueError("不得扩展固定开发家族")
        result["documents"].append(
            {
                "doc_id": str(uuid5(NAMESPACE_URL, row["url"] + ":" + row["source_sha256"])),
                "file_sha256": row["source_sha256"],
                "family": family,
                "split": "dev",
                "roles": ["annotation"],
                "content_exposed": True,
                "public_source_url": row["url"],
                "license_basis": (
                    "固定开发发行人SEC公开年报及其明确引用章程，仅用于来源与控制资格研究。"
                ),
                "dependency_keys": [
                    family,
                    f"entity:{helper.ROSTER[row['ticker']]}:development-consumed",
                ],
                "derived_from": [],
            }
        )
    if result["documents"][: len(parent["documents"])] != parent["documents"]:
        raise ValueError("父来源账本变化")
    return result


def exposure(data, document_count):
    parent_path = OWNERSHIP / "exposure-exclusions.json"
    parent = load(parent_path)
    metadata_path = ROOT / "backend/var/p5-r12-cvx-timing-20261026/company-tickers.json"
    metadata_sha = load(
        ROOT / "docs/review/2026-10-26-p5-r12-cvx-timing-evidence/exposure-metadata-receipt.json"
    )["sha256"]
    if sha(metadata_path.read_bytes()) != metadata_sha:
        raise ValueError("缓存名称名录变化")
    from scripts.p3_public_corpus import inventory

    _, registry = inventory()
    protected = {
        d.entity_key
        for d in registry.roster.documents
        if registry.index()[d.document_id].split == "holdout"
    }
    excluded = set(parent["exposed_entity_keys"])
    scans = {}
    for key, row in data.items():
        if key.startswith(("annual:", "charter:")) and key != "charter:CRWD":
            scans[key] = " " + " ".join(re.findall(r"[a-z0-9]+", row["text"].lower())) + " "
    matches = []
    for item in load(metadata_path).values():
        name = " ".join(re.findall(r"[a-z0-9]+", item["title"].lower()))
        name = re.sub(r"^the ", "", name)
        while re.search(
            r" (?:inc|incorporated|corp|corporation|co|company|ltd|limited|plc|llc)$", name
        ):
            name = name.rsplit(" ", 1)[0]
        if not name or (len(name.split()) == 1 and len(name) < 6):
            continue
        found = [key for key, text in scans.items() if " " + name + " " in text]
        cik = str(item["cik_str"])
        if found and cik not in helper.ROSTER.values():
            matches.append(
                {
                    "entity_key": cik,
                    "metadata_title": item["title"],
                    "source_keys": found,
                    "already_excluded": cik in excluded,
                    "protected_entity": cik in protected,
                    "incidental_entity_full_body_opened": False,
                }
            )
    keys = {row["entity_key"] for row in matches}
    result = copy.deepcopy(parent)
    result.update(
        exposed_entity_keys=sorted(excluded | keys),
        protected_incidental_overlap=sorted(
            set(parent["protected_incidental_overlap"]) | (keys & protected)
        ),
        parent_exclusions_sha256=sha(parent_path.read_bytes()),
        local_document_count=document_count,
        parent_boundary=parent["boundary"],
        boundary=(
            f"{document_count}份有摘要原件／48家族；名称命中仅作保守主体排除，不增加独立样本。"
        ),
        control_review_parent_new_incidental_entity_keys=parent[
            "new_incidental_excerpt_entity_keys"
        ],
        new_original_files=6,
        new_incidental_excerpt_entity_keys=sorted(keys - excluded),
        new_control_review_name_matches=matches,
        control_review_scan_complete=False,
        sealed_roster_modified=False,
    )
    return result, {
        "matches": len(matches),
        "new_exclusions": len(keys - excluded),
        "excluded_total": len(excluded | keys),
        "protected_overlap": result["protected_incidental_overlap"],
        "metadata_sha256": metadata_sha,
        "unseen_qualification_claimed": False,
    }


def build():
    data = sources()
    claims = [witness(data, row) for row in load(BASE / "definitions.json")]
    timeline = ownership_timeline()
    quantities_result = quantities(data)
    successor = dataset(data)
    exclusions, exposure_summary = exposure(data, len(successor["documents"]))
    parent_dossiers = load(PREVIOUS / "profile-dossiers.json")
    attempts = (
        load(BASE / "acquisition.json")
        + load(BASE / "charter-acquisition.json")
        + [load(BASE / "okta-referenced-charter-attempt002-receipt.json")]
    )
    dossiers = []
    for parent in parent_dossiers:
        ticker = parent["ticker"]
        selected = [claim for claim in claims if claim["ticker"] == ticker]
        public_sources = [row for row in data.values() if row["ticker"] == ticker]
        final_dossier = {
            "ticker": ticker,
            "entity_id": parent["entity_id"],
            "status": "control_source_review_prepared_not_runtime_admitted",
            "policy_version": parent["policy_version"],
            "policy_sha256": parent["policy_sha256"],
            "annual_runtime_identity": parent["size_assignment"],
            "existing_business_cost_reviews": parent["business_cost_proposition_reviews"],
            "candidate_profile_fields": parent["candidate_profile_fields"],
            "control_proposition_ids": [c["id"] for c in selected],
            "source_component_dates": [
                {
                    "source_key": r["key"],
                    "filing_date": r["filing_date"],
                    "source_sha256": r["source_sha256"],
                }
                for r in public_sources
            ],
            "max_selected_control_source_filing_date": max(
                r["filing_date"] for r in public_sources
            ),
            "complete_profile_available_on": None,
            "economic_group": None,
            "economic_group_verified": False,
            "runtime_profile": None,
            "profile_receipt": None,
            "peer_admitted": False,
            "human_control_review": False,
            "remaining": [
                "ultimate_control_judgment_and_current_applicability",
                "full_multi_source_profile_availability",
                "real_runtime_source_snapshot_binding",
                "full_profile_review_and_qualified_receipt",
            ],
        }
        if ticker == "OKTA":
            final_dossier["remaining"].extend(
                [
                    "6000_share_table_footnote_discrepancy",
                    "referenced_2017_charter_effective_date_blank",
                ]
            )
        if ticker == "S":
            final_dossier["remaining"].extend(
                [
                    "proxy_exceptions_and_pledge_constraints",
                    "current_service_inventory_cost_impact_unbounded",
                ]
            )
        if ticker == "RBRK":
            final_dossier["remaining"].append(
                "term_license_material_rights_matching_cost_unavailable"
            )
        dossiers.append(final_dossier)
    catalog = [{k: v for k, v in row.items() if k != "text"} for row in data.values()]
    return {
        "source-catalog.json": catalog,
        "control-relations.json": claims,
        "ownership-timeline.json": timeline,
        "quantity-diagnostics.json": quantities_result,
        "profile-review-dossiers.json": dossiers,
        "dataset-with-control-review.json": successor,
        "exposure-exclusions.json": exclusions,
        "summary.json": {
            "cutoff": "2026-10-18",
            "control_review_cases": len(dossiers),
            "source_propositions": len(claims),
            "new_complete_originals": len(successor["documents"])
            - len(load(OWNERSHIP / "dataset-with-ownership-updates.json")["documents"]),
            "network_attempts": sum(r["attempts"] for r in attempts),
            "failed_first_attempts_preserved": sum(
                bool(r.get("validation_failed")) for r in attempts
            ),
            "explicit_followup_acquisitions": sum(
                r.get("source_attempt_index") == 2 for r in attempts
            ),
            "lost_first_response_disclosed": True,
            "script_automatic_retry_loops": 0,
            "replayed_ownership_xml": len(timeline),
            "local_documents": len(successor["documents"]),
            "families": len({d["family"] for d in successor["documents"]}),
            "new_families": 0,
            "exposure": exposure_summary,
            "runtime_profiles": 0,
            "new_economic_groups": 0,
            "new_peer_admissions": 0,
            "new_human_reviews": 0,
            "database_calls": 0,
            "model_calls": 0,
            "gold": {"total": 74, "positive": 36, "negative": 38},
            "production_enabled": False,
        },
    }


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--verify"]):
        raise SystemExit("用法：build.py [--verify]")
    for filename, value in build().items():
        if sys.argv[1:] == ["--verify"]:
            if load(BASE / filename) != value:
                raise ValueError("冻结复核结果变化：" + filename)
        else:
            save(filename, value)
    print("控制关系及来源复核包已生成；没有签发集团或运行画像")
