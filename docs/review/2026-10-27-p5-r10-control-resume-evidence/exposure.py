"""只用缓存SEC名称元数据保守排除旁及实体，不读保护正文或修改密封名册。"""

# ruff: noqa: E402, T201
import copy
import json
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
sys.path.insert(0, str(BASE))
from build import old_module, sources
from scripts.p3_public_corpus import inventory


def words(text):
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def canonical_name(title):
    name = words(title)
    name = re.sub(r"^(?:the )", "", name)
    while re.search(
        r" (?:inc|incorporated|corp|corporation|co|company|ltd|limited|plc|llc)$", name
    ):
        name = name.rsplit(" ", 1)[0]
    return name


def build():
    helper = old_module()
    helper.guard()
    parent = (
        ROOT / "docs/review/2026-10-26-p5-r10-exposure-resolution-evidence/exposure-exclusions.json"
    )
    metadata_path = ROOT / "backend/var/p5-r12-cvx-timing-20261026/company-tickers.json"
    receipt = (
        ROOT / "docs/review/2026-10-26-p5-r12-cvx-timing-evidence/exposure-metadata-receipt.json"
    )
    metadata = helper.load(metadata_path)
    if helper.sha(metadata_path.read_bytes()) != helper.load(receipt)["sha256"]:
        raise ValueError("缓存SEC名称元数据摘要变化")
    _, plan = inventory()
    protected = {
        d.entity_key
        for d in plan.roster.documents
        if plan.index()[d.document_id].split == "holdout"
    }
    parent_data = helper.load(parent)
    excluded = set(parent_data["exposed_entity_keys"])
    targets = set(helper.ROSTER.values())
    texts = {ticker: " " + words(source["text"]) + " " for ticker, source in sources().items()}
    wordsets = {ticker: set(text.split()) for ticker, text in texts.items()}
    matches = []
    for row in metadata.values():
        name = canonical_name(row["title"])
        tokens = name.split()
        if not tokens or (len(tokens) == 1 and len(name) < 6):
            continue
        appearances = [
            ticker
            for ticker, text in texts.items()
            if tokens[0] in wordsets[ticker] and " " + name + " " in text
        ]
        cik = str(row["cik_str"])
        if not appearances or cik in targets:
            continue
        matches.append(
            {
                "entity_key": cik,
                "ticker": row["ticker"],
                "metadata_title": row["title"],
                "normalized_exact_phrase": name,
                "source_tickers": appearances,
                "protected_roster_entity": cik in protected,
                "already_excluded": cik in excluded,
                "full_body_of_incidental_entity_opened": False,
                "exclude_from_future_unseen": True,
            }
        )
    keys = {row["entity_key"] for row in matches}
    result = copy.deepcopy(parent_data)
    overlap = set(parent_data["protected_incidental_overlap"]) | (keys & protected)
    result.update(
        exposed_entity_keys=sorted(excluded | keys),
        protected_incidental_overlap=sorted(overlap),
        local_document_count=64,
        local_report_families=48,
        parent_counting_boundary=parent_data["counting_boundary"],
        counting_boundary="64/48为有摘要原件及其家族；名称命中仅作实体保守排除，不增加独立样本。",
        previous_batch_protected_incidental_overlap=parent_data["protected_incidental_overlap"],
        parent_new_incidental_excerpt_entity_keys=parent_data["new_incidental_excerpt_entity_keys"],
        new_incidental_excerpt_entity_keys=sorted(keys - excluded),
        parent_web_only_target_exposure=parent_data["new_web_only_target_exposure"],
        new_web_only_target_exposure=[],
        historical_unarchived_variants=[
            "CRWD发行人代理PDF旧403仍保留；新增SEC HTML不声明PDF字节等价"
        ],
        new_original_files=4,
        new_proxy_reference_entity_matches=matches,
        proxy_reference_scan_complete=False,
        proxy_reference_scan_boundary="仅缓存官方名称的完整规范词组匹配；不含模糊别名或未上市实体穷举，未命中不得视为未见证明。",
        sealed_roster_modified=False,
        parent_exclusions_sha256=helper.sha(parent.read_bytes()),
    )
    return result, {
        "matches": len(matches),
        "new_entity_exclusions": len(keys - excluded),
        "matched_protected_entities": sorted(keys & protected),
        "all_protected_overlap": sorted(overlap),
        "matched_protected_count": len(keys & protected),
        "protected_overlap_count": len(overlap),
        "metadata_sha256": helper.sha(metadata_path.read_bytes()),
        "new_incidental_full_bodies_opened": 0,
        "sealed_roster_modified": False,
        "unseen_qualification_complete": False,
    }


if __name__ == "__main__":
    excluded, summary = build()
    helper = old_module()
    helper.save(BASE / "exposure-exclusions.json", excluded)
    helper.save(BASE / "exposure-summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False))
