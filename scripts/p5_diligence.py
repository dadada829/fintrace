"""完整 P5 离线业务入口；冻结输入生成报告，不连接模型或读取最新来源。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.diligence.analysis import analyze_diligence, render_diligence, verify_diligence
from app.diligence.contracts import SnapshotArtifact
from app.diligence.inputs import BusinessPolicy, DiligenceInputs
from app.diligence.protocol import ResourcePolicy


def load_inputs(args: argparse.Namespace) -> DiligenceInputs:
    resources = ResourcePolicy.model_validate_json(args.resources.read_bytes())
    path = args.inputs or args.snapshot
    resources.check("snapshot_bytes", path.stat().st_size)
    if args.inputs:
        bundle = DiligenceInputs.model_validate_json(path.read_bytes())
        if bundle.resources != resources:
            raise ValueError("外层资源政策与输入包不一致")
        return bundle
    if not args.policy:
        raise ValueError("从快照准备业务输入需要显式政策")
    return DiligenceInputs(
        target=SnapshotArtifact.model_validate_json(path.read_bytes()),
        policy=BusinessPolicy.model_validate_json(args.policy.read_bytes()),
        resources=resources,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--inputs", type=Path)
    group.add_argument("--snapshot", type=Path)
    parser.add_argument("--policy", type=Path)
    parser.add_argument("--resources", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    bundle = load_inputs(args)
    analysis = analyze_diligence(bundle)
    verify_diligence(analysis, bundle)
    rendered = render_diligence(analysis)
    files = {
        "inputs.json": bundle.model_dump_json().encode(),
        "report.json": analysis.model_dump_json().encode(),
        "report.md": rendered.markdown.encode(),
        "grounding.json": rendered.model_dump_json(exclude={"markdown"}).encode(),
    }
    bundle.resources.check("report_bytes", max(len(files["report.json"]), len(files["report.md"])))
    manifest = {
        "schema_version": "p5-full-offline-manifest-v1",
        "input_sha256": bundle.sha256,
        "report_sha256": analysis.sha256,
        "status": analysis.status,
        "registered_rules": 12,
        "evaluations": len(analysis.rules),
        "outcomes": {
            status: sum(r.outcome == status for r in analysis.rules)
            for status in ("triggered", "clear", "unassessed", "not_applicable")
        },
        "numeric_claims": rendered.unique_claims,
        "financial_occurrences": rendered.financial_occurrences,
        "unbound_occurrences": rendered.unbound_occurrences,
        "findings": len(analysis.findings),
        "model_send_attempts": 0,
        "final_quality_passed": False,
        "files": {name: hashlib.sha256(payload).hexdigest() for name, payload in files.items()},
    }
    files["manifest.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode()
    for name, payload in files.items():
        path = args.output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            if path.read_bytes() != payload:
                raise ValueError(f"已有产物内容冲突：{name}")
        else:
            with path.open("xb") as stream:
                stream.write(payload)
    print(json.dumps({k: v for k, v in manifest.items() if k != "files"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
