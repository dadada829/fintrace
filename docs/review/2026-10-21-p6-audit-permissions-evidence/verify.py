import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[3]
WORK=Path(__file__).resolve().parent
RAW=ROOT/'docs/review/2026-10-21-p6-audit-permissions-evidence'
manifest=json.loads((RAW/'SHA256SUMS.json').read_text(encoding='utf-8'))
paths=[(RAW/row['path']).relative_to(ROOT).as_posix() for row in manifest['files']]
raw=subprocess.check_output(['git','cat-file','--batch'],input=''.join(f'HEAD:{p}\n' for p in paths).encode(),cwd=ROOT)
offset=0
for path,row in zip(paths,manifest['files'],strict=True):
    end=raw.index(b'\n',offset)
    header=raw[offset:end].split()
    assert header[1]==b'blob',path
    size=int(header[2]); offset=end+1
    blob=raw[offset:offset+size]; offset+=size+1
    assert len(blob)==row['bytes'] and hashlib.sha256(blob).hexdigest()==row['sha256'],path
assert offset==len(raw)
candidate=json.loads((WORK/'candidate.json').read_text(encoding='utf-8'))
for row in candidate['source_files']+candidate['dependencies']:
    assert hashlib.sha256((ROOT/row['path']).read_bytes()).hexdigest()==row['sha256'],row['path']
result=json.loads((WORK/'results.json').read_text(encoding='utf-8'))
for row in candidate['source_files']:
    blob=subprocess.check_output(['git','show',f"{result['code_commit']}:{row['path']}"],cwd=ROOT)
    assert hashlib.sha256(blob).hexdigest()==row['sha256'],row['path']
print(json.dumps({'committed_raw_files_verified':len(paths),'sources_and_dependencies_verified':len(candidate['source_files'])+len(candidate['dependencies']),'unit_cases':result['mandatory_worktree_unit_cases']}))
