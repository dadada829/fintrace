"""核对当前文档链接、阶段代码和既有文件；不访问私有目录。"""

from pathlib import Path
from urllib.parse import unquote
import hashlib
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).parent


def main():
    output = Path(sys.argv[1]).resolve()
    docs = (
        'README.md', 'TODO.md', 'ARCHITECTURE.md', 'ROADMAP.md',
        'docs/evaluation/p3/README.md', 'docs/implementation/README.md',
        'docs/implementation/2026-10-09-p3-public-train-dev.md',
        'docs/evaluation/p3/public-train-dev-160-draft-v1/guide.md',
        'docs/evaluation/p3/public-train-dev-160-draft-v1/review.md',
        'docs/evaluation/p3/public-train-dev-160-draft-v1/continuation-addendum.md',
    )
    missing = []
    count = 0
    for name in docs:
        path = ROOT / name
        for target in re.findall(r'\]\(([^)]+)\)', path.read_text(encoding='utf-8')):
            if target.startswith(('#', 'http:', 'https:', 'mailto:', 'app:', 'codex:')):
                continue
            local = unquote(target.split('#', 1)[0].strip('<>'))
            if local:
                count += 1
                if not (path.parent / local).exists():
                    missing.append({'file': name, 'target': target})
    baseline = json.loads((BASE / 'protected-baseline.json').read_bytes())
    drift = [name for name, digest in baseline.items()
             if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest]
    code = json.loads((BASE / 'final/quality.json').read_bytes())['code_sha256']
    code_drift = [name for name, digest in code.items()
                  if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest]
    result = {'checked': count, 'missing': missing, 'protected_files': len(baseline),
              'protected_drift': drift, 'code_drift_since_verification': code_drift,
              'passed': not missing and not drift and not code_drift}
    with output.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
