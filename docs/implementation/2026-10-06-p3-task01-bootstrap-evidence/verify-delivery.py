"""Audit protected original bytes, current artifacts and local documentation references."""

import hashlib
import json
import re
import subprocess
import sys
import tarfile
from pathlib import Path
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p3_gold_contract import AccessManifest, GoldManifest
from scripts.p3_protocol_contract import POLICY_PATHS, ProtocolGates


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


baseline = json.loads((HERE / "baseline.json").read_bytes())
mutable = set(baseline["mutable"])
protected_failures = [name for name, digest in baseline["files"].items()
                      if name not in mutable and (not (ROOT/name).is_file() or sha(ROOT/name) != digest)]
snapshot_failures = [name for name, spec in baseline["originals"].items()
                     if sha(HERE/spec["snapshot"]) != spec["sha256"]]
changed_originals = [name for name in baseline["files"]
                     if sha(ROOT/name) != baseline["files"][name]]
head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, check=True).stdout.decode().strip()

schema_failures = []
for model, name in ((GoldManifest, "gold-v1"), (AccessManifest, "gold-access-v1"),
                    (ProtocolGates, "lexical-ab-gates-v1")):
    expected = (json.dumps(model.model_json_schema(), ensure_ascii=False, indent=2)+"\n").encode()
    if expected != (ROOT/f"docs/evaluation/p3/{name}.schema.json").read_bytes():
        schema_failures.append(name)
gates_path = ROOT/"docs/evaluation/p3/lexical-ab-gates-v1.json"
gates = ProtocolGates.model_validate_json(gates_path.read_bytes())
unfilled = []
for path in POLICY_PATHS:
    value = gates.model_dump(mode="json")
    for part in path.split("."):
        value = value.get(part) if isinstance(value, dict) else None
    if value is None or value in ({}, [], ""):
        unfilled.append(path)
pilot_path = HERE/"public-pilot-perf.json"
pilot_binding_ok = gates.performance.pilot_measurement_sha256 == sha(pilot_path)

bundle = ROOT/"docs/evaluation/p3"
package_failures = []
for line in (bundle/"owner-package.sha256").read_text("utf-8").splitlines():
    digest, name = line.split(maxsplit=1)
    if sha(bundle/name.strip()) != digest:
        package_failures.append(name)
archive_mismatches = []
with tarfile.open(bundle/"owner-migrations-src.tar.gz", "r:gz") as archive:
    members = archive.getmembers()
    for member in members:
        if not member.isfile() or member.name not in baseline["files"]:
            archive_mismatches.append(member.name)
        elif hashlib.sha256(archive.extractfile(member).read()).hexdigest() != baseline["files"][member.name]:
            archive_mismatches.append(member.name)

markdown = [ROOT/name for name in mutable if name.endswith(".md")]
markdown += [ROOT/"docs/implementation/2026-10-06-p3-task01-bootstrap.md",
             HERE/"README.md", ROOT/"docs/adr/0032-p3-eval-policy-proposal.md",
             bundle/"README.md", bundle/"lexical-ab-protocol-v2.md"]
missing_links, fence_failures = [], []
for path in markdown:
    body = path.read_text("utf-8")
    if sum(line.startswith("```") for line in body.splitlines()) % 2:
        fence_failures.append(path.relative_to(ROOT).as_posix())
    for target in re.findall(r"\]\(([^\s)]+)\)", body):
        target = unquote(target.split("#",1)[0]).strip("<>")
        if not target or target.startswith(("http:","https:","mailto:","app:","codex:")):
            continue
        if not (path.parent/target).exists():
            missing_links.append({"file":path.relative_to(ROOT).as_posix(),"target":target})

ignored = subprocess.run(["git", "check-ignore", "--quiet", "backend/var/p3-eval/runtime.env"], cwd=ROOT).returncode == 0
whitespace = subprocess.run(["git", "diff", "--check"], cwd=ROOT, capture_output=True)
result = {
    "baseline_existing_files":len(baseline["files"]), "mutable_originals":len(mutable),
    "protected_existing_files":len(baseline["files"])-len(mutable),
    "protected_byte_drift":protected_failures, "original_snapshots_byte_drift":snapshot_failures,
    "changed_original_files":changed_originals,
    "head_unchanged":head==baseline["head"], "head":head,
    "schemas_exact":not schema_failures, "schema_failures":schema_failures,
    "policy_fields":len(POLICY_PATHS), "unfilled_policy_values":unfilled,
    "protocol_status":gates.status, "formal_readiness_blockers":gates.readiness(),
    "pilot_measurement_binding_exact":pilot_binding_ok,
    "owner_package_hash_failures":package_failures, "owner_archive_files":len(members),
    "owner_archive_original_byte_mismatches":archive_mismatches,
    "markdown_files_checked":len(markdown), "missing_local_links":missing_links,
    "markdown_fence_failures":fence_failures, "runtime_credentials_git_ignored":ignored,
    "git_diff_check_exit":whitespace.returncode,
    "source_roster_sha256":sha(bundle/"source-roster-draft-v1.json"),
    "gates_sha256":sha(gates_path), "pilot_measurement_sha256":sha(pilot_path),
    "formal_acceptance":False, "private_deployment_executed":False,
}
passed = (not any((protected_failures,snapshot_failures,schema_failures,unfilled,package_failures,
                  archive_mismatches,missing_links,fence_failures))
          and pilot_binding_ok and ignored and head==baseline["head"] and whitespace.returncode==0)
result["passed"] = passed
(HERE/"delivery-verification.json").write_bytes((json.dumps(result,ensure_ascii=False,indent=2)+"\n").encode())
print(json.dumps(result,ensure_ascii=False))
sys.exit(0 if passed else 1)
