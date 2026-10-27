"""原件命题、开发来源账本和保守曝光排除；只关闭明确的来源获取项。"""

import copy
import gzip
import json
import sys
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
sys.path.insert(0, str(BASE))
import collect

PREVIOUS = collect.PREVIOUS


def receipts():
    return (
        collect.load("event-acquisition.json")
        + collect.load("governance-acquisition.json")
        + [collect.load("exhibit-acquisition.json")["receipt"]]
    )


def sources():
    result = {}
    for receipt in receipts():
        if not receipt["complete_original"] or receipt["filing_date"] > collect.CUTOFF:
            raise ValueError("原件未完整获取或超出冻结日")
        raw = gzip.decompress((BASE / f"{receipt['key']}.htm.gz").read_bytes())
        text = collect.helper.document_text(raw)
        if (
            collect.sha(raw) != receipt["sha256"]
            or collect.sha(text.encode()) != receipt["text_sha256"]
        ):
            raise ValueError("原件或解析文本摘要变化")
        result[receipt["key"]] = {"receipt": receipt, "text": text}
    return result


def witness(source, exact):
    text = source["text"]
    start = text.find(exact)
    if start < 0:
        raise ValueError("原文命题无法定位：" + exact)
    return {
        "start": start,
        "end": start + len(exact),
        "exact": exact,
        "text_sha256": source["receipt"]["text_sha256"],
        "source_sha256": source["receipt"]["sha256"],
    }


def propositions(data):
    definitions = [
        (
            "CRWD-EFFECTIVE",
            "crwd-2026-06-22",
            "6月17日股东通过责任限制修订，6月22日提交修订重述章程并即时生效。",
            [
                "On June 22, 2026",
                "became effective immediately upon its filing",
                "attached as Exhibit 3.1",
            ],
        ),
        (
            "CRWD-RECORD",
            "crwd-2026-06-22",
            "年会4月24日登记日A股254536521，每股一票；不同于4月3日代理持股表基数，不回写旧表。",
            [
                "254,536,521 shares of Class A common stock outstanding",
                "one vote per share",
            ],
        ),
        (
            "CRWD-ADVISORY",
            "crwd-2026-06-22",
            "超多数条款未获咨询性追认，不等同章程条款已删除。",
            ["supermajority voting provisions were not ratified, on an advisory basis"],
        ),
        (
            "CRWD-CHARTER",
            "crwd-effective-charter",
            "正式重述章程仍列A/B类别及B每股十票条款；授权类别不能等同于实际流通B股或现实控制。",
            [
                "300,000,000 shares of which are designated Class B Common Stock",
                "Each holder of shares of Class B Common Stock will be entitled to ten votes",
                "Each share of Class B Common Stock will automatically convert",
            ],
        ),
        (
            "CRWD-EXEMPTION",
            "crwd-effective-charter",
            "不依赖受控公司豁免的条款是条件性义务，不能据此证明无实际控制者。",
            [
                "No Reliance on the Controlled Company Exemption",
                "if and to the extent otherwise applicable to the Corporation",
            ],
        ),
        (
            "OKTA-MEETING",
            "okta-2026-06-23",
            "年会登记日A一票/B十票，股权激励计划修订生效；不据此重算McKinnon表脚注6000股差异。",
            [
                "holders of the Company’s Class B Common Stock were entitled to ten votes",
                "removal of the existing “evergreen” provision",
            ],
        ),
        (
            "OKTA-BOARD",
            "okta-2026-09-18",
            "9月董事变动：Choi辞任，Riley被任命为独立董事；来源称无他人据以任命她的安排。不能据此证明完整集团独立。",
            [
                "Emilie Choi",
                "appointed Helen Riley as an independent director",
                "There are no arrangements or understandings between Ms. Riley and any other persons",
            ],
        ),
        (
            "S-MEETING",
            "s-2026-06-26",
            "年会仍披露登记日B每股二十票，不能用含未来期权的受益持股直接充当实际票权。",
            [
                "holders of the Company’s Class B common stock were entitled to twenty votes",
                "April 30, 2026",
            ],
        ),
        (
            "S-NOTES",
            "s-2026-10-16",
            "10月16日发行12.5亿美元可转债；存在转换条件及现金/股票结算选择，不把潜在转换股加入当前已发行票权。未核对债券附件全部约束。",
            [
                "$1,250,000,000 aggregate principal amount",
                "Upon conversion, the Company will pay or deliver",
                "cash, shares of common stock or a combination",
            ],
        ),
        (
            "RBRK-MEETING",
            "rbrk-2026-06-05",
            "6月3日年会选举三名董事；票数不直接识别最终控制集团。",
            [
                "On June 3, 2026",
                "Asheem Chandna",
                "Ravi Mhatre",
                "Arvind Nithrakashyap",
            ],
        ),
        (
            "RBRK-BOARD",
            "rbrk-2026-08-27",
            "8月26日董事会由8人增至9人并任命新董事，旧代理的董事会人数不能无时间限定外推。",
            [
                "increased the authorized size of the Board from eight to nine directors",
                "appointed Rakefet Russak-Aminoach",
            ],
        ),
    ]
    return [
        {
            "id": key,
            "source_key": source,
            "assistant_proposition": statement,
            "witnesses": [witness(data[source], exact) for exact in phrases],
            "human_reviewed": False,
            "group_approved": False,
        }
        for key, source, statement, phrases in definitions
    ]


def exposure(data, document_count):
    old = collect.module("control_event_exposure", PREVIOUS / "exposure.py")
    parent_path = PREVIOUS / "exposure-exclusions.json"
    parent = json.loads(parent_path.read_bytes())
    meta_path = ROOT / "backend/var/p5-r12-cvx-timing-20261026/company-tickers.json"
    meta_receipt = (
        ROOT
        / "docs/review/2026-10-26-p5-r12-cvx-timing-evidence/exposure-metadata-receipt.json"
    )
    if (
        collect.sha(meta_path.read_bytes())
        != json.loads(meta_receipt.read_bytes())["sha256"]
    ):
        raise ValueError("旁及名称元数据变化")
    _, roster = old.inventory()
    protected = {
        d.entity_key
        for d in roster.roster.documents
        if roster.index()[d.document_id].split == "holdout"
    }
    targets = set(collect.helper.ROSTER.values())
    excluded = set(parent["exposed_entity_keys"])
    texts = {key: " " + old.words(source["text"]) + " " for key, source in data.items()}
    matches = []
    for row in json.loads(meta_path.read_bytes()).values():
        name = old.canonical_name(row["title"])
        tokens = name.split()
        if not tokens or (len(tokens) == 1 and len(name) < 6):
            continue
        appearances = [key for key, text in texts.items() if " " + name + " " in text]
        cik = str(row["cik_str"])
        if appearances and cik not in targets:
            matches.append(
                {
                    "entity_key": cik,
                    "ticker": row["ticker"],
                    "metadata_title": row["title"],
                    "normalized_exact_phrase": name,
                    "source_keys": appearances,
                    "protected_roster_entity": cik in protected,
                    "already_excluded": cik in excluded,
                    "full_body_of_incidental_entity_opened": False,
                }
            )
    keys = {m["entity_key"] for m in matches}
    overlap = set(parent["protected_incidental_overlap"]) | (keys & protected)
    result = {
        "parent_exclusions_sha256": collect.sha(parent_path.read_bytes()),
        "exposed_entity_keys": sorted(excluded | keys),
        "protected_incidental_overlap": sorted(overlap),
        "local_document_count": document_count,
        "local_report_families": 48,
        "new_original_files": len(data),
        "new_incidental_excerpt_entity_keys": sorted(keys - excluded),
        "new_reference_entity_matches": matches,
        "prior_unresolved_and_historical_exposure": parent,
        "scan_complete": False,
        "sealed_roster_modified": False,
        "counting_boundary": "仅原件增加文件数；附属既有FY2026画像家族，不新增独立财年或财务Gold。名称扫描非穷举，未命中不证明未见。",
    }
    return result, {
        "metadata_sha256": collect.sha(meta_path.read_bytes()),
        "matches": len(matches),
        "new_entity_exclusions": len(keys - excluded),
        "all_excluded_entities": len(excluded | keys),
        "protected_overlap_count": len(overlap),
        "protected_overlap": sorted(overlap),
        "new_incidental_full_bodies_opened": 0,
        "sealed_roster_modified": False,
    }


def build():
    collect.helper.guard()
    data = sources()
    props = propositions(data)
    parent_path = PREVIOUS / "dataset-with-control-proxies.json"
    dataset = copy.deepcopy(json.loads(parent_path.read_bytes()))
    for source in data.values():
        receipt = source["receipt"]
        family = f"SEC-{receipt['entity_key']}-fy2026"
        if not any(
            d["family"] == family and d["split"] == "dev" for d in dataset["documents"]
        ):
            raise ValueError("不是既有开发家族")
        dataset["documents"].append(
            {
                "doc_id": str(
                    uuid5(
                        NAMESPACE_URL,
                        "fintrace-p5-control-event:"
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
                "license_basis": "SEC公开申报，仅本地画像控制事件复核；不是新独立财年。",
                "dependency_keys": [
                    family,
                    f"entity:{receipt['entity_key']}:development-consumed",
                    "control-event:" + receipt["accession"],
                ],
                "derived_from": [],
            }
        )
    if len({d["file_sha256"] for d in dataset["documents"]}) != len(
        dataset["documents"]
    ):
        raise ValueError("原件重复计数")
    excluded, exposure_summary = exposure(data, len(dataset["documents"]))
    coverage = collect.load("metadata-coverage.json")
    queue = [
        {
            "ticker": r["ticker"],
            "entity_key": r["entity_key"],
            "form": f["form"],
            "filing_date": f["filingDate"],
            "report_date": f["reportDate"],
            "accession": f["accessionNumber"],
            "primary_document": f["primaryDocument"],
            "body_opened": False,
            "reason": "代理之后持股更新；须核对投票/处分权限和事件日，元数据不代表已审原文",
        }
        for r in coverage
        for f in r["ownership_filings"]
    ]
    summary = {
        "cutoff": collect.CUTOFF,
        "fixed_issuers": len(coverage),
        "interval_scope": "每家代理申报日至冻结日；不声称覆盖持股基准日至代理发布之间的全部变化",
        "metadata_filing_rows": sum(len(r["filing_rows"]) for r in coverage),
        "eight_k_metadata_rows": sum(len(r["eight_k_events"]) for r in coverage),
        "eight_k_originals": sum(s["receipt"]["kind"] == "8-K" for s in data.values()),
        "charter_originals": sum(
            s["receipt"]["kind"] == "EX-3.1" for s in data.values()
        ),
        "complete_originals": len(data),
        "assistant_propositions": len(props),
        "pending_ownership_originals": len(queue),
        "section_5_01_metadata_rows": sum(
            r["section_5_01_metadata_rows"] for r in coverage
        ),
        "absence_is_control_clearance": False,
        "local_documents": len(dataset["documents"]),
        "report_families": len({d["family"] for d in dataset["documents"]}),
        "new_economic_groups": 0,
        "new_runtime_profiles": 0,
        "new_peer_admissions": 0,
        "new_human_reviews": 0,
        "database_writes": 0,
        "model_calls": 0,
        "gold": {"total": 74, "positive": 36, "negative": 38},
        "exposure": exposure_summary,
        "remaining": [
            "持股基准日至代理申报间的事件覆盖",
            "10条后续13G原文及事件日/权限",
            "Okta表脚注6000股差异",
            "最终控制链及完整画像独立复核",
            "多来源可得日及运行快照绑定",
            "S/RBRK业务成本边界",
            "独立经济集团数量及统计政策",
        ],
    }
    collect.save("control-event-propositions.json", props)
    collect.save("dataset-with-control-events.json", dataset)
    collect.save("exposure-exclusions.json", excluded)
    collect.save("ownership-review-queue.json", queue)
    collect.save("summary.json", summary)
    collect.save(
        "input-bindings.json",
        {
            "parent_dataset_sha256": collect.sha(parent_path.read_bytes()),
            "parent_propositions_sha256": collect.sha(
                (PREVIOUS / "control-propositions.json").read_bytes()
            ),
            "metadata_sha256": {r["ticker"]: r["metadata_sha256"] for r in coverage},
            "runtime_qualification_created": False,
        },
    )
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    build()
