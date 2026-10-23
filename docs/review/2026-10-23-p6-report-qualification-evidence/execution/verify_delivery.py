"""交付只读复核：公开摘要、新候选与原有 P3 工作区保持。"""
import hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
WORK=Path(__file__).resolve().parent
PUBLIC=ROOT/'docs/review/2026-10-23-p6-report-qualification-evidence'
sys.path.insert(0,str(ROOT))
from scripts.p6_unified_acceptance import load_candidate,status
rows=json.loads((PUBLIC/'SHA256SUMS.json').read_text(encoding='utf-8'))['files']
for row in rows:
    path=PUBLIC/row['path']
    assert path.resolve().is_relative_to(PUBLIC.resolve()) and not path.is_symlink()
    raw=path.read_bytes()
    assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256']
candidate,fingerprint=load_candidate(WORK/'candidate')
qualified=status(WORK/'candidate')
assert qualified['status']=='passed' and qualified['production_enabled'] is False
paths=['ROADMAP.md','TODO.md','docs/adr/README.md','docs/implementation/README.md']
patch=subprocess.check_output(['git','diff','--no-ext-diff','--unified=0','--',*paths],cwd=ROOT).decode('utf-8')
original=(ROOT/'backend/var/p6-formal-latency-20261022/p3-original-unstaged.patch').read_text(encoding='utf-8')
def additions(body):
    return [line for line in body.splitlines() if line.startswith('+') and not line.startswith('+++')]
assert additions(patch)==additions(original) and len(additions(patch))==12
assert not [line for line in patch.splitlines() if line.startswith('-') and not line.startswith('---')]
result={'status':qualified['status'],'candidate_sha256':fingerprint,'archive_files_verified':len(rows),'tests':sum(r['tests'] for r in qualified['groups'].values()),'original_p3_added_lines_preserved':12,'production_enabled':False}
(WORK/'delivery-verification.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result))
