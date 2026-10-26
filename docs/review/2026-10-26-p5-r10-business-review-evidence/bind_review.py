"""绑定实际四命题意见，生成后继画像材料与控制细节；不构造运行回执。"""
# ruff: noqa: T201

import copy
import hashlib
import json
import re
from pathlib import Path

import pymupdf

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
MIX = ROOT / "docs/review/2026-10-26-p5-r10-service-mix-evidence"
PREP = ROOT / "docs/review/2026-10-26-p5-r10-profile-preparation-evidence"
CONTROL = ROOT / "docs/review/2026-10-26-p5-r10-control-evidence"
QUESTION = "request_user_input_async:call_10d1512648d340dd910b344f0ebcd1a9"
IDS = ("O1", "O2", "C1", "C2")


def load(path):
    return json.loads(path.read_bytes())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("冻结复核证据变化：" + path.name)
    else:
        with path.open("xb") as stream:
            stream.write(raw)


def validate_decision(decision):
    if (
        decision["question_reference"] != QUESTION
        or decision["answer_exact"] != "可接受 已核对原文"
    ):
        raise ValueError("实际问题或原文判断不匹配")
    if (
        decision["actor"] != "user"
        or decision["applies_to_proposition_ids"] != list(IDS)
        or decision["decision_events"] != 1
    ):
        raise ValueError("命题范围或独立事件计数变化")
    if any(
        decision[k]
        for k in (
            "full_profiles_approved",
            "economic_groups_approved",
            "statistics_approved",
            "production_approved",
            "new_gold",
        )
    ):
        raise ValueError("具体命题意见不能扩展批准范围")


def checked_inputs():
    for relative, digest in load(BASE / "input-bindings.json").items():
        if sha((ROOT / relative).read_bytes()) != digest:
            raise ValueError("原件或前继证据变化：" + relative)


def receipts(decision):
    validate_decision(decision)
    card = (MIX / "review.md").read_text(encoding="utf-8")
    sources = load(MIX / "source-cells.json")
    results = []
    for identifier in IDS:
        matches = re.findall(rf"^- {identifier}：(.+)$", card, re.M)
        if len(matches) != 1:
            raise ValueError("复核卡命题不唯一")
        ticker = "OKTA" if identifier.startswith("O") else "CRWD"
        source = next(s for s in sources if s["ticker"] == ticker)
        results.append(
            {
                "proposition_id": identifier,
                "ticker": ticker,
                "proposition_exact": matches[0],
                "judgment": "可接受",
                "review_basis": "已核对原文",
                "actor": "user",
                "question_reference": QUESTION,
                "shared_decision_sha256": sha((BASE / "decision.json").read_bytes()),
                "review_card_sha256": sha((MIX / "review.md").read_bytes()),
                "source_file_sha256": source["source_sha256"],
                "scope": "business_category_development_candidate_only"
                if identifier.endswith("1")
                else "disclosed_service_mix_with_consolidated_gaap_unchanged",
                "runtime_review_receipt": False,
                "full_profile_approved": False,
            }
        )
    return results


def successor(records):
    if records != receipts(load(BASE / "decision.json")):
        raise ValueError("后继只能采用本次实际答复绑定的完整命题")
    dossiers = copy.deepcopy(load(PREP / "profile-dossiers.json"))
    for dossier in dossiers:
        relevant = [r for r in records if r["ticker"] == dossier["ticker"]]
        dossier["business_cost_proposition_reviews"] = relevant
        dossier["independent_business_cost_propositions_reviewed"] = bool(relevant)
        if relevant:
            if {r["proposition_id"] for r in relevant} != (
                {"O1", "O2"} if dossier["ticker"] == "OKTA" else {"C1", "C2"}
            ):
                raise ValueError("逐公司复核不完整")
            dossier["blocking_reasons"] = [
                reason
                for reason in dossier["blocking_reasons"]
                if reason
                not in {
                    "cross_category_and_service_cost_mapping_not_reviewed",
                    "independent_business_cost_profile_review_missing",
                }
            ]
            dossier["blocking_reasons"].append(
                "complete_profile_review_after_control_and_availability_pending"
            )
            dossier["reviewed_candidate_business_category_label"] = "企业安全 SaaS 平台订阅"
            dossier["business_description_candidate"] += (
                "；业务类别及所披露服务组合边界已获本卡具体意见，完整画像仍待核验"
            )
        if (
            dossier["runtime_profile"] is not None
            or dossier["profile_receipt"] is not None
            or dossier["economic_group_verified"]
            or dossier["business_peer_admitted"]
            or dossier["new_human_profile_approval"]
        ):
            raise ValueError("不得构造完整画像或放行业务同业")
        if (
            dossier["candidate_profile_fields"]["economic_group"] is not None
            or dossier["candidate_profile_fields"]["available_on"] is not None
        ):
            raise ValueError("集团及完整画像可得日仍缺")
    return dossiers


def control_detail():
    dossier = next(d for d in load(PREP / "profile-dossiers.json") if d["ticker"] == "OKTA")
    source = dossier["control_source_claims"][0]["source_path"]
    with pymupdf.open(ROOT / source) as document:
        text = document[73].get_text()
        normalized = " ".join(text.split())
        anchors = [
            "128,247",
            "McKinnon Irrevocable Trust",
            "Mr. McKinnon has no voting and dispositive power",
            "sole member of the investment committee",
        ]
        if any(anchor not in normalized for anchor in anchors):
            raise ValueError("信托表决权限定未核对到完整原文")
        blocks = [
            {
                "page": 74,
                "layout_block_index": i,
                "bbox": [str(v) for v in block[:4]],
                "text_sha256": sha(block[4].encode()),
            }
            for i, block in enumerate(document[73].get_text("blocks"))
            if "128,247" in block[4] or "no voting and dispositive" in block[4]
        ]
    if not blocks:
        raise ValueError("信托控制原块缺失")
    return {
        "ticker": "OKTA",
        "source_path": source,
        "source_sha256": dossier["source_file_sha256"],
        "ownership_table_as_of": "2026-04-01",
        "fiscal_end": "2026-01-31",
        "page": 74,
        "page_text_sha256": sha(text.encode()),
        "blocks": blocks,
        "finding": (
            "持股表的受益所有权不等于本人拥有全部表决权：脚注13所列128,247股Class B由"
            "McKinnon Irrevocable Trust持有，配偶以投资委员会唯一成员身份有表决和处置权，"
            "原文明确McKinnon本人对此无表决和处置权。不能将列示的受益持股全部归入"
            "单一实际票权或据此认定最终控制。"
        ),
        "annotation_actor": "codex",
        "human_control_review": False,
        "ultimate_control_verified": False,
        "economic_group": None,
        "availability_inferred_from_ownership_date": False,
    }


if __name__ == "__main__":
    checked_inputs()
    records = receipts(load(BASE / "decision.json"))
    save(BASE / "proposition-reviews.json", records)
    save(BASE / "profile-dossiers.json", successor(records))
    save(BASE / "control-detail.json", control_detail())
    print("1实际答复事件绑定4命题；两案业务成本意见完成，4完整画像仍未准入")
