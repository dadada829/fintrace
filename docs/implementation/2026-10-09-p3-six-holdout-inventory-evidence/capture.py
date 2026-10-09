"""只返回已登记六份私有源文件的摘要/大小/权限；不输出正文、Gold 或凭证。"""

from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from scripts.p3_gold_contract import canonical_sha256
from scripts.p3_split_contract import DocumentPlan, audit_registry

NAMES = {
    'crm-2024': 'Salesforce 2024', 'ibm-2024': 'IBM 2024', 'v-2024': 'Visa 2024',
    'ashare-601166-2023': '兴业银行 2023', 'ashare-002415-2023': '海康威视 2023',
    'ashare-600309-2023': '万华化学 2023',
}
REMOTE = r'''
import hashlib, json, os, stat, subprocess
names = ['crm-2024.htm', 'ibm-2024.htm', 'v-2024.htm',
         'ashare-601166-2023.PDF', 'ashare-002415-2023.PDF', 'ashare-600309-2023.PDF']
base = '/root/fintrace-p3-holdout/incoming'
rows = []
for name in names:
    path = os.path.join(base, name)
    info = os.lstat(path)
    if not stat.S_ISREG(info.st_mode) or os.path.realpath(path) != path:
        raise ValueError('Unexpected registered source path')
    digest = hashlib.sha256()
    with open(path, 'rb') as source:
        while True:
            chunk = source.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    readable = {}
    for user in ('fintrace-engineer', 'fintrace-p3-runner', 'fintrace-p3-scorer'):
        with open(os.devnull, 'wb') as sink:
            code = subprocess.call(['runuser', '-u', user, '--', 'test', '-r', path], stdout=sink, stderr=sink)
        if code not in (0, 1):
            raise ValueError('Access probe could not execute')
        readable[user] = code == 0
    rows.append({'filename': name, 'source_sha256': digest.hexdigest(), 'bytes': info.st_size,
                 'uid': info.st_uid, 'gid': info.st_gid, 'mode': oct(stat.S_IMODE(info.st_mode)),
                 'ordinary_role_readable': readable})
print(json.dumps({'files': rows, 'report_text_returned': False, 'gold_read': False,
                  'credential_read': False, 'candidate_execution': False}))
'''


def entity(doc):
    raw = doc.entity_key.lower()
    if doc.market == 'A_SHARE':
        return raw.removeprefix('sh').removeprefix('sz')
    return str(int(raw))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    if args.output_dir.exists():
        raise FileExistsError('不覆盖既有盘点')
    source = ROOT / 'docs/evaluation/p3/source-roster-draft-v1.json'
    source_raw = source.read_bytes()
    source_roster = json.loads(source_raw)
    plan_raw = (ROOT / 'docs/evaluation/p3/document-split-v1.json').read_bytes()
    plan = DocumentPlan.model_validate_json(plan_raw)
    index = {d.document_id: d for d in plan.roster.documents}
    candidates = {d['candidate_id']: d for d in source_roster['new_candidates']
                  if d['proposed_split'] == 'holdout'}
    if set(candidates) != set(NAMES):
        raise ValueError('预登记六份候选有漂移')
    command = ['ssh', '-i', str(Path.home()/'.ssh/fintrace_vm'), '-o', 'BatchMode=yes',
               '-o', 'IdentitiesOnly=yes', '-o', 'ConnectTimeout=8',
               'root@192.168.100.128', 'python -']
    completed = subprocess.run(command, input=REMOTE.encode(), capture_output=True)
    if completed.returncode:
        raise RuntimeError('VM 元数据盘点失败，未接收任何正文：' + completed.stderr.decode(errors='replace'))
    live = json.loads(completed.stdout)
    files = {r['filename'].rsplit('.', 1)[0]: r for r in live['files']}
    audit = audit_registry(plan, [])
    rows = []
    for key in sorted(NAMES):
        doc = index[key]
        declaration = candidates[key]
        physical = files[key]
        if not (physical['source_sha256'] == doc.source_sha256 == declaration['source_sha256']):
            raise ValueError('实际私有字节与登记摘要不符：' + key)
        if plan.index()[key].split != 'holdout':
            raise ValueError('候选不在预登记 Holdout')
        peers = [d for d in plan.roster.documents if d.document_id != key]
        family = [d.document_id for d in peers if d.family_id.casefold() == doc.family_id.casefold()]
        same_entity = [d.document_id for d in peers if d.market == doc.market and entity(d) == entity(doc)]
        same_report = [d.document_id for d in peers if d.market == doc.market and entity(d) == entity(doc)
                       and d.report_year == doc.report_year]
        same_hash = [d.document_id for d in peers if d.source_sha256 == doc.source_sha256]
        edges = [e.model_dump(mode='json') for e in plan.roster.document_links if key in (e.left, e.right)]
        rows.append({'document_id': key, 'name': NAMES[key], 'entity_key': doc.entity_key,
                     'market': doc.market, 'report_year': doc.report_year, 'family_id': doc.family_id,
                     'source_url': declaration['source_url'], 'source_sha256': doc.source_sha256,
                     'bytes': physical['bytes'], 'ordinary_role_readable': physical['ordinary_role_readable'],
                     'file_mode': physical['mode'], 'owner_exposure_declaration': declaration['exposure'],
                     'owner_license_declaration': declaration['license_review'],
                     'existing_qualification_receipt': doc.qualification.model_dump(mode='json') if doc.qualification else None,
                     'same_entity_registered_documents': same_entity,
                     'same_report_registered_documents': same_report,
                     'same_family_registered_documents': family,
                     'same_bytes_registered_documents': same_hash, 'registered_document_links': edges})
    review = {'schema_version': 'p3-holdout-family-review-request-v1', 'status': 'pending_owner_family_review',
              'source_roster_sha256': hashlib.sha256(source_raw).hexdigest(),
              'document_plan_sha256': plan.fingerprint, 'documents': rows,
              'review_scope': '确认六份候选在登记清单之外没有需合并的镜像/更正/关联报告；不重复要求已登记的未见/许可声明。',
              'private_download_hash_verified': True, 'independent_family_review_complete': False,
              'vm_engineering_isolation_verified': False, 'host_isolation_verified': False,
              'task4_formal_ready': False}
    review['artifact_sha256'] = canonical_sha256(review)
    summary = {'files_present': len(files), 'source_hashes_verified': len(rows),
               'total_bytes': sum(r['bytes'] for r in rows),
               'ordinary_role_denials': sum(not yes for r in rows for yes in r['ordinary_role_readable'].values()),
               'ordinary_role_probes': len(rows)*3,
               'owner_unseen_declarations': sum(r['owner_exposure_declaration']=='owner_certified_unseen' for r in rows),
               'owner_license_confirmations': sum(r['owner_license_declaration']=='owner_confirmed_2026-10-06' for r in rows),
               'registered_family_collisions': sum(bool(r[k]) for r in rows for k in ('same_entity_registered_documents', 'same_report_registered_documents', 'same_family_registered_documents', 'same_bytes_registered_documents', 'registered_document_links')),
               'qualified_holdout_documents_declared': audit['qualified_holdout_documents_declared'],
               'missing_qualification_receipts': sum(r['existing_qualification_receipt'] is None for r in rows),
               'holdout_minimum': audit['holdout_minimum'], 'review_artifact_sha256': review['artifact_sha256'],
               'report_text_returned': False, 'gold_read': False, 'credential_read': False,
               'formal_acceptance': False, 'task4_formal_ready': False}
    args.output_dir.mkdir(parents=True, exist_ok=False)
    for name, value in [('live.json', live), ('family-review.json', review), ('summary.json', summary)]:
        (args.output_dir/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
    text = ['# 六份私有报告：家族元数据待负责人复核', '',
            '六份报告已实际下载且摘要一致。既有未见及许可声明保留。请确认清单之外是否还有镜像、更正或关联报告需要归为同一家族；这里没有分析报告正文，也未裁决内容近重复。', '',
            '| 候选 | 实际字节数 | source SHA-256 | 同主体/同报告/同家族/同字节/关联边命中 |',
            '|---|---:|---|---|']
    for row in rows:
        matches = {k: row[k] for k in ('same_entity_registered_documents','same_report_registered_documents','same_family_registered_documents','same_bytes_registered_documents','registered_document_links') if row[k]}
        text.append(f"| {row['name']} (`{row['document_id']}`) | {row['bytes']} | `{row['source_sha256']}` | {json.dumps(matches,ensure_ascii=False)} |")
    text += ['', '预登记 30 份报告，六份 Holdout 均为单独家族；未修改切分。没有登记关联命中也不代表自动证明不存在未登记别名。', '',
             '家族复核结论绑定本表的 JSON 包摘要：`'+review['artifact_sha256']+'`。', '',
             '项目 Qualification 要求 source、license、exposure、family 四项摘要及 project_owner 声明。当前缺完整资格收据；生成该收据前需取得本表的实际负责人家族复核结论。', '',
             '普通角色均不可读源文件，但工程原密钥仍可登录 root，管理员/宿主机隔离未成立；不把元数据资格补齐当成正式密封通过。', '']
    (args.output_dir/'review.md').write_text('\n'.join(text),encoding='utf-8',newline='\n')
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
