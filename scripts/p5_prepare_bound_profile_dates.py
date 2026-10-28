"""复用冻结来源公开日期与已采纳规模归属，保留未知业务字段。"""

from __future__ import annotations

import gzip
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.inputs import DiligenceInputs


def prepare(*, verify=False):
    base = ROOT / "docs/review/2026-10-29-p5-r10-profile-availability-evidence"
    base.mkdir(exist_ok=True)
    if (base / "summary.json").exists() and not verify:
        raise ValueError("不得覆盖已冻结准备结果")
    runtime = ROOT / "docs/review/2026-10-28-p5-r10-profile-v3-primary-evidence"
    data = json.loads((runtime / "inputs.json").read_bytes())
    evidence = json.loads((runtime / "evidence-content.json").read_bytes())
    control = ROOT / "docs/review/2026-10-28-p5-r10-control-review-evidence"
    manifest = json.loads((control / "evidence-manifest.json").read_bytes())
    dates = {}
    for name in ("source-catalog.json", "ownership-timeline.json"):
        raw = (control / name).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest != manifest[name]:
            raise ValueError("来源日期元数据偏离原冻结清单")
        for row in json.loads(raw):
            key = ("ownership:" if name == "ownership-timeline.json" else "") + row["key"]
            dates[key] = (row, digest)
    source_plan = json.loads(
        (
            ROOT / "docs/review/2026-10-28-p5-r10-profile-runtime-evidence/source-plan.json"
        ).read_bytes()
    )
    originals = {r["key"]: r for r in source_plan["sources"]}
    assignments = json.loads(
        (
            ROOT / "docs/review/2026-10-26-p5-r10-policy-a-evidence/size-assignments.json"
        ).read_bytes()
    )
    pairs = [
        (data["target"], data["target_profile"]),
        *[(p["snapshot"], p["profile"]) for p in data["peers"]],
    ]
    business = []
    bound = 0
    for snapshot, profile in pairs:
        bundle = profile["evidence_bundle"]
        assignment = next(r for r in assignments if r["entity_id"] == bundle["entity_id"])
        if snapshot["snapshot_sha256"] != assignment["snapshot_sha256"] or assignment[
            "source_fact_id"
        ] not in {f["fact_id"] for f in snapshot["snapshot"]["facts"]}:
            raise ValueError("规模归属不属于实际冻结快照及收入事实")
        profile["size_band"] = assignment["candidate_size_band"]
        for source in bundle["sources"]:
            key = source["requirement"]["key"]
            if key not in dates:
                continue
            row, metadata_sha = dates[key]
            expected = source["requirement"]["file_sha256"]
            archived = gzip.decompress((ROOT / originals[key]["archive"]).read_bytes())
            if row["source_sha256"] != expected or hashlib.sha256(archived).hexdigest() != expected:
                raise ValueError("日期元数据未对应同一原件字节")
            proof = {
                "source_key": key,
                "file_sha256": expected,
                "published_on": row["filing_date"],
                "metadata_file_sha256": metadata_sha,
                "metadata_file": str(
                    (
                        control
                        / (
                            "ownership-timeline.json"
                            if key.startswith("ownership:")
                            else "source-catalog.json"
                        )
                    ).relative_to(ROOT)
                ),
                "record": row,
                "scope": "filing_publication_not_group_effectiveness",
            }
            text = json.dumps(proof, ensure_ascii=False, sort_keys=True)
            digest = hashlib.sha256(text.encode()).hexdigest()
            evidence[digest] = text
            source.update(published_on=row["filing_date"], publication_evidence_sha256=digest)
            if row.get("event_date"):
                source["event_on"] = row["event_date"]
            bound += 1
        business.append(
            {
                "ticker": assignment["ticker"],
                "entity_id": bundle["entity_id"],
                "size_band": profile["size_band"],
                "economic_group": None,
                "industry": None,
                "business_model": None,
                "complete_profile_review": None,
                "human_verified": False,
                "financial_peer_admitted": False,
            }
        )
    inputs = DiligenceInputs.model_validate(data)
    summary = {
        "supplementary_dates_bound": bound,
        "main_financial_dates_known": sum(
            p["evidence_bundle"]["sources"][-1].get("published_on") is not None for _, p in pairs
        ),
        "real_size_assignments": len(business),
        "remaining_profile_gaps": len(inputs.profile_gaps()),
        "financial_approvals": 0,
        "new_gold": 0,
        "database_writes": 0,
        "model_calls": 0,
        "scope": "prepared_followup_input_not_yet_registered_or_business_approved",
        "input_sha256": inputs.sha256,
    }
    # 按用途查找主原件，不依赖序列化来源顺序。
    summary["main_financial_dates_known"] = sum(
        next(
            s
            for s in p["evidence_bundle"]["sources"]
            if s["requirement"]["key"] == p["evidence_bundle"]["primary_source_key"]
        ).get("published_on")
        is not None
        for _, p in pairs
    )
    for name, value in (
        ("inputs.json", inputs.model_dump(mode="json")),
        ("evidence-content.json", evidence),
        ("business-profile-drafts.json", business),
        ("summary.json", summary),
    ):
        content = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
        if verify:
            if (base / name).read_text(encoding="utf-8") != content:
                raise ValueError("后继准备内容与冻结结果不一致")
        else:
            (base / name).write_text(content, encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    prepare(verify="--verify-existing" in sys.argv)
