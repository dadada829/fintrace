"""固定负责人工具与公开元数据；输出不含 Holdout 正文或答案。"""

from pathlib import Path
import hashlib
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'backend'))

from scripts.p3_build_seal_owner_package import archive
from scripts.p3_owner_annotation_workspace import assignment_metadata
from scripts.p3_gold_contract import canonical_sha256
from scripts.p3_split_contract import DocumentPlan


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def main():
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=False)
    mutable = {'README.md', 'TODO.md', 'docs/evaluation/p3/README.md', 'docs/implementation/README.md'}
    paths = subprocess.check_output(['git', 'ls-files'], cwd=ROOT).decode().splitlines()
    paths.append('.zcodeignore')
    baseline = {p: sha((ROOT / p).read_bytes()) for p in paths if p not in mutable and (ROOT / p).is_file()}
    baseline_path = BASE / 'protected-baseline.json'
    if baseline_path.exists():
        original = json.loads(baseline_path.read_bytes())
        if any(sha((ROOT / p).read_bytes()) != d for p, d in original.items()):
            raise ValueError('历史保护基线漂移，禁止重写')
    else:
        baseline_path.write_bytes(encoded(baseline))
    names = ['__init__.py', 'p3_owner_annotation_workspace.py', 'p3_gold_contract.py',
             'p3_protocol_contract.py', 'p3_evidence_match.py', 'p3_quote_contract.py',
             'p3_split_contract.py', 'p3_split_gold.py', 'p3_seal_contract.py', 'p3_seal_holdout.py']
    files = {'scripts/' + n: (ROOT / 'scripts' / n).read_bytes() for n in names}
    for p in sorted((ROOT / 'backend/app').rglob('*.py')):
        if p.is_symlink():
            raise ValueError('禁止链接输入')
        files[p.relative_to(ROOT).as_posix()] = p.read_bytes()
    for name in ['docs/evaluation/p3/quote-normalization-v1.json',
                 'backend/tests/fixtures/p3/quote-normalization-v1.json']:
        files[name] = (ROOT / name).read_bytes()
    packet = ROOT / 'docs/evaluation/p3/public-source-completion-v1'
    for name in ['document-split-v3.json', 'source-roster-snapshot-v2.json']:
        files['metadata/' + name] = (packet / name).read_bytes()
    files['guide/annotation-guide-v1.md'] = (ROOT / 'docs/evaluation/p3/annotation-guide-v1.md').read_bytes()
    files['guide/annotation-guide-continuation-v1.md'] = (ROOT / 'docs/evaluation/p3/public-train-dev-160-reviewed-v1/annotation-guide-continuation-v1.md').read_bytes()
    files['guide/owner-workspace-guide.md'] = (ROOT / 'docs/evaluation/p3/owner-annotation-workspace-v1/guide.md').read_bytes()
    files['owner-workspace'] = (BASE / 'owner-workspace.sh').read_bytes()
    plan = DocumentPlan.model_validate_json(files['metadata/document-split-v3.json'])
    definition = assignment_metadata(plan, json.loads(files['metadata/source-roster-snapshot-v2.json']))
    files['metadata/workspace-definition.json'] = encoded(definition)
    manifest = {'schema_version': 'p3-owner-annotation-tool-package-v1',
                'source_sha256': {n: sha(d) for n, d in sorted(files.items())},
                'document_plan_sha256': plan.fingerprint,
                'workspace_definition_sha256': canonical_sha256(definition),
                'runtime_image': 'sha256:105495d676231ae624b2a4a7dee13efe8b1737e95320d1520354ac27e1b2c73d',
                'package_data': 'public_metadata_and_blank_templates_only',
                'formal_acceptance': False, 'engineering_privileged_isolation_verified': False}
    files['package-manifest.json'] = encoded(manifest)
    files['package-files.sha256'] = ''.join(sha(d) + '  ' + n + '\n' for n, d in sorted(files.items())).encode()
    data = archive(files)
    (output / 'owner-annotation-tools.tar.gz').write_bytes(data)
    result = {**manifest, 'archive_sha256': sha(data), 'archive_files': len(files), 'archive_bytes': len(data),
              'install_directory': '/srv/fintrace-p3-annotation-tools-' + sha(data)[:16]}
    (BASE / 'build.json').write_bytes(encoded(result))
    (output / 'build.json').write_bytes(encoded(result))
    print(json.dumps({k: result[k] for k in ['archive_sha256', 'archive_files', 'archive_bytes', 'install_directory', 'workspace_definition_sha256']}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
