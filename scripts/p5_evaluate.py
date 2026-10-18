"""Evaluate a frozen P5 candidate; missing independent gold/proofs remain blocked."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.diligence.evaluation import EvaluationInput, evaluate_quality


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.inputs.stat().st_size > 1048576:
        raise ValueError("Evaluation input exceeds 1 MiB")
    inputs = EvaluationInput.model_validate_json(args.inputs.read_bytes())
    result = evaluate_quality(inputs)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "result.json").write_text(result.model_dump_json(indent=2), encoding="utf-8")
    (args.output / "inputs.json").write_text(inputs.model_dump_json(indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "status": result.status,
                "blockers": len(result.blockers),
                "failures": len(result.failures),
            }
        )
    )
    return 0 if result.status == "pass" else 2


if __name__ == "__main__":
    raise SystemExit(main())
