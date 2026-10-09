"""离线 Task 2 匹配探针：先检查 Gold 访问权限，保持正式验收与实库绑定为 false。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import TypeAdapter, ValidationError

from scripts.p3_evidence_match import MatchCandidate, SourceCatalog, evaluate_groups
from scripts.p3_gold_contract import load_gold, read_json
from scripts.p3_quote_contract import load_frozen_contract


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gold", type=Path)
    parser.add_argument("--access-manifest", type=Path, required=True)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--operator", choices=("engineer", "project_owner"), default="engineer")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    inputs = (args.gold, args.access_manifest, args.catalog, args.candidates)
    if args.output and args.output.resolve() in {path.resolve() for path in inputs}:
        raise SystemExit("输出不得覆盖 Gold、访问清单、来源目录或候选")
    try:
        # 必须先于来源目录/候选读取，不能从旁路材料泄露 sealed Gold。
        gold, digest = load_gold(args.gold, args.access_manifest, operator=args.operator)
        quote_contract = load_frozen_contract()
        catalog = SourceCatalog.model_validate(read_json(args.catalog.read_bytes()))
        candidates = TypeAdapter(dict[str, list[MatchCandidate]]).validate_python(
            read_json(args.candidates.read_bytes()), strict=True
        )
        if set(candidates) != {case.gold_id for case in gold.cases}:
            raise ValueError("候选题 ID 必须与固定 Gold 分母完全一致；失败题保留空列表")
        rows = [evaluate_groups(candidates[c.gold_id], case=c, catalog=catalog) for c in gold.cases]
        result = {
            "status": "offline_match_completed",
            "gold_sha256": digest,
            "catalog_sha256": catalog.fingerprint,
            "quote_contract_sha256": quote_contract["contract_sha256"],
            "cases": len(rows),
            "matched_groups": sum(row["numerator"] for row in rows),
            "required_groups": sum(row["denominator"] for row in rows),
            "complete_cases": sum(row["complete"] for row in rows),
            "results": rows,
            "formal_acceptance": False,
            "corpus_binding_verified": False,
        }
        code = 0
    except (OSError, ValueError, ValidationError) as exc:
        result = {
            "status": "invalid_input",
            "error_type": type(exc).__name__,
            "formal_acceptance": False,
            "corpus_binding_verified": False,
        }
        code = 1
    body = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(body.encode())
    print(body, end="")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
