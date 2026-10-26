"""汇合已采纳政策及四案来源，生成不具备运行资格的逐公司画像准备材料。"""

# 固定目录先进入模块搜索路径；标准输出只含最终计数。
# ruff: noqa: T201

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collect_metadata import BASE, ROOT, load, save, sha

POLICY = ROOT / "docs/review/2026-10-26-p5-r10-policy-a-evidence"
BUSINESS = ROOT / "docs/review/2026-10-25-p5-r10-comparability-evidence/source-mapping.json"
CONTROL = ROOT / "docs/review/2026-10-26-p5-r10-control-evidence/source-records.json"
DESCRIPTIONS = {
    "S": "Singularity 安全平台订阅／支持及用量安排；当前年度服务与库存影响尚不能独立量化",
    "OKTA": "Okta／Auth0 托管身份平台订阅与专业服务；跨安全类别及服务成本影响需复核",
    "CRWD": "Falcon 端点／云／身份等平台订阅与事件响应服务；跨类别及服务组合成本需复核",
    "RBRK": "托管／混合 RSC、传统期限许可、重大权利和设备／服务；共同 SaaS 画像依已采纳原则暂缓",
}
SPECIFIC_GAPS = {
    "S": ["current_year_service_inventory_impact_unbounded"],
    "OKTA": ["cross_category_and_service_cost_mapping_not_reviewed"],
    "CRWD": ["cross_category_and_service_cost_mapping_not_reviewed"],
    "RBRK": [
        "common_saas_profile_deferred_by_adopted_policy",
        "term_license_material_rights_cost_split_missing",
    ],
}


def validate(record):
    if (
        record["runtime_profile"] is not None
        or record["profile_receipt"] is not None
        or (
            record["business_peer_admitted"]
            or record["economic_group_verified"]
            or record["new_human_profile_approval"]
        )
    ):
        raise ValueError("规模与来源补证不能自动批准完整画像")
    if (
        not record["blocking_reasons"]
        or record["candidate_profile_fields"]["economic_group"] is not None
    ):
        raise ValueError("不得隐去实际集团与复核缺口")
    if record["candidate_profile_fields"]["available_on"] is not None:
        raise ValueError("未完成完整命题来源选择前，不以元数据日期猜画像可得日")


def build():
    policy = load(POLICY / "policy.json")
    decision = load(POLICY / "decision.json")
    if (
        policy["version"] != "adr0063-a-v1"
        or decision["scheme"] != "A"
        or not decision["six_principles_adopted"]
    ):
        raise ValueError("未采纳预期政策")
    sizes = load(POLICY / "size-assignments.json")
    business = load(BUSINESS)["claims"]
    controls = load(CONTROL)
    metadata = load(BASE / "filing-metadata.json")
    records = []
    for size in sizes:
        ticker = size["ticker"]
        claims = [c for c in business if c["ticker"] == ticker]
        related = [c for c in controls if c["ticker"] == ticker]
        if (
            not claims
            or not related
            or any(c["source_sha256"] != size["source_file_sha256"] for c in claims + related)
        ):
            raise ValueError("业务／控制来源未绑定同一冻结原件")
        filing = metadata[ticker]
        record = {
            "ticker": ticker,
            "status": "profile_preparation_not_runtime_admitted",
            "policy_version": policy["version"],
            "policy_sha256": sha((POLICY / "policy.json").read_bytes()),
            "source_file_sha256": size["source_file_sha256"],
            "entity_id": size["entity_id"],
            "candidate_profile_fields": {
                "economic_group": None,
                "industry": None,
                "industry_version": None,
                "accounting_standard": "US_GAAP",
                "business_model": None,
                "available_on": None,
                "candidate_size_band": size["candidate_size_band"],
            },
            "business_description_candidate": DESCRIPTIONS[ticker],
            "business_source_claims": claims,
            "control_source_claims": related,
            "size_assignment": size,
            "filing_metadata": filing,
            "availability_note": (
                "年报申报日、DEF14A报告日期、持股基准日和原PDF字节可得性分开；"
                "不以元数据自动填完整画像可得日"
            ),
            "blocking_reasons": [
                *SPECIFIC_GAPS[ticker],
                "ultimate_control_group_not_verified",
                "independent_business_cost_profile_review_missing",
                "complete_profile_source_availability_binding_pending",
            ],
            "runtime_profile": None,
            "profile_receipt": None,
            "business_peer_admitted": False,
            "economic_group_verified": False,
            "new_human_profile_approval": False,
            "annotation_actor": "codex-profile-preparation",
            "current_annual_numeric_input_complete": True,
            "technical_size_assignment_complete": True,
            "remaining_proxy_body_work": bool(filing.get("proxy_candidates")),
        }
        validate(record)
        records.append(record)
    return records


if __name__ == "__main__":
    records = build()
    save(BASE / "profile-dossiers.json", records)
    save(
        BASE / "input-bindings.json",
        {
            p.relative_to(ROOT).as_posix(): sha(p.read_bytes())
            for p in [
                POLICY / "policy.json",
                POLICY / "decision.json",
                POLICY / "size-assignments.json",
                BUSINESS,
                CONTROL,
                BASE / "filing-metadata.json",
            ]
        },
    )
    print("四案画像准备材料与真实来源汇合完成；完整画像／回执及业务同业准入仍为 0")
