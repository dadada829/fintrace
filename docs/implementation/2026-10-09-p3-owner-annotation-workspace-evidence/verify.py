"""核对固定工具包、原公开题集、阶段代码/历史保护及文档链接，不读取私有内容。"""

from pathlib import Path
from urllib.parse import unquote
import hashlib
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=False)
    baseline = json.loads((BASE / 'protected-baseline.json').read_bytes())
    drift = [p for p, d in baseline.items() if sha((ROOT / p).read_bytes()) != d]
    build = json.loads((BASE / 'build.json').read_bytes())
    quality = json.loads((BASE / 'quality-final/quality.json').read_bytes())
    deployment = json.loads((BASE / 'deployment.json').read_bytes())
    audit = json.loads((BASE / 'quality-final/source-audit.json').read_bytes())
    code_drift = [p for p, d in quality['code_sha256'].items() if sha((ROOT / p).read_bytes()) != d]
    source_drift = []
    for name, digest in build['source_sha256'].items():
        if name.startswith(('scripts/', 'backend/', 'docs/')):
            path = ROOT / name
        elif name.startswith('metadata/') and name != 'metadata/workspace-definition.json':
            path = ROOT / 'docs/evaluation/p3/public-source-completion-v1' / Path(name).name
        elif name == 'guide/annotation-guide-v1.md':
            path = ROOT / 'docs/evaluation/p3/annotation-guide-v1.md'
        elif name == 'guide/annotation-guide-continuation-v1.md':
            path = ROOT / 'docs/evaluation/p3/public-train-dev-160-reviewed-v1/annotation-guide-continuation-v1.md'
        elif name == 'guide/owner-workspace-guide.md':
            path = ROOT / 'docs/evaluation/p3/owner-annotation-workspace-v1/guide.md'
        elif name == 'owner-workspace':
            path = BASE / 'owner-workspace.sh'
        else:
            continue
        if sha(path.read_bytes()) != digest:
            source_drift.append(name)
    bundle = ROOT / 'backend/var/p3-owner-annotation-tools-v1/owner-annotation-tools.tar.gz'
    archive_match = sha(bundle.read_bytes()) == build['archive_sha256']
    links, missing = 0, []
    for name in ('README.md', 'TODO.md', 'docs/evaluation/p3/README.md', 'docs/implementation/README.md',
                 'docs/implementation/2026-10-09-p3-owner-annotation-workspace.md',
                 'docs/evaluation/p3/owner-annotation-workspace-v1/guide.md'):
        path = ROOT / name
        for target in re.findall(r'\]\(([^)]+)\)', path.read_text(encoding='utf-8')):
            if target.startswith(('#', 'http:', 'https:', 'mailto:', 'app:', 'codex:')):
                continue
            local = unquote(target.split('#', 1)[0].strip('<>'))
            if local:
                links += 1
                check = (path.parent / local).resolve()
                if not check.exists() and check != output / 'verification.json':
                    missing.append({'file': name, 'target': target})
    result = {'protected_files': len(baseline), 'protected_drift': drift,
              'quality_code_drift': code_drift, 'package_source_drift': source_drift,
              'archive_sha256_verified': archive_match, 'runtime_deployment_passed': deployment['passed'],
              'quality_passed': quality['passed'], 'public_source_audit': audit,
              'checked_links': links, 'missing_links': missing,
              'questions_authored': deployment['questions_authored'], 'controls_authored': deployment['controls_authored'],
              'private_content_read': False, 'formal_acceptance': False,
              'engineering_privileged_isolation_verified': False}
    result['passed'] = not drift and not code_drift and not source_drift and not missing and archive_match and deployment['passed'] and quality['passed']
    (output / 'verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'public_source_audit'}, ensure_ascii=False))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
