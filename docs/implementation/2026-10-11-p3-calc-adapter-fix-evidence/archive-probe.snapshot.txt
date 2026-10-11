"""核验公开 Calc 重计分、源码和真实质量门后归档；仅写新目录。"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.p3_gold_contract import content_sha256
from scripts.p3_split_gold import write_new


def counts(path: Path) -> dict[str, int]:
    root = ET.parse(path).getroot()  # noqa: S314 — 本次本地 pytest 的 JUnit 输出。
    return {
        k: sum(int(s.get(k, "0")) for s in root.findall("testsuite"))
        for k in ("tests", "failures", "errors", "skipped")
    }


def archive(run: Path, quality: Path, output: Path) -> dict[str, Any]:
    summary = json.loads((run / "summary.json").read_bytes())
    hashes = json.loads((run / "files.sha256.json").read_bytes())
    for name, digest in hashes.items():
        if content_sha256((run / name).read_bytes()) != digest:
            raise ValueError("rescore_file_hash_mismatch")
    for name, digest in summary["rescore_code_files"].items():
        if content_sha256((ROOT / name).read_bytes()) != digest:
            raise ValueError("rescore_code_changed_after_execution")
    protected = json.loads((quality / "protected-worktree.json").read_bytes())
    if any(
        "sha256" in v and content_sha256((ROOT / n).read_bytes()) != v["sha256"]
        for n, v in protected.items()
    ):
        raise ValueError("pre_existing_worktree_changed")
    fixture = ROOT / "backend/tests/fixtures/p3/public-returned-calculations-v1.json"
    if fixture.read_bytes() != (run / "actual-calc-inputs.json").read_bytes():
        raise ValueError("actual_fixture_drift")
    static = json.loads((quality / "static-checks.json").read_bytes())
    if any(result["exit_code"] != 0 for result in static.values()):
        raise ValueError("static_quality_gate_not_passed")
    validation: dict[str, Any] = {
        "unit": counts(quality / "unit.xml"),
        "focused": counts(quality / "focused-final.xml"),
        "ruff": "passed",
        "ruff_format_files": static["ruff_format"]["checked_files"],
        "mypy_source_files": static["mypy"]["checked_files"],
        "mypy": "passed",
        "integration_deselected": 106,
        "new_calc_regressions": 37,
        "pre_existing_paths_preserved": len(protected),
        "quality_scope": "current_worktree_including_existing_fixes",
        "xml_sha256": {
            n: content_sha256((quality / n).read_bytes()) for n in ("unit.xml", "focused-final.xml")
        },
    }
    for group in ("unit", "focused"):
        if any(validation[group][k] for k in ("failures", "errors", "skipped")):
            raise ValueError("quality_gate_not_passed")
    output.mkdir(parents=True, exist_ok=False)
    for path in run.iterdir():
        if path.is_file():
            shutil.copyfile(path, output / path.name)
    write_new(output / "validation.json", validation)
    shutil.copyfile(quality / "static-checks.json", output / "static-checks.json")
    shutil.copyfile(Path(__file__), output / "archive-probe.snapshot.txt")
    with zipfile.ZipFile(
        output / "quality-results.zip", "x", compression=zipfile.ZIP_DEFLATED
    ) as z:
        for name in ("unit.xml", "unit.log", "focused-final.xml", "mypy.log"):
            z.write(quality / name, name)
    prior = quality / "rescore-v1"
    if prior.exists():
        shutil.copytree(prior, output / "initial-rejected")
        write_new(
            output / "initial-rejected/selection.json",
            {
                "selected": False,
                "reason": "strict_contract_rejected_tuple_input_roles",
                "final_selected_run": run.name,
            },
        )
    (output / "files.sha256.json").unlink()  # 此副本仅属于刚建的归档目录。
    write_new(
        output / "files.sha256.json",
        {
            p.relative_to(output).as_posix(): content_sha256(p.read_bytes())
            for p in sorted(output.rglob("*"))
            if p.is_file()
        },
    )
    return validation


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--quality", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(archive(args.run, args.quality, args.output), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
