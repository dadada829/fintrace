"""仅按已采纳收入边界给四个既有快照分带；不建立画像或同业白名单。"""

# 固定模块根先进入路径；标准输出仅报告最终状态。
# ruff: noqa: E402, T201

from __future__ import annotations

import hashlib
import json
import sys
from decimal import Decimal, localcontext
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
from app.diligence.contracts import SnapshotArtifact

CASES = {
    "S": "docs/review/2026-10-25-p5-r10-peer-admission-evidence/artifacts/S/snapshot.json",
    "OKTA": "docs/review/2026-10-25-p5-r10-peer-admission-evidence/artifacts/OKTA/snapshot.json",
    "CRWD": "docs/review/2026-10-25-p5-r10-peer-admission-evidence/artifacts/CRWD/snapshot.json",
    "RBRK": "docs/review/2026-10-25-p5-r10-admission-evidence/artifacts/snapshot.json",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def save(path, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError(f"冻结结果不一致：{path.name}")
    else:
        with path.open("xb") as stream:
            stream.write(raw)


def validate_policy(policy):
    if policy["version"] != "adr0063-a-v1" or policy["currency"] != "USD":
        raise ValueError("不支持其他政策或货币")
    if policy["candidate_tickers"] != ["CRWD", "S", "OKTA", "RBRK"] or (
        policy["target_development_reports"] != ["AAPL", "MSFT", "AMZN"]
        or not policy["rubrik_common_saas_profile_deferred"]
        or not policy["cross_category_requires_separate_evidence"]
    ):
        raise ValueError("本次决定不批准扩大候选或取消业务映射边界")
    if len(policy["six_principles"]) != 6 or policy["principle_lines_sha256"] != sha(
        "\n".join(policy["six_principles"]).encode()
    ):
        raise ValueError("六项原文原则绑定不符")
    expected = [
        ("0", "100000000", False),
        ("100000000", "1000000000", True),
        ("1000000000", "10000000000", True),
        ("10000000000", "100000000000", True),
        ("100000000000", None, True),
    ]
    actual = [(b["lower"], b["upper"], b["lower_inclusive"]) for b in policy["bands"]]
    if actual != expected or any(b["upper_inclusive"] for b in policy["bands"]):
        raise ValueError("规模边界偏离用户已采纳的 A 方案")
    labels = ["lt-100m", "100m-to-1b", "1b-to-10b", "10b-to-100b", "ge-100b"]
    if [b["label"] for b in policy["bands"]] != [
        "adr0063-a-v1:usd-revenue:" + label for label in labels
    ]:
        raise ValueError("规模标签偏离冻结的版本命名空间")
    if (
        policy["peer_minimum"] is not None
        or policy["peer_iqr_multiplier"] is not None
        or (policy["production_enabled"] or policy["company_profiles_approved"])
    ):
        raise ValueError("本次决定不批准统计参数、公司画像或生产")


def classify(revenue_usd, currency, policy):
    validate_policy(policy)
    if currency != "USD" or revenue_usd is None:
        return None
    if not isinstance(revenue_usd, Decimal):
        raise ValueError("规模收入只接受 Decimal，拒绝 float／int／bool")
    if not revenue_usd.is_finite() or revenue_usd <= 0:
        return None
    for band in policy["bands"]:
        lower = Decimal(band["lower"])
        if (revenue_usd >= lower if band["lower_inclusive"] else revenue_usd > lower) and (
            band["upper"] is None or revenue_usd < Decimal(band["upper"])
        ):
            return band["label"]
    raise ValueError("完整正收入边界出现空洞")


def assignment(ticker, artifact, policy):
    analysis = artifact.snapshot.analysis
    if (
        str(analysis.scope) != "consolidated"
        or analysis.currency != "USD"
        or (len(analysis.periods) != 1 or artifact.snapshot.gaps)
    ):
        raise ValueError("只接受既有合并 USD 无缺口单年度快照")
    period = analysis.periods[0]
    if (str(period.start), str(period.end), str(period.kind)) != (
        "2025-02-01",
        "2026-01-31",
        "duration",
    ):
        raise ValueError("不扩大到其他期间")
    facts = [
        f
        for f in artifact.snapshot.facts
        if f.metric_code == "total_revenue" and f.period == period
    ]
    if len(facts) != 1:
        raise ValueError("年度收入必须唯一")
    revenue = facts[0]
    if (
        revenue.currency,
        str(revenue.scope),
        revenue.source_authority,
        revenue.period_precision,
    ) != ("USD", "consolidated", "statement", "exact") or (revenue.unit, revenue.scale) not in {
        ("thousand", 1000),
        ("million", 1000000),
    }:
        raise ValueError("收入原值的主表、币种、期间或量级不合格")
    with localcontext() as context:
        context.prec = max(28, len(revenue.value.as_tuple().digits) + len(str(revenue.scale)))
        usd = revenue.value * revenue.scale
    label = classify(usd, revenue.currency, policy)
    return {
        "ticker": ticker,
        "entity_id": str(analysis.entity_id),
        "snapshot_sha256": artifact.snapshot_sha256,
        "period": period.model_dump(mode="json"),
        "source_fact_id": str(revenue.fact_id),
        "source_file_sha256": revenue.source.file_sha256,
        "source_doc_id": str(revenue.source.doc_id),
        "source_table_ordinal": revenue.source.table_ordinal,
        "source_cell": [revenue.source.row, revenue.source.col],
        "revenue_original": str(revenue.value),
        "scale": revenue.scale,
        "revenue_usd": str(usd),
        "policy_sha256": sha((BASE / "policy.json").read_bytes()),
        "candidate_size_band": label,
        "economic_group": None,
        "profile_receipt_issued": False,
        "business_peer_admitted": False,
        "annotation_actor": "codex-policy-application",
        "new_human_profile_approval": False,
    }


def build():
    policy = load(BASE / "policy.json")
    validate_policy(policy)
    response = load(BASE / "decision.json")
    if response["answer_exact"] != "采纳六原则＋A，限开发候选（推荐）" or not (
        response["six_principles_adopted"]
        and response["scheme"] == "A"
        and response["scope"] == "development_candidate_only"
    ):
        raise ValueError("缺少实际政策采纳或范围不符")
    if policy["decision_sha256"] != sha((BASE / "decision.json").read_bytes()):
        raise ValueError("政策没有绑定实际决定")
    bindings = load(BASE / "input-bindings.json")
    values = []
    for ticker, relative in CASES.items():
        raw = (ROOT / relative).read_bytes()
        if sha(raw) != bindings[relative]:
            raise ValueError("旧事实快照字节变化")
        artifact = SnapshotArtifact.model_validate_json(raw)
        values.append(assignment(ticker, artifact, policy))
    return values


if __name__ == "__main__":
    values = build()
    save(BASE / "size-assignments.json", values)
    print("已采纳 A 政策的四项规模归属完成；不批准画像、集团、统计参数或生产")
