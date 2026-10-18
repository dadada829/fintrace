"""P5.2 离线 CLI：R01～R03、完整输入链及明确缺口，不导入模型客户端。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.diligence.contracts import SnapshotArtifact
from app.diligence.protocol import ResourcePolicy
from app.diligence.report import RenderPolicy, analyze_snapshot, render_markdown
from app.rules.equations import EquationPolicy


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--resources", type=Path, required=True)
    parser.add_argument("--display-places", type=int)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    resources = ResourcePolicy.model_validate_json(args.resources.read_bytes())
    resources.check("snapshot_bytes", args.snapshot.stat().st_size)
    snapshot = SnapshotArtifact.model_validate_json(args.snapshot.read_bytes())
    policy = EquationPolicy.model_validate_json(args.policy.read_bytes())
    analysis = analyze_snapshot(snapshot, policy, resources)
    rendered = render_markdown(analysis, RenderPolicy(decimal_places=args.display_places))
    files = {
        "snapshot.json": snapshot.model_dump_json().encode(),
        "report.json": analysis.model_dump_json().encode(),
        "report.md": rendered.markdown.encode(),
        "grounding.json": rendered.model_dump_json(exclude={"markdown"}).encode(),
    }
    resources.check("report_bytes", max(len(files["report.json"]), len(files["report.md"])))
    manifest = {
        "schema_version": "p5-first-chain-manifest-v1",
        "snapshot_sha256": snapshot.snapshot_sha256,
        "analysis_sha256": analysis.sha256,
        "policy_sha256": policy.sha256,
        "render_policy_sha256": rendered.policy.sha256,
        "resource_policy_sha256": resources.sha256,
        "rule_versions": {"R01": "1", "R02": "1", "R03": "1"},
        "evaluations": len(analysis.equations),
        "outcomes": {
            status: sum(e.evaluation.outcome == status for e in analysis.equations)
            for status in ("triggered", "clear", "unassessed", "not_applicable")
        },
        "distinct_numeric_claims": rendered.unique_claims,
        "markdown_financial_occurrences": rendered.financial_occurrences,
        "unbound_occurrences": rendered.unbound_occurrences,
        "citations": len(analysis.report.citations),
        "model_send_attempts": 0,
        "report_status": analysis.report.status,
        "final_published": False,
        "files": {name: hashlib.sha256(payload).hexdigest() for name, payload in files.items()},
    }
    files["manifest.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode()
    for name, payload in files.items():
        target = args.output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            if target.read_bytes() != payload:
                raise ValueError(f"输出内容冲突：{name}")
        else:
            with target.open("xb") as stream:
                stream.write(payload)
    print(json.dumps({k: v for k, v in manifest.items() if k != "files"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
