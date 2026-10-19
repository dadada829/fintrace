"""保存用户授权采用的助手复核，责任归属与独立 gold 分开。"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from decimal import Decimal
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p3_public_corpus import inventory, verified_bytes
from scripts.p5_development_data import json_bytes, write_new

PACKET = ROOT / "docs/evaluation/p5/development-expansion-v3"
BATCH = PACKET / "batches/r06-direction-v1"
OUT = PACKET / "reviews/assisted/round-001"
AUTHORIZATION = "你帮我复核一下就可以了可以计入我的复核"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def frozen_files(directory):
    raw = (directory / "manifest.json").read_bytes()
    for name, digest in json.loads(raw)["files"].items():
        if sha((directory / name).read_bytes()) != digest:
            raise ValueError("冻结证据摘要不一致")
    return sha(raw)


def build_payloads():
    batch_sha = frozen_files(BATCH)
    frozen_files(PACKET)
    candidates = {
        c["case_id"]: c
        for c in map(json.loads, (PACKET / "candidates.jsonl").read_bytes().splitlines())
    }
    sources, _ = inventory()
    sources = {s.document.source_sha256: s for s in sources}
    source_rows = {}
    records = []
    cases = json.loads((BATCH / "cases.json").read_bytes())
    if [c["display_id"] for c in cases] != ["I1", "I2", "I3"]:
        raise ValueError("授权范围仅为 I1～I3")
    for case in cases:
        candidate = candidates[case["case_id"]]
        canonical = json.dumps(candidate, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        if (
            sha(canonical.encode()) != case["candidate_sha256"]
            or candidate["source_sha256"] != case["source_sha256"]
            or candidate["period"] != case["period"]
        ):
            raise ValueError("案例与冻结候选身份不一致")
        digest = case["source_sha256"]
        if digest not in source_rows:
            raw = verified_bytes(sources[digest]).decode("utf-8")
            source_rows[digest] = [
                (
                    sha(row.encode()),
                    " ".join(unescape(re.sub("<[^>]+>", " ", row)).split()),
                )
                for row in re.findall(r"<tr\b[^>]*>.*?</tr>", raw, flags=re.IGNORECASE | re.DOTALL)
            ]
        facts = case["facts"]
        evidence = {}
        for kind in ("revenue", "cfo"):
            prior, current = [facts[f"{p}_{kind}"] for p in ("prior", "current")]
            for fact, period in (
                (prior, case["prior_period"]),
                (current, case["period"]),
            ):
                if fact["period"] != period or fact["source"]["file_sha256"] != digest:
                    raise ValueError("源格期间或原件身份不一致")
            amounts = [f"{Decimal(f['value']):,}" for f in (current, prior)]
            matches = [
                {"row_html_sha256": h, "row_text": text}
                for h, text in source_rows[digest]
                if current["label"] in text and all(a in text.split() for a in amounts)
            ]
            if not matches:
                raise ValueError("原年报未找到同时包含两期金额的对应行")
            evidence[kind] = matches
        a, b, x, y = [
            Decimal(facts[k]["value"])
            for k in ("prior_revenue", "current_revenue", "prior_cfo", "current_cfo")
        ]
        if a <= 0 or x <= 0:
            raise ValueError("非正基数不能套用本批增长率")
        revenue, cfo = (b - a) / a, (y - x) / x
        if revenue != Decimal(case["revenue_growth"]) or cfo != Decimal(case["cfo_growth"]):
            raise ValueError("增速与冻结材料不一致")
        if revenue >= cfo:
            raise ValueError("本次已核算三项均为经营现金流增长更快")
        records.append(
            {
                "case_id": case["case_id"],
                "display_id": case["display_id"],
                "candidate_sha256": case["candidate_sha256"],
                "source_sha256": digest,
                "source_url": case["source_url"],
                "batch_manifest_sha256": batch_sha,
                "case_evidence_sha256": sha(json_bytes(case)),
                "review_actor": "codex",
                "annotation_actor": candidate["annotation_actor"],
                "accepted_by": "user",
                "authorization_exact": AUTHORIZATION,
                "source_consistency": "consistent",
                "original_rows": evidence,
                "revenue_growth": str(revenue),
                "cfo_growth": str(cfo),
                "directional_judgment": "not_observed",
                "review_label": False,
                "independent_review": False,
                "is_independent_gold": False,
                "runtime_period_policy_admitted": False,
            }
        )
    summary = {
        "schema_version": "p5-user-adopted-assistant-review-v1",
        "date_local": "2026-10-19",
        "timezone": "Asia/Shanghai",
        "assistant_reviewed_cases": len(records),
        "user_adopted_negative_labels": len(records),
        "independent_gold_added": 0,
        "model_send_attempts": 0,
    }
    progress_raw = (PACKET / "reviews/round-012/progress.json").read_bytes()
    progress = json.loads(progress_raw)
    independent_ids = set()
    for name in progress["included_rounds"]:
        data = json.loads((PACKET / "reviews" / name / "review.json").read_bytes())
        independent_ids.update(r["case_id"] for r in (data if isinstance(data, list) else [data]))
    if independent_ids & {r["case_id"] for r in records}:
        raise ValueError("同一案例不能重复计入助手与独立复核")
    summary.update(
        independent_progress_reference="reviews/round-012/progress.json",
        independent_progress_sha256=sha(progress_raw),
        independently_reviewed_cases=progress["independently_reviewed_cases"],
        independent_gold_cases=progress["usable_rule_gold_cases"],
        total_reviewed_cases=len(independent_ids) + len(records),
        cases_without_any_review=len(candidates) - len(independent_ids) - len(records),
        cases_without_independent_review=len(candidates) - len(independent_ids),
        cases_without_independent_gold=progress["pending_rule_gold_cases"],
    )
    return {"review.json": json_bytes(records), "summary.json": json_bytes(summary)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    payloads = build_payloads()
    for name, raw in payloads.items():
        if args.verify_only:
            if (OUT / name).read_bytes() != raw:
                raise ValueError("助手复核记录与重新核算的证据不一致")
        else:
            write_new(OUT / name, raw)
    print(payloads["summary.json"].decode(), end="")


if __name__ == "__main__":
    main()
