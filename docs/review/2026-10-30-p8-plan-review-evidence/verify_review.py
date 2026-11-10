"""核对本次文档修订；不执行业务评测或访问外部服务。"""
from pathlib import Path
import difflib
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PLAN = ROOT / 'docs/implementation/2026-10-30-p8-master-plan.md'
ADR = ROOT / 'docs/adr/0067-unified-evaluation-and-release-evidence.md'
REVIEW = ROOT / 'docs/review/2026-10-30-p8-plan-review.md'
errors = []
text = PLAN.read_text(encoding='utf-8')
checks = {
    'F-01': '前阶段硬门、数据、权限、预算和实验消费协议齐备' not in text and '开发质量与工程准入' in text,
    'F-02': all(s in text for s in ['native_exit_code', 'engineering_status', '不把所有退出 2', '官方来源不足']),
    'F-03': all(s in text for s in ['variant_id', 'environment_id', 'attempt_id', '禁止命中上一次', '不参与自身候选哈希']),
    'F-04': all(s in text for s in ['不继承开发进程', 'HTTP 重定向', '自有子进程树', '只读角色']),
    'F-05': all(s in text for s in ['仅跳过末端校验', '两种比较不能重复计', '相同原始输入']),
    'F-06': all(s in text for s in ['nearest-rank', '不足十份完整报告的轮次', '主时钟含等待']),
}
errors.extend(k for k, value in checks.items() if not value)
snapshots = {}
for path, diffname in [(PLAN, 'master-plan.diff'), (ADR, 'adr.diff')]:
    before = HERE / 'before' / path.name
    old = before.read_bytes()
    snapshots[path.name] = {'before_sha256': hashlib.sha256(old).hexdigest(), 'after_sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
    diff = difflib.unified_diff(old.decode('utf-8').splitlines(True), path.read_text(encoding='utf-8').splitlines(True), fromfile='before/'+path.name, tofile=path.name)
    (HERE/diffname).write_text(''.join(diff), encoding='utf-8')
links = 0
for path in [PLAN, ADR, REVIEW]:
    body = path.read_text(encoding='utf-8')
    if body.count('```') % 2:
        errors.append(path.name+': unclosed code fence')
    for target in re.findall(r'\]\(([^)]+)\)', body):
        if '://' in target:
            continue
        links += 1
        name, _, anchor = target.partition('#')
        dest = (path.parent/name).resolve()
        if dest == HERE/'verification.json':
            continue
        if not dest.is_file():
            errors.append(path.name+': missing '+target)
        elif anchor:
            heads = re.findall(r'^#+\s+(.+)$', dest.read_text(encoding='utf-8-sig'), re.M)
            if anchor not in [re.sub(r'[^\w\- ]', '', h.lower()).replace(' ', '-') for h in heads]:
                errors.append(path.name+': missing anchor '+target)
    lines = body.splitlines()
    for i, line in enumerate(lines):
        if line.rstrip() != line:
            errors.append(path.name+': trailing whitespace')
        if line.startswith('|') and (i == 0 or not lines[i-1].startswith('|')):
            if i+1 >= len(lines) or not re.fullmatch(r'[| :\-]+', lines[i+1]):
                errors.append(path.name+': missing table separator')
result = {'document_revision_checks': checks, 'local_links_checked': links, 'snapshots': snapshots, 'errors': errors}
(HERE/'verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
print(json.dumps(result, ensure_ascii=False))
raise SystemExit(bool(errors))
