"""离线盘点完整归因请求；不发模型、不把字节缩减当作 token 收益。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.diligence.analysis import prepare_draft
from app.diligence.context_audit import analyze_model_body, attribution_audit
from app.rules.engine import evaluate_rules


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, help="待盘点的完整模型请求 JSON")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.request is not None:
        body = json.loads(args.request.read_text(encoding="utf-8"))
        if not isinstance(body, dict):
            parser.error("请求必须为 JSON 对象")
        audit = analyze_model_body(body, run_id=UUID(int=0))
        source = "provided-request"
    else:
        from tests.test_p5_evidence import repaired_inputs

        bundle = repaired_inputs()
        audit = attribution_audit(
            run_id=UUID(int=0),
            step_id=None,
            inputs=bundle,
            draft=prepare_draft(bundle, evaluate_rules(bundle)),
        )
        source = "repository-repaired-inputs-fixture-not-production"
    result = {
        "source": source,
        "model_sends": 0,
        "audit": audit.model_dump(mode="json"),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "source": source,
                "before_bytes": audit.before_bytes,
                "after_bytes": audit.after_bytes,
                "token_metrics_available": audit.token_metrics_available,
            }
        )
    )


if __name__ == "__main__":
    main()
