"""零调用重放来源选择响应的无损编码解码；全30窗保留，不重写原始实测。"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p3_corpus_guard import file_sha
from scripts.p3_lexical_cost_probe import archive_source
from scripts.p3_split_gold import write_new
from scripts.p3_support_certificates import certificate_score
from scripts.p3_support_conditions_probe import outcomes
from scripts.p3_support_relations import qualify_foundry_direction, qualify_project_scope
from scripts.p3_support_selection_encoding import decode_selection


def replay(source: Path, output: Path) -> dict:
    manifest = json.loads((source / "files.sha256.json").read_bytes())
    if any(file_sha(source / n) != d for n, d in manifest.items()):
        raise ValueError("support_selection_encoding_source_changed")
    plans = json.loads((source / "plan.json").read_bytes())["cases"]
    if len(plans) != 30:
        raise ValueError("support_selection_encoding_population_changed")
    output.mkdir(parents=True, exist_ok=False)
    code = archive_source(output)
    rows, fixed, kept = [], [], 0
    for index, plan in enumerate(plans):
        old = json.loads((source / "samples" / f"{index:03d}.json").read_bytes())
        row = copy.deepcopy(old)
        row["original_measurement_status"] = old["status"]
        try:
            attempt = old["http_attempts"][0]
            if attempt.get("http_status") != 200:
                raise ValueError("support_selection_encoding_requires_original_200")
            body = json.loads(attempt["response_text"])
            choice = body["choices"][0]
            if body.get("model") != "deepseek-v4-pro" or choice.get("finish_reason") != "stop":
                raise ValueError("support_selection_encoding_incomplete_original_response")
            value = json.loads(choice["message"]["content"])
            payload = json.loads((source / "inputs" / f"{index:03d}.json").read_bytes())
            raw, decoding = decode_selection(plan["bundle"], payload, value)
            directional, direction = qualify_foundry_direction(
                payload["query"], plan["bundle"], raw
            )
            effective, project = qualify_project_scope(plan["bundle"], payload, directional)
            if old["status"] == "executed":
                if old["response"] != effective.model_dump():
                    raise ValueError("support_selection_encoding_valid_result_changed")
                kept += 1
            else:
                fixed.append(index)
            row.update(
                status="executed",
                verification=effective.decision,
                response=effective.model_dump(),
                contract_derived_decision=raw.decision,
                canonical_response_before_qualification=raw.model_dump(),
                decoding=decoding,
                qualification={"direction": direction, "project": project},
                certificate_score=certificate_score(plan["bundle"], plan["path"], effective),
            )
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            row.update(
                status="measurement_error",
                verification="failed",
                certificate_score=None,
                decoding_error={"type": type(exc).__name__, "reason": str(exc).splitlines()[0]},
            )
        write_new(output / "samples" / f"{index:03d}.json", row)
        rows.append(row)
    summary = {
        "registered": 30,
        "source_manifest_sha256": file_sha(source / "files.sha256.json"),
        "outcomes": outcomes(plans, rows),
        "contract_derived_outcomes_before_qualification": outcomes(
            plans,
            [{**r, "verification": r.get("contract_derived_decision", "failed")} for r in rows],
        ),
        "previously_valid_unchanged": kept,
        "encoding_recovered_indices": fixed,
        "new_model_calls": 0,
        "new_database_connections": 0,
        "projection_rows_included": 0,
        "new_dev_labels_read": False,
        "private_holdout_read": False,
        "production_default_changed": False,
        "formal_acceptance": False,
    }
    if any(file_sha(source / n) != d for n, d in manifest.items()) or any(
        file_sha(ROOT / r["path"]) != r["sha256"] for r in code
    ):
        raise ValueError("support_selection_encoding_source_or_code_changed")
    summary["source_before_after_equal"] = True
    write_new(output / "summary.json", summary)
    write_new(
        output / "files.sha256.json",
        {
            p.relative_to(output).as_posix(): file_sha(p)
            for p in sorted(output.rglob("*"))
            if p.is_file()
        },
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    replay(ROOT / "backend/var/p3-support-native-selection-repair-v2", args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
