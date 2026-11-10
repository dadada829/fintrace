"""离线核对方案修订与既有归档；仅写本审查目录。"""
from pathlib import Path
import difflib
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PLAN = ROOT/'docs/plans/2026-10-28-other-table-facts-repair-proposal.md'
HANDOFF = ROOT/'docs/implementation/2026-10-27-p5-upload-index-facts-handoff.md'
REVIEW = ROOT/'docs/review/2026-10-30-other-table-plan-review.md'
inventory_path = ROOT/'docs/review/2026-10-28-other-table-inventory-evidence/inventory.json'
data = inventory_path.read_bytes()
docs = json.loads(data)['documents']
counts = {'documents': len(docs), 'tables': sum(d['table_count'] for d in docs),
          'references': sum(len(d['references']) for d in docs),
          'same_value_references': sum(bool(ref['existing_same_value_candidate_sources']) for d in docs for ref in d['references'])}
text = PLAN.read_text(encoding='utf-8')
checks = {
    'F-01': all(s in text for s in ['三份原件的九张主表已识别', 'property_plant_equipment', 'Nokia']),
    'F-02': 'HTML 附注工程无需以 PDF 正文修复完成作为代码依赖' in text,
    'F-03': all(s in text for s in ['ingest/store.py', '写入校验必须先于同值去重', '不构成独立第二来源']),
    'F-04': all(s in text for s in ['producer_version', '严格核对数据类字段集合', '命中旧作业不能算新规则生效']),
    'F-05': all(s in text for s in ['17/17', '专用空验收库', '不计为自然新增事实']),
    'F-06': all(s in text for s in ['rebuild_table_chunks', '旧新定位映射', '失败回到原候选路由']),
    'F-07': all(s in text for s in ['允许数均为 0', '未覆盖类型', '双 worker 竞争']),
}
errors = [k for k,v in checks.items() if not v]
if counts != {'documents':3,'tables':259,'references':17,'same_value_references':17}:
    errors.append('archived_inventory_counts_changed')
snapshots = {}
for path, name in [(PLAN,'proposal.diff'), (HANDOFF,'handoff.diff')]:
    old = (HERE/'before'/path.name).read_bytes()
    snapshots[path.name] = {'before_sha256':hashlib.sha256(old).hexdigest(),'after_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    (HERE/name).write_text(''.join(difflib.unified_diff(old.decode('utf-8').splitlines(True),path.read_text(encoding='utf-8').splitlines(True),fromfile='before/'+path.name,tofile=path.name)),encoding='utf-8')
sources = {
    'backend/app/facts/extractor.py':['if kind == "other"','default_period_type(table.statement_kind)','metric.statement is not'],
    'backend/app/facts/committer.py':['inline_scope_contexts','source_metric_contexts','report.duplicates += 1'],
    'backend/app/facts/production.py':['producer_version == self.producer_version','if existing:','directory.rglob'],
    'backend/app/facts/source_snapshot.py':['actual != expected','legacy_table','VERSION ='],
    'backend/app/facts/chunk_lifecycle.py':['必须重新摄取文档','仍被事实引用','delete(ChunkEmbedding)'],
    'backend/app/facts/authority.py':['table.source_authority !='],
    'docs/review/2026-10-30-other-table-plan-review-evidence/before/2026-10-28-other-table-facts-repair-proposal.md':['阶段 A','NVIDIA','PDF 路径','现有 `commit_facts`','泛化','向量可以复用'],
}
evidence = {}
for name, needles in sources.items():
    body = (ROOT/name).read_bytes()
    evidence[name] = {'sha256':hashlib.sha256(body).hexdigest(),'matches':[{'line':i,'text':s} for i,s in enumerate(body.decode('utf-8').splitlines(),1) if any(n in s for n in needles)]}
links = 0
for path in [PLAN, REVIEW]:
    body = path.read_text(encoding='utf-8')
    if body.count('```') % 2: errors.append(path.name+': unclosed fence')
    for target in re.findall(r'\]\(([^)]+)\)',body):
        if '://' in target: continue
        links += 1
        filename, _, anchor = target.partition('#')
        dest = (path.parent/filename).resolve()
        if dest == HERE/'verification.json': continue
        if not dest.is_file(): errors.append('missing '+target)
        elif anchor:
            headings=re.findall(r'^#+\s+(.+)$',dest.read_text(encoding='utf-8-sig'),re.M)
            if anchor not in [re.sub(r'[^\w\- ]','',h.lower()).replace(' ','-') for h in headings]: errors.append('missing anchor '+target)
    lines=body.splitlines()
    for i,s in enumerate(lines):
        if s.rstrip()!=s: errors.append(path.name+': whitespace')
        if s.startswith('|') and (i==0 or not lines[i-1].startswith('|')):
            if i+1==len(lines) or not re.fullmatch(r'[| :\-]+',lines[i+1]): errors.append(path.name+': table header')
result={'revision_checks':checks,'archived_inventory_counts':counts,'inventory_sha256':hashlib.sha256(data).hexdigest(),'local_links_checked':links,'snapshots':snapshots,'source_evidence':evidence,'errors':errors}
(HERE/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k not in {'snapshots','source_evidence'}},ensure_ascii=False))
raise SystemExit(bool(errors))
