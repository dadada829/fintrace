"""校验保留运行的冻结文件和逐字报告；真实库另用 publish.py --check 回读。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from app.diligence.analysis import DiligenceAnalysis, verify_diligence
from app.diligence.inputs import DiligenceInputs

OUT = Path(__file__).resolve().parent
ADMISSION = OUT.parent / "2026-10-23-p5-r07-admission-evidence"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", action="store_true")
    args = parser.parse_args()
    manifest_path = OUT / "SHA256SUMS.json"
    if args.manifest:
        if manifest_path.exists():
            raise ValueError("禁止覆盖冻结清单")
        manifest_path.write_text(
            json.dumps(
                {
                    p.name: sha(p)
                    for p in sorted(OUT.iterdir())
                    if p.is_file() and p != manifest_path
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
            newline="\n",
        )
    for name, digest in json.loads(manifest_path.read_bytes()).items():
        path = (OUT / name).resolve()
        if path.parent != OUT or sha(path) != digest:
            raise ValueError("保留运行工件摘要不符: " + name)
    publication = json.loads((OUT / "publication.json").read_bytes())
    progress = json.loads((OUT / "progress.json").read_bytes())
    events = json.loads((OUT / "events.json").read_bytes())
    bundle = DiligenceInputs.model_validate_json((ADMISSION / "inputs.json").read_bytes())
    report = DiligenceAnalysis.model_validate_json((OUT / "published-report.json").read_bytes())
    verify_diligence(report, bundle)
    for current, original in (
        ("published-report.json", "report.json"),
        ("published-report.md", "report.md"),
    ):
        if (OUT / current).read_bytes() != (ADMISSION / original).read_bytes():
            raise ValueError("实际发布报告不等于冻结开发报告")
    if publication["status"] != "succeeded" or publication["input_sha256"] != bundle.sha256:
        raise ValueError("运行状态/输入身份不符")
    if len(progress["states"]) != 8 or any(s["status"] != "passed" for s in progress["states"]):
        raise ValueError("八阶段未全部通过")
    if (
        len(events) != publication["counts"]["run_events"]
        or [e["event_id"] for e in events] != list(range(1, len(events) + 1))
        or sum(e["type"] == "diligence_report_published" for e in events) != 1
    ):
        raise ValueError("发布事件数或连续性不符")
    if any(
        publication[k]
        for k in ("model_sends", "production_enabled", "content_approved", "exported")
    ):
        raise ValueError("运行边界变化")
    # 本机 pytest 生成，且已经过上述清单核验；不接收外部 XML。
    cases = ET.parse(OUT / "core-hook-junit.xml").getroot().findall(".//testcase")  # noqa: S314
    if not cases or any(c.find(t) is not None for c in cases for t in ("failure", "error")):
        raise ValueError("核心提交检查没有完成")
    skipped = sum(c.find("skipped") is not None for c in cases)
    sys.stdout.write(
        json.dumps(
            {
                "status": "passed",
                "states_passed": 8,
                "rules": len(report.rules),
                "claims": len(report.claims),
                "core_hook_passed": len(cases) - skipped,
                "core_hook_skipped": skipped,
            }
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
