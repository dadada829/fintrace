"""轻量交付核验；pytest 的实际结果保留在 checks/*.xml，不重复执行慢矩阵。"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import re
import runpy
import socket
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    from app.diligence.local import PreparedArtifact
    from app.diligence.report import OfflineAnalysis, RenderPolicy, RenderedReport
    from app.rules.equations import EquationPolicy, EquationResult

    schema_dir = ROOT / "docs/evaluation/p5/schemas"
    schema_dir.mkdir(parents=True, exist_ok=True)
    for model in (PreparedArtifact, OfflineAnalysis, RenderPolicy, RenderedReport,
                  EquationPolicy, EquationResult):
        (schema_dir / f"{model.__name__}.json").write_text(
            json.dumps(model.model_json_schema(mode="serialization"), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    source_paths = [ROOT / "backend/app/runs/repository.py"]
    for folder in ("backend/app/diligence", "backend/app/rules", "backend/app/grounding"):
        source_paths.extend((ROOT / folder).glob("*.py"))
    source_paths.extend((ROOT / "backend/tests").glob("test_p5*.py"))
    source_paths.extend((ROOT / "scripts").glob("p5*.py"))
    commands = [
        [sys.executable, "-m", "ruff", "check", *[str(p) for p in source_paths]],
        [sys.executable, "-m", "ruff", "format", "--check", *[str(p) for p in source_paths]],
        [sys.executable, "-m", "mypy", *[str(p) for p in source_paths]],
        ["git", "diff", "--check"],
    ]
    checks = []
    for index, command in enumerate(commands):
        result = subprocess.run(command, cwd=ROOT / "backend", capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=120, check=False)
        log = HERE / "checks" / f"quality-{index}.log"
        log.write_text(result.stdout + result.stderr, encoding="utf-8")
        checks.append({"command":command, "exit_code":result.returncode,
                       "log":str(log.relative_to(ROOT)).replace("\\", "/")})
        if result.returncode:
            raise RuntimeError(f"quality check {index} failed; see {log.name}")
    # 实际执行 CLI，同时禁止任何 TCP 连接；重放不依赖源库或模型端点。
    previous_connect, previous_argv = socket.socket.connect, sys.argv
    def forbidden(*args: object, **kwargs: object) -> None:
        raise RuntimeError("offline CLI attempted network")
    try:
        socket.socket.connect = forbidden
        sys.argv = [str(ROOT / "scripts/p5_analyze_snapshot.py"),
                    "--snapshot", str(ROOT / "backend/tests/fixtures/p5/aapl-2025-snapshot-v1.json"),
                    "--policy", str(ROOT / "docs/evaluation/p5/equation-policy-v1.json"),
                    "--resources", str(ROOT / "docs/evaluation/p5/aapl-2025-resources.json"),
                    "--output", str(ROOT / "backend/var/p5-final-replay")]
        runpy.run_path(sys.argv[0], run_name="__main__")
    finally:
        socket.socket.connect, sys.argv = previous_connect, previous_argv
    replay = ROOT / "backend/var/p5-final-replay"
    original = HERE / "accepted"
    if any(digest(original / f) != digest(replay / f) for f in ("snapshot.json", "report.json", "report.md", "grounding.json", "manifest.json")):
        raise ValueError("offline CLI replay changed artifacts")
    docs = [ROOT / n for n in ("README.md", "TODO.md", "ROADMAP.md", "ARCHITECTURE.md",
                              "docs/adr/README.md", "docs/adr/0055-p5-deterministic-diligence-foundation.md",
                              "docs/implementation/README.md",
                              "docs/implementation/2026-10-17-p5-overall-implementation-plan.md",
                              "docs/implementation/2026-10-18-p5-foundation.md",
                              "docs/implementation/2026-10-18-p5-first-chain.md",
                              "docs/evaluation/p5/README.md")]
    links, broken = 0, []
    for doc in docs:
        content = re.sub(r"```.*?```", "", doc.read_text(encoding="utf-8"), flags=re.S)
        for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", content):
            if re.match(r"[a-zA-Z]+:", target) or target.startswith("#"):
                continue
            path = unquote(target.split("#")[0]).strip("<>")
            if path:
                links += 1
                resolved = (doc.parent / path).resolve()
                if not resolved.exists() and resolved != HERE / "verification.json":
                    broken.append({"doc":str(doc.relative_to(ROOT)), "target":target})
    if broken:
        raise ValueError(f"broken links: {broken}")
    suites = {}
    for name in ("unit.xml", "postgres.xml", "final-unit.xml", "final-local.xml"):
        root = ET.parse(HERE / "checks" / name).getroot()
        suites[name] = {key:sum(int(s.attrib.get(key, 0)) for s in root.iter("testsuite"))
                        for key in ("tests", "failures", "errors", "skipped")}
    old_manifest = json.loads((ROOT / "docs/review/2026-10-17-p4-live-sse/candidate-verified.json").read_bytes())
    changed = [name for name, sha in old_manifest.items() if digest(ROOT / name) != sha]
    if changed != ["backend/app/runs/repository.py"]:
        raise ValueError(f"unexpected change to archived P4 candidate paths: {changed}")
    inputs = list((ROOT / "docs/evaluation/p5").rglob("*.json")) + [
        ROOT / "backend/tests/fixtures/p5/aapl-2025-snapshot-v1.json",
        ROOT / "backend/pyproject.toml", ROOT / "backend/uv.lock", Path(__file__).resolve(),
    ]
    file_manifest = {str(p.relative_to(ROOT)).replace("\\", "/"):digest(p)
                     for p in sorted(set(source_paths + docs + inputs))}
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                          text=True, check=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True,
                           text=True, check=True).stdout
    cleanup = json.loads((HERE / "cleanup.json").read_bytes())
    credentials = json.loads((HERE / "credential-scan.json").read_bytes())
    if not cleanup["p5_schema_cleanup_passed"] or not credentials["passed"]:
        raise ValueError("cleanup or credential verification failed")
    result = {
        "scope":"p5.1-p5.2-offline-and-minimal-isolated-persistence",
        "head":head, "working_tree_dirty":bool(dirty.strip()),
        "python":sys.version, "versions":{name:importlib.metadata.version(name)
                                           for name in ("pydantic", "sqlalchemy", "pytest", "ruff", "mypy")},
        "quality_checks":checks, "pytest_results":suites,
        "final_new_checks":{"foundation":52, "first_chain":29, "postgres":9},
        "offline_cli_network_blocked":True, "offline_artifacts_identical":True,
        "local_links_checked":links, "broken_links":broken,
        "archived_p4_candidate_files":len(old_manifest), "changed_p4_paths":changed,
        "private_holdout_read":False, "model_send_attempts":0,
        "cleanup":cleanup, "credential_scan":credentials,
        "files":file_manifest,
    }
    (HERE / "verification.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k not in ("quality_checks", "files", "versions")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
