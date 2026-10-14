"""材料化已获用户采纳的准确性优先政策；原 v1 与八项实际绑定保持原样。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.p3_adopted_protocol import load_adopted, policy
from scripts.p3_gold_contract import canonical_sha256, content_sha256
from scripts.p3_protocol_contract import AccuracyFirstGates
from scripts.p3_split_gold import write_new


def adopt(output: Path) -> AccuracyFirstGates:
    parent = ROOT / "docs/evaluation/p3/protocol-adopted-v1"
    load_adopted(parent / "gates.json")
    draft = ROOT / "docs/evaluation/p3/accuracy-first-revision-v1.md"
    review = json.loads((draft.parent / "accuracy-first-revision-v1-review.json").read_bytes())
    if (
        content_sha256(draft.read_bytes())
        != review["draft_sha256"][draft.relative_to(ROOT).as_posix()]
    ):
        raise ValueError("approved_proposal_drift")
    data = json.loads((parent / "gates.json").read_bytes())
    data.update(protocol="lexical-ab-gates-v2-accuracy-first", date="2026-10-14")
    data["draft_version"] = "0.4-adopted-v2-accuracy-first"
    data["performance"]["whole_latency_policy"] = "report_target"
    receipt = {
        "schema_version": "p3-protocol-adoption-v2",
        "adopted_by": "project_owner",
        "date": "2026-10-14",
        "authorization_quote": "采纳你的草案然后开始公开准确性预验收",
        "authorization_source": "current_user_instruction",
        "proposal_sha256": content_sha256(draft.read_bytes()),
        "parent_gates_sha256": content_sha256((parent / "gates.json").read_bytes()),
        "parent_adoption_sha256": content_sha256((parent / "adoption.json").read_bytes()),
        "policy_sha256": canonical_sha256(policy(data)),
        "thresholds_or_experiment_policy_changed": True,
        "scope": "accuracy_first_whole_latency_reporting_only",
        "formal_acceptance": False,
    }
    output.mkdir(parents=True, exist_ok=False)
    write_new(output / "adoption.json", receipt)
    data["adoption"]["record_sha256"] = content_sha256((output / "adoption.json").read_bytes())
    AccuracyFirstGates.model_validate(data)
    write_new(output / "gates.json", data)
    write_new(output / "gates.schema.json", AccuracyFirstGates.model_json_schema())
    text = (
        "# P3 协议采纳 v2：准确性优先\n\n"
        "2026-10-14，负责人指示‘采纳你的草案然后开始公开准确性预验收’。\n"
        "据此采纳 ../accuracy-first-revision-v1.md；原草案、v1 与原 13s 失败保留。\n\n"
        "唯一政策变化：全链 p95 的 13,000ms 为必须报告的目标，不再阻断验收。\n"
        "全部质量、校准、可靠性、50ms、相对性能和正式资格门保持。\n"
        "模型与候选不变；正式八项绑定仍缺 8 项，未签正式通过。\n"
        "新批次分别报告质量、可靠性、词法预算、全链目标和正式资格，不能重判旧轮。\n"
    )
    (output / "protocol.md").write_bytes(text.encode("utf-8"))
    write_new(
        output / "files.sha256.json",
        {
            n: content_sha256((output / n).read_bytes())
            for n in ("adoption.json", "gates.json", "gates.schema.json", "protocol.md")
        },
    )
    adopted = load_adopted(output / "gates.json")
    if not isinstance(adopted, AccuracyFirstGates):
        raise ValueError("accuracy_first_version_not_loaded")
    return adopted


if __name__ == "__main__":
    result = adopt(ROOT / "docs/evaluation/p3/protocol-adopted-v2")
    print(
        json.dumps(
            {
                "status": result.status,
                "missing": result.readiness(require_bindings=True),
                "formal_acceptance": False,
            },
            ensure_ascii=False,
        )
    )
