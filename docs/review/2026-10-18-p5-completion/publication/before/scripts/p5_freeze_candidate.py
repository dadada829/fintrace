"""Freeze code, dependencies, policies, input schemas and a pre-prediction gold hash."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.diligence.evaluation import FrozenGold
from app.runs.canonical import canonical_args_sha256


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    gold = FrozenGold.model_validate_json(args.gold.read_bytes())
    paths = set((ROOT / "backend/app").rglob("*.py"))
    for pattern in (
        "backend/migrations/versions/*.py",
        "backend/tests/test_p5*.py",
        "backend/tests/fixtures/p5/*.json",
        "scripts/p5*.py",
        "docs/evaluation/p5/**/*.json",
        "backend/config.yaml",
        "backend/pyproject.toml",
        "backend/uv.lock",
    ):
        paths.update(ROOT.glob(pattern))
    files = {
        p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(paths)
    }
    git = shutil.which("git")
    if git is None:
        raise RuntimeError("git executable is unavailable")
    payload = {
        "schema_version": "p5-candidate-v1",
        "git_head": subprocess.check_output(
            [git, "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "files": files,
        "gold_sha256_before_prediction": gold.sha256,
        "policy_sha256": gold.policy_sha256,
        "dataset_sha256": gold.dataset.sha256,
    }
    result = {"candidate_sha256": canonical_args_sha256(payload), "manifest": payload}
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
    print(json.dumps({"candidate_sha256": result["candidate_sha256"], "files": len(files)}))


if __name__ == "__main__":
    main()
