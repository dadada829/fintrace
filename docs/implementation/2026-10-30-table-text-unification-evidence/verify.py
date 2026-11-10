"""Verify only documentation changed by this integration; never run product code."""
from pathlib import Path
import difflib
import json
import re
import subprocess

evidence = Path(__file__).resolve().parent
root = evidence.parents[2]
before = evidence / "before"
paths = sorted(p.relative_to(before) for p in before.rglob("*.md"))
paths.append(Path("docs/implementation/2026-10-30-table-text-unification.md"))
errors = []
diffs = []
links = 0
link_targets = []
for relative in paths:
    current = root / relative
    previous = before / relative
    old = previous.read_text(encoding="utf-8") if previous.exists() else ""
    new = current.read_text(encoding="utf-8")
    diffs.extend(difflib.unified_diff(
        old.splitlines(True), new.splitlines(True),
        fromfile=f"before/{relative.as_posix()}", tofile=relative.as_posix(),
    ))
    # Historical links are not part of this change; inspect new link targets.
    pattern = r"\[[^\]]*\]\(([^)]+)\)"
    for target in set(re.findall(pattern, new)) - set(re.findall(pattern, old)):
        if "://" in target or target.startswith("#"):
            continue
        target_path = target.split("#", 1)[0]
        if target_path:
            links += 1
            link_targets.append(((current.parent / target_path).resolve(), relative, target))
    if sum(line.startswith("```") for line in new.splitlines()) % 2:
        errors.append(f"unbalanced fences: {relative}")
    if previous.exists():
        result = subprocess.run(
            ["git", "diff", "--no-index", "--check", str(previous), str(current)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        # --no-index may return 1 for a clean difference; --check emits issues.
        if result.returncode > 1 or result.stdout.strip() or result.stderr.strip():
            errors.append(result.stdout + result.stderr)

(evidence / "changes.diff").write_text("".join(diffs), encoding="utf-8", newline="\n")
for target_path, relative, target in link_targets:
    if target_path != evidence / "verification.json" and not target_path.exists():
        errors.append(f"missing link: {relative}: {target}")
result = {
    "scope": "documentation only; product behavior not tested",
    "documents": len(paths),
    "new_local_link_targets": links,
    "errors": errors,
    "passed": not errors,
}
(evidence / "verification.json").write_text(
    json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n",
)
print(json.dumps(result, ensure_ascii=False))
raise SystemExit(bool(errors))
