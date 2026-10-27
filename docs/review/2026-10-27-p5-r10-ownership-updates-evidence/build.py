"""持股XML逐字段来源、事件语境及曝光账本后继，不合并嵌套持股。"""

import copy
import gzip
import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
sys.path.insert(0, str(BASE))
import ownership

collect = ownership.collect


def original(receipt):
    suffix = ".xml.gz" if receipt["kind"] == "ownership_xml" else ".htm.gz"
    raw = gzip.decompress((BASE / (receipt["key"] + suffix)).read_bytes())
    if not receipt["complete_original"] or collect.sha(raw) != receipt["sha256"]:
        raise ValueError("原件不完整或摘要变化")
    return raw


def leaves(root):
    result = []

    def walk(node, path):
        if len(node) == 0:
            result.append({"path": path, "value": node.text})
        seen = {}
        for child in node:
            seen[child.tag] = seen.get(child.tag, 0) + 1
            walk(child, path + f"/{child.tag}[{seen[child.tag]}]")

    walk(root, "/" + root.tag + "[1]")
    return result


def parse(receipt):
    raw = original(receipt)
    root = ownership.parse_xml(raw, receipt["entity_key"])
    date_raw = root.findtext(
        "formData/coverPageHeader/eventDateRequiresFilingThisStatement"
    )
    month, day, year = map(int, date_raw.split("/"))
    event_date = date(year, month, day).isoformat()
    if event_date > receipt["filing_date"] or receipt["filing_date"] > collect.CUTOFF:
        raise ValueError("事件日或申报日越过时间边界")
    reporters = []
    fields = {
        "sole_voting_power": "reportingPersonBeneficiallyOwnedNumberOfShares/soleVotingPower",
        "shared_voting_power": "reportingPersonBeneficiallyOwnedNumberOfShares/sharedVotingPower",
        "sole_dispositive_power": "reportingPersonBeneficiallyOwnedNumberOfShares/soleDispositivePower",
        "shared_dispositive_power": "reportingPersonBeneficiallyOwnedNumberOfShares/sharedDispositivePower",
        "aggregate_beneficially_owned": "reportingPersonBeneficiallyOwnedAggregateNumberOfShares",
        "class_percent": "classPercent",
    }
    for index, node in enumerate(
        root.findall("formData/coverPageHeaderReportingPersonDetails"), 1
    ):
        reporter = {
            "source_path": f"/edgarSubmission[1]/formData[1]/coverPageHeaderReportingPersonDetails[{index}]",
            "name": node.findtext("reportingPersonName"),
            "share_quantities_are_reported_strings": True,
        }
        for field, path in fields.items():
            value = node.findtext(path)
            if value is not None:
                parsed = Decimal(value.replace(",", ""))
                if not parsed.is_finite() or parsed < 0:
                    raise ValueError("申报数量无法准确解析")
            reporter[field] = value
        reporters.append(reporter)
    if not reporters:
        raise ValueError("缺报告人封面字段")
    return {
        "key": receipt["key"],
        "ticker": receipt["ticker"],
        "entity_key": receipt["entity_key"],
        "archive_filer_key": receipt["archive_filer_key"],
        "source_sha256": receipt["sha256"],
        "filing_date": receipt["filing_date"],
        "event_date": event_date,
        "securities_class": root.findtext(
            "formData/coverPageHeader/securitiesClassTitle"
        ),
        "issuer_name": root.findtext("formData/coverPageHeader/issuerInfo/issuerName"),
        "reporters": reporters,
        "all_leaf_witnesses": leaves(root),
        "shared_or_nested_reporters_summed": False,
        "human_reviewed": False,
        "economic_group_approved": False,
    }


def build():
    receipts = json.loads((BASE / "acquisition.json").read_bytes())
    xml = [parse(r) for r in receipts if r["kind"] == "ownership_xml"]
    bodies = {r["key"]: original(r) for r in receipts}
    text_sources = {
        r["key"]: {
            "receipt": r,
            "text": " ".join(
                str(n["value"] or "")
                for n in next(x for x in xml if x["key"] == r["key"])[
                    "all_leaf_witnesses"
                ]
            )
            if r["kind"] == "ownership_xml"
            else collect.helper.document_text(bodies[r["key"]]),
        }
        for r in receipts
    }
    event_props = []
    definitions = [
        (
            "crwd-0001535527-26-000013",
            "回购授权及已回购数量分别保留，不能将授权额度当成已回购或重算后续股本。",
            [
                "does not obligate the Company to acquire any specific number of shares",
                "413,130 shares",
            ],
        ),
        (
            "crwd-0001535527-26-000018",
            "Sentonas绩效股授予含未来归属和条件性控制变更条款；不是已经发生控制变更。",
            ["In the event of a “change in control”", "March 20, 2029"],
        ),
        (
            "okta-0001193125-26-170498",
            "法律负责人离任安排及延续雇佣，不直接证明控制集团改变。",
            ["Chief Legal Officer and Corporate Secretary", "July 31, 2026"],
        ),
    ]
    for key, statement, phrases in definitions:
        text = text_sources[key]["text"]
        witnesses = []
        for phrase in phrases:
            start = text.find(phrase)
            if start < 0:
                raise ValueError("8-K命题无法定位")
            witnesses.append(
                {
                    "start": start,
                    "end": start + len(phrase),
                    "exact": phrase,
                    "text_sha256": collect.sha(text.encode()),
                    "source_sha256": text_sources[key]["receipt"]["sha256"],
                }
            )
        event_props.append(
            {
                "source_key": key,
                "assistant_proposition": statement,
                "witnesses": witnesses,
                "human_reviewed": False,
            }
        )

    # 复用已验证的名称扫描算法，显式保留最新72文件父排除，而非倒退到64文件父级。
    event_build = collect.module("ownership_event_build", ownership.EVENTS / "build.py")
    scanned, scan_summary = event_build.exposure(text_sources, 89)
    parent_exposure_path = ownership.EVENTS / "exposure-exclusions.json"
    parent_exposure = json.loads(parent_exposure_path.read_bytes())
    excluded = set(parent_exposure["exposed_entity_keys"]) | set(
        scanned["exposed_entity_keys"]
    )
    reporting_keys = {
        r["archive_filer_key"] for r in receipts if r["kind"] == "ownership_xml"
    }
    excluded |= reporting_keys
    _, roster = collect.module(
        "ownership_proxy_exposure", collect.PREVIOUS / "exposure.py"
    ).inventory()
    protected = {
        d.entity_key
        for d in roster.roster.documents
        if roster.index()[d.document_id].split == "holdout"
    }
    overlap = set(parent_exposure["protected_incidental_overlap"]) | (
        excluded & protected
    )
    exposure = {
        "parent_exclusions_sha256": collect.sha(parent_exposure_path.read_bytes()),
        "prior_unresolved_and_historical_exposure": parent_exposure,
        "exposed_entity_keys": sorted(excluded),
        "protected_incidental_overlap": sorted(overlap),
        "new_incidental_excerpt_entity_keys": sorted(
            excluded - set(parent_exposure["exposed_entity_keys"])
        ),
        "xml_reporting_filer_entity_keys": sorted(reporting_keys),
        "new_reference_entity_matches": scanned["new_reference_entity_matches"],
        "local_document_count": 89,
        "local_report_families": 48,
        "scan_complete": False,
        "sealed_roster_modified": False,
        "boundary": "报告人来源仅限固定发行人13G；未读报告人其他申报。机构母子共同报告不等于发行人集团控制，名称扫描非穷举。",
    }
    parent_dataset_path = ownership.EVENTS / "dataset-with-control-events.json"
    dataset = copy.deepcopy(json.loads(parent_dataset_path.read_bytes()))
    for receipt in receipts:
        family = f"SEC-{receipt['entity_key']}-fy2026"
        dataset["documents"].append(
            {
                "doc_id": str(
                    uuid5(
                        NAMESPACE_URL,
                        "fintrace-p5-ownership-context:"
                        + receipt["url"]
                        + ":"
                        + receipt["sha256"],
                    )
                ),
                "file_sha256": receipt["sha256"],
                "family": family,
                "split": "dev",
                "roles": ["annotation"],
                "content_exposed": True,
                "public_source_url": receipt["url"],
                "license_basis": "固定开发画像的SEC持股/控制上下文；不是独立财年。",
                "dependency_keys": [
                    family,
                    f"entity:{receipt['entity_key']}:development-consumed",
                    "control-context:" + receipt["accession"],
                ],
                "derived_from": [],
            }
        )
    if len({r["file_sha256"] for r in dataset["documents"]}) != len(
        dataset["documents"]
    ):
        raise ValueError("原件重复计数")
    summary = {
        "cutoff": collect.CUTOFF,
        "complete_originals": len(receipts),
        "ownership_xml_originals": len(xml),
        "pre_proxy_eight_k_originals": len(event_props),
        "reporter_cover_rows": sum(len(x["reporters"]) for x in xml),
        "xml_leaf_witnesses": sum(len(x["all_leaf_witnesses"]) for x in xml),
        "previous_ten_source_queue_closed": True,
        "pre_proxy_metadata_gap_closed": True,
        "all_potential_control_events_exhausted": False,
        "local_documents": len(dataset["documents"]),
        "report_families": len({d["family"] for d in dataset["documents"]}),
        "new_entity_exclusions": len(exposure["new_incidental_excerpt_entity_keys"]),
        "all_excluded_entities": len(excluded),
        "protected_overlap_count": len(overlap),
        "protected_overlap": sorted(overlap),
        "name_scan_metadata_sha256": scan_summary["metadata_sha256"],
        "new_economic_groups": 0,
        "new_runtime_profiles": 0,
        "new_peer_admissions": 0,
        "new_human_reviews": 0,
        "database_writes": 0,
        "model_calls": 0,
        "gold": {"total": 74, "positive": 36, "negative": 38},
        "remaining": [
            "完整控制链/章程及协议的整体独立复核",
            "持股报告非穷尽控制事件，剩余8-K及其他披露按命题必要性核对",
            "Okta表脚注差异",
            "完整画像多来源可得日及运行快照绑定",
            "S/RBRK成本边界",
            "最少独立集团及统计参数业务决策",
        ],
    }
    ownership.save("ownership-source-fields.json", xml)
    ownership.save("pre-proxy-event-propositions.json", event_props)
    ownership.save("dataset-with-ownership-updates.json", dataset)
    ownership.save("exposure-exclusions.json", exposure)
    ownership.save(
        "input-bindings.json",
        {
            "parent_dataset_sha256": collect.sha(parent_dataset_path.read_bytes()),
            "parent_queue_sha256": collect.sha(
                (ownership.EVENTS / "ownership-review-queue.json").read_bytes()
            ),
            "parent_control_propositions_sha256": collect.sha(
                (ownership.EVENTS / "control-event-propositions.json").read_bytes()
            ),
            "source_plan_sha256": collect.sha((BASE / "source-plan.json").read_bytes()),
            "profile_qualification_created": False,
        },
    )
    ownership.save("summary.json", summary)
    date_path = collect.PREVIOUS / "availability-witnesses.json"
    ownership.save(
        "source-date-bindings.json",
        {
            "parent_proxy_date_witnesses_sha256": collect.sha(date_path.read_bytes()),
            "ownership_interval_starts": ownership.STARTS,
            "dates_are_profile_availability": False,
        },
    )
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    build()
