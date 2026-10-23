"""核对开发产物、实现与实际检查记录；不重新摄取或改写旧证据。"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source import OUT, ROOT, json_bytes, sha, verify_implementation, write_new

from app.diligence.analysis import DiligenceAnalysis, verify_diligence
from app.diligence.inputs import DiligenceInputs

PRODUCT = [
    "backend/app/diligence/receivables.py",
    "backend/app/diligence/receivables_source.py",
    "backend/app/diligence/inputs.py",
    "backend/app/diligence/store.py",
    "backend/app/diligence/analysis.py",
    "backend/app/rules/engine.py",
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", action="store_true")
    args = parser.parse_args()
    manifest_path = OUT / "SHA256SUMS.json"
    if args.manifest:
        if manifest_path.exists():
            raise ValueError("禁止覆盖清单")
        manifest = {
            "files": {
                str(p.relative_to(OUT)).replace("\\", "/"): sha(p.read_bytes())
                for p in sorted(OUT.rglob("*"))
                if p.is_file() and "__pycache__" not in p.parts and p.name != "SHA256SUMS.json"
            },
            "product_implementation": {p: sha((ROOT / p).read_bytes()) for p in PRODUCT},
        }
        write_new(manifest_path, json_bytes(manifest))
    manifest = json.loads(manifest_path.read_bytes())
    for name, digest in manifest["files"].items():
        path = (OUT / name).resolve()
        if not path.is_relative_to(OUT) or sha(path.read_bytes()) != digest:
            raise ValueError("产物摘要变化: " + name)
    for name, digest in manifest["product_implementation"].items():
        if sha((ROOT / name).read_bytes()) != digest:
            raise ValueError("实现变化，应另建后继资格: " + name)
    verify_implementation()
    bundle = DiligenceInputs.model_validate_json((OUT / "inputs.json").read_bytes())
    report = DiligenceAnalysis.model_validate_json((OUT / "report.json").read_bytes())
    verify_diligence(report, bundle)
    summary = json.loads((OUT / "summary.json").read_bytes())
    if (
        summary["rules"],
        summary["unassessed"],
        summary["r07_computations"],
        summary["claims"],
        summary["unbound_numeric_occurrences"],
    ) != (52, 52, 3, 45, 0):
        raise ValueError("完整分母或实际结果变化")
    # 仅解析本机 pytest 输出，且上面已核验其冻结摘要，不接受外部 XML。
    tests = ET.parse(OUT / "integration-junit.xml").getroot().findall(".//testcase")  # noqa: S314
    if len(tests) != 11 or any(
        c.find(tag) is not None for c in tests for tag in ["failure", "error", "skipped"]
    ):
        raise ValueError("集成检查未全部通过")
    if not re.search(r"50 passed", (OUT / "targeted-tests.log").read_text(encoding="utf-8")):
        raise ValueError("专项未通过")
    if (
        len(bundle.customer_review_notes) != 3
        or bundle.customer_review_notes[-1].rule_gold_label is not None
    ):
        raise ValueError("既有本人意见/标签变化")
    sys.stdout.write(
        json.dumps(
            {
                "status": "passed",
                "artifact_files": len(manifest["files"]),
                "product_files": len(PRODUCT),
                "targeted_tests": 50,
                "integration_tests": len(tests),
                "rules": len(report.rules),
            }
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
