"""离线盘点既有 P5 输入；不把归档开发材料升级为 ADR0074 验收资格。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.diligence.inputs import DiligenceInputs
from app.preparation.mode import coverage


def inventory(paths: list[Path]) -> dict:
    items, invalid = [], []
    for path in paths:
        raw = path.read_bytes()
        try:
            obj = json.loads(raw)
        except (UnicodeError, ValueError):
            continue
        if not isinstance(obj, dict) or "target" not in obj or "policy" not in obj:
            continue
        try:
            inputs = DiligenceInputs.model_validate(obj)
            end = max(
                p.end for p in inputs.target.snapshot.analysis.periods if p.kind == "duration"
            )
            assessed = coverage(inputs, end)
        except ValueError as exc:
            invalid.append({"path": path.relative_to(ROOT).as_posix(), "reason": str(exc)})
            continue
        items.append(
            {
                "path": path.relative_to(ROOT).as_posix(),
                "file_sha256": hashlib.sha256(raw).hexdigest(),
                "input_sha256": inputs.sha256,
                "classification": "existing_development_or_regression",
                "environment_binding": inputs.target.snapshot.environment.binding_sha256,
                "schema": inputs.schema_version,
                "target_end": end.isoformat(),
                "required": [
                    {
                        "code": r["code"],
                        "deliverable": r["deliverable"],
                        "reason": r["reason"],
                    }
                    for r in assessed["required"]
                ],
                "financially_complete": assessed["deliverable"],
                "new_acceptance_qualified": False,
            }
        )
    return {
        "mode": "financial-six-checks-v1",
        "items": items,
        "invalid": invalid,
        "archived_input_count": len(items),
        "financially_complete_count": sum(i["financially_complete"] for i in items),
        "qualification": "需另核对原件、生产身份、当前读权、受限连接和真实来源上下文",
        "new_model_calls": 0,
        "new_model_cost_cny": "0",
    }


def main() -> None:
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("输出已存在；保留原盘点，不覆盖")
    paths = sorted(
        {
            p
            for root in (ROOT / "docs/review", ROOT / "docs/evaluation/p5")
            for p in root.rglob("*inputs*.json")
        }
    )
    result = inventory(paths)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {k: v for k, v in result.items() if k not in ("items", "invalid")},
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
