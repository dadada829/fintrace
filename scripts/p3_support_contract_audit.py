"""零调用核验全部冻结Train输入保真及已保存方向证书；不是新模型准确性验收。"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p3_corpus_guard import file_sha
from scripts.p3_gold_contract import canonical_sha256
from scripts.p3_lexical_cost_probe import archive_source
from scripts.p3_split_gold import write_new
from scripts.p3_support_certificates import certificate_score, validate_certificate
from scripts.p3_support_contract import CONTRACT_SYSTEM, isolated_input, response_schema
from scripts.p3_support_relations import qualify_foundry_direction
from scripts.p3_support_semantic_audit import frozen_run, original_train_row
from scripts.p3_support_verification_probe import project_model_input


def audit_inputs(plans: list[dict], baseline: Path) -> dict:
    counters, records = Counter(), []
    for index, plan in enumerate(plans):
        original_train_row(plan, baseline)
        if not plan["model_input"]["requirements"]:
            counters["numeric_bypass"] += 1
            continue
        old = project_model_input(plan["bundle"], plan["model_input"]["constraints"])
        view = isolated_input(old)
        schema = response_schema(view)
        restored = copy.deepcopy(view["items"])
        for item in restored:
            for fragment in item["fragments"]:
                fragment.pop("source_id")
                counters["source_fragments"] += 1
                counters["locators"] += len(fragment["locators"])
        if restored != old["items"]:
            raise ValueError("support_contract_audit_source_projection_changed")
        counters["text_windows"] += 1
        counters["composite_text_isolated"] += view["query"] != old["query"]
        records.append(
            {
                "index": index,
                "query_id": plan["query_id"],
                "path": plan["path"],
                "split": "train",
                "sample_file": plan["sample_file"],
                "sample_sha256": plan["sample_sha256"],
                "input_sha256": view["input_sha256"],
                "schema_sha256": canonical_sha256(schema),
                "input_bytes": len(json.dumps(view, ensure_ascii=False).encode()),
                "source_fragments": sum(len(i["fragments"]) for i in view["items"]),
                "original_item_context_and_all_aliases_preserved": True,
            }
        )
    if len(plans) != 372 or counters["text_windows"] != 360 or counters["numeric_bypass"] != 12:
        raise ValueError("support_contract_audit_train_population_changed")
    return {"counts": dict(counters), "inputs": records}


def audit_direction(plans: list[dict], directory: Path) -> dict:
    """仅回读通过旧严格校验的证书；不改变失败或生成新模型响应。"""
    rows, counters = [], Counter()
    for index, plan in enumerate(plans):
        before = json.loads((directory / "samples" / f"{index:03d}.json").read_bytes())
        if before["status"] != "executed":
            counters["original_failure_unchanged"] += 1
            continue
        result = validate_certificate(plan["bundle"], before["response"])
        query = isolated_input(
            project_model_input(plan["bundle"], plan["model_input"]["constraints"])
        )["query"]
        qualified, receipt = qualify_foundry_direction(query, plan["bundle"], result)
        counters["old_valid_certificates_checked"] += 1
        counters["direction_rule_applicable"] += receipt["applied"]
        counters["decision_changed"] += qualified.decision != result.decision
        rows.append(
            {
                "index": index,
                "query_id": plan["query_id"],
                "path": plan["path"],
                "model_decision": result.decision,
                "qualified_decision": qualified.decision,
                "receipt": receipt,
                "raw_response_sha256": canonical_sha256(before["response"]),
                "qualified_response": qualified.model_dump(),
                "native_score": plan["score"],
                "native_item_scores": plan["native_item_scores"],
                "qualified_certificate_score": certificate_score(
                    plan["bundle"], plan["path"], qualified
                ),
            }
        )
    return {
        "counts": dict(counters),
        "rows": rows,
        "new_model_contract_response_generated": False,
        "semantic_generalization_accepted": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    original = ROOT / "backend/var/p3-support-verification-train-v3"
    pro = ROOT / "backend/var/p3-support-model-pro-v1"
    frozen = [
        (d, frozen_run(d, prefix))
        for d, prefix in [(original, "support-verification-train-v3"), (pro, "support-model-pro")]
    ]
    original_plans = json.loads((original / "plan.json").read_bytes())["cases"]
    pro_plans = json.loads((pro / "plan.json").read_bytes())["cases"]
    baseline = ROOT / "backend/var/p3-public-calibration-measurement-v2"
    for plan in pro_plans:
        original_train_row({**plan, "support_label": plan["base_support_label"]}, baseline)
    args.output.mkdir(parents=True, exist_ok=False)
    code = archive_source(args.output)
    inputs = audit_inputs(original_plans, baseline)
    direction = audit_direction(pro_plans, pro)
    # 在同家族已有实际采购证书检查误拒，不能称为新家族泛化。
    positive_rows = []
    for index, plan in enumerate(original_plans):
        query = plan["model_input"]["query"]
        if "Intel" not in query or "foundry capacity" not in query or plan["support_label"] != 1:
            continue
        row = json.loads((original / "samples" / f"{index:03d}.json").read_bytes())
        raw = validate_certificate(plan["bundle"], row["response"])
        qualified, receipt = qualify_foundry_direction(query, plan["bundle"], raw)
        positive_rows.append(
            {
                "index": index,
                "query_id": plan["query_id"],
                "path": plan["path"],
                "before": raw.decision,
                "after": qualified.decision,
                "receipt": receipt,
            }
        )
    write_new(args.output / "inputs-manifest.json", inputs)
    write_new(args.output / "direction-certificate-audit.json", direction)
    write_new(args.output / "same-family-positive-certificates.json", {"rows": positive_rows})
    write_new(
        args.output / "new-contract.json",
        {
            "system": CONTRACT_SYSTEM,
            "example_schema": response_schema(
                isolated_input(
                    project_model_input(
                        pro_plans[22]["bundle"], pro_plans[22]["model_input"]["constraints"]
                    )
                )
            ),
            "new_model_calls": 0,
            "production_default_changed": False,
        },
    )
    for directory, manifest in frozen:
        if any(file_sha(directory / n) != digest for n, digest in manifest.items()):
            raise ValueError("support_contract_audit_frozen_source_changed")
    for plan in original_plans:
        original_train_row(plan, baseline)
    if any(file_sha(ROOT / r["path"]) != r["sha256"] for r in code):
        raise ValueError("support_contract_audit_code_changed")
    write_new(
        args.output / "summary.json",
        {
            "input_counts": inputs["counts"],
            "direction_counts": direction["counts"],
            "same_family_positive_registered": len(positive_rows),
            "same_family_positive_kept": sum(r["after"] == "supported" for r in positive_rows),
            "source_manifests": {
                str(d.relative_to(ROOT)): file_sha(d / "files.sha256.json") for d, _ in frozen
            },
            "source_before_after_equal": True,
            "new_model_calls": 0,
            "new_database_connections": 0,
            "dev_labels_read": False,
            "private_holdout_read": False,
            "new_contract_generation_measured": False,
            "production_default_changed": False,
            "semantic_generalization_accepted": False,
            "formal_acceptance": False,
        },
    )
    write_new(
        args.output / "files.sha256.json",
        {
            p.relative_to(args.output).as_posix(): file_sha(p)
            for p in sorted(args.output.rglob("*"))
            if p.is_file()
        },
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
