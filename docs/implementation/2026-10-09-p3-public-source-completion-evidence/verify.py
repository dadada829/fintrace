"""重建公开来源完成包并核对原文件与历史；正式审计必须仍然拒绝。"""

from pathlib import Path
from urllib.parse import unquote
import hashlib
import json
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'backend'))

from scripts.p3_complete_public_sources import build


def main():
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=False)
    packet = ROOT / 'docs/evaluation/p3/public-source-completion-v1'
    result = build(ROOT, ROOT / 'backend/var/samples/p3-public-source-completion-v1', output / 'replay')
    hashes = {p.name: p.read_bytes() == (packet / p.name).read_bytes() for p in (output / 'replay').iterdir()}
    completed = subprocess.run([
        sys.executable, '-X', 'utf8', str(ROOT / 'scripts/p3_split_gold.py'), 'audit',
        '--plan', str(packet / 'document-split-v3.json'), '--gold', str(ROOT / 'docs/evaluation/p3/public-train-dev-160-draft-v1/gold.json'),
        '--access-manifest', str(ROOT / 'docs/evaluation/p3/public-train-dev-160-draft-v1/gold.access.json'),
        '--formal', '--output', str(output / 'formal-refused.json')], capture_output=True)
    (output / 'formal-refused.log').write_bytes((completed.stdout + completed.stderr).replace(b'\r\n', b'\n'))
    refusal = json.loads(completed.stdout)
    baseline = json.loads((BASE / 'protected-baseline.json').read_bytes())
    drift = [p for p, d in baseline.items() if hashlib.sha256((ROOT / p).read_bytes()).hexdigest() != d]
    quality = json.loads((BASE / 'quality/quality.json').read_bytes())
    code_drift = [p for p, d in quality['code_sha256'].items() if hashlib.sha256((ROOT / p).read_bytes()).hexdigest() != d]
    links, missing = 0, []
    for name in ('README.md', 'TODO.md', 'docs/evaluation/p3/README.md', 'docs/implementation/README.md', 'docs/implementation/2026-10-09-p3-public-source-completion.md'):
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
    final = {
        'public_sources_verified': result['public_sources_completed'],
        'registered_sources_hashed': result['total_sources_hashed'],
        'registry_documents': result['total_registered_documents'],
        'families_unchanged': result['family_assignments_unchanged'],
        'files_byte_identical': hashes, 'formal_exit_code': completed.returncode,
        'formal_missing_source_hash_gate_removed': 'source_hashes_incomplete' not in refusal['incomplete'],
        'formal_still_refused': completed.returncode == 2 and refusal['task4_formal_ready'] is False,
        'protected_files': len(baseline), 'protected_drift': drift,
        'code_drift': code_drift, 'checked_links': links, 'missing_links': missing,
        'holdout_body_read': False,
    }
    final['passed'] = all(hashes.values()) and final['formal_still_refused'] and final['formal_missing_source_hash_gate_removed'] and not drift and not code_drift and not missing
    (output / 'verification.json').write_text(json.dumps(final, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(final, ensure_ascii=False))
    return 0 if final['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
