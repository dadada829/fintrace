"""只读既有官方元数据解析旁及实体；不打开保护正文、不修改密封名册。"""
# ruff: noqa: E402, T201

import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
from scripts.p3_public_corpus import inventory

sys.path.insert(0, str(ROOT / "docs/review/2026-10-26-p5-r10-business-review-evidence"))
from bind_review import load, save, sha

PARENT = ROOT / "docs/review/2026-10-26-p5-r10-proxy-source-evidence/exposure-exclusions.json"
METADATA = ROOT / "backend/var/p5-r12-cvx-timing-20261026/company-tickers.json"
METADATA_RECEIPT = (
    ROOT / "docs/review/2026-10-26-p5-r12-cvx-timing-evidence/exposure-metadata-receipt.json"
)
ALIASES = {
    "RTX": "RTX",
    "Rocket Companies": "RKT",
    "Broadcom": "AVGO",
    "Caterpillar": "CAT",
    "Larimar Therapeutics": "LRMR",
    "PJT Partners": "PJT",
    "AIG": "AIG",
    "QuantumScape": "QS",
    "Salesforce": "CRM",
    "Amazon / CloudFront": "AMZN",
}


def unique_entity(metadata, ticker):
    rows = [row for row in metadata.values() if row["ticker"] == ticker]
    if len(rows) != 1:
        raise ValueError("明确 ticker 未唯一命中，不猜测实体")
    return str(rows[0]["cik_str"]), rows[0]["title"]


def build():
    if sha(METADATA.read_bytes()) != load(METADATA_RECEIPT)["sha256"]:
        raise ValueError("已有 SEC 元数据摘要变化")
    metadata = load(METADATA)
    parent = load(PARENT)
    names = parent["new_incidental_web_names_pending_entity_resolution"]
    if not set(ALIASES).issubset(names):
        raise ValueError("旁及名称与原曝光记录不符")
    _, registry = inventory()
    membership = sorted(
        (d.document_id, d.entity_key, registry.index()[d.document_id].split)
        for d in registry.roster.documents
    )
    protected = {entity for _, entity, split in membership if split == "holdout"}
    records = []
    for name, ticker in ALIASES.items():
        key, title = unique_entity(metadata, ticker)
        records.append(
            {
                "name_from_search": name,
                "ticker": ticker,
                "entity_key": key,
                "metadata_title": title,
                "protected_roster_entity": key in protected,
                "exposure_level": "incidental_search_excerpt_only",
                "full_body_opened": False,
                "exclude_entity_from_unseen": True,
                "unseen_eligible": False,
            }
        )
    unresolved = [name for name in names if name not in ALIASES]
    overlap = sorted({r["entity_key"] for r in records if r["protected_roster_entity"]})
    exclusions = dict(parent)
    exclusions.update(
        parent_exclusions_sha256=sha(PARENT.read_bytes()),
        exposed_entity_keys=sorted(
            set(parent["exposed_entity_keys"]) | {r["entity_key"] for r in records}
        ),
        new_incidental_web_names_pending_entity_resolution=unresolved,
        resolved_incidental_entities=records,
        previous_batch_protected_incidental_overlap=parent["protected_incidental_overlap"],
        protected_incidental_overlap=overlap,
        protected_overlap_action="排除后续未见资格，保留旧密封名册不改写；正式评测前由合格资料保管角色处理替换或重新冻结，不读取正文。",
        unresolved_entity_dependencies=parent["unresolved_entity_dependencies"] + unresolved,
    )
    return {
        "resolved": records,
        "unresolved": unresolved,
        "protected_overlap": overlap,
        "registry_membership_sha256": sha(
            json.dumps(membership, ensure_ascii=False, sort_keys=True).encode()
        ),
        "metadata_sha256": sha(METADATA.read_bytes()),
        "metadata_receipt_sha256": sha(METADATA_RECEIPT.read_bytes()),
        "parent_exclusions_sha256": sha(PARENT.read_bytes()),
        "new_full_bodies_opened": 0,
        "new_downloads": 0,
        "sealed_roster_modified": False,
        "unseen_report_qualification_complete": False,
    }, exclusions


if __name__ == "__main__":
    result, exclusions = build()
    save(BASE / "resolution.json", result)
    save(BASE / "exposure-exclusions.json", exclusions)
    print(
        {
            "resolved": len(result["resolved"]),
            "unresolved": len(result["unresolved"]),
            "protected_overlap": result["protected_overlap"],
            "new_body_reads": 0,
        }
    )
