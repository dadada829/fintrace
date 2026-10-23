"""封存本候选最终有效公开材料；失败原件只登记摘要，正文/密钥不复制。"""
import hashlib,json,re,sys,xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
WORK=Path(__file__).resolve().parent
PUBLIC=ROOT/'docs/review/2026-10-23-p6-report-qualification-evidence'
sys.path.insert(0,str(ROOT))
from scripts.p6_unified_acceptance import load_candidate,status,write_json
from scripts.p6_windows_evidence import FILES as WINDOWS_FILES
from scripts.p6_latency_evidence import FILES as LATENCY_FILES
CANDIDATE=WORK/'candidate'
candidate,fingerprint=load_candidate(CANDIDATE)
qualified=status(CANDIDATE)
assert qualified['status']=='passed' and qualified['production_enabled'] is False
PUBLIC.mkdir(exist_ok=False)
redactions=[]

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def copy(source,relative):
    raw=source.read_bytes()
    if re.search(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',raw):
        raise ValueError('PrivateKeyInPublicWhitelist')
    pattern=r'(?i)([a-z][a-z0-9+.-]*://)[^/\s<>"\x27]+@'
    if raw.startswith((b'\xff\xfe',b'\xfe\xff')):
        clean,count=re.subn(pattern,r'\1[REDACTED]@',raw.decode('utf-16'))
        clean=clean.encode('utf-16')
    else:
        clean,count=re.subn(pattern.encode('ascii'),rb'\1[REDACTED]@',raw)
    target=PUBLIC/relative
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_bytes(clean)
    if count:
        redactions.append({'path':relative,'original_sha256':sha(raw),'public_sha256':sha(clean),'uri_userinfo_redactions':count})

for name in ('candidate.json','candidate.sha256','collection.json','collection.log'):
    copy(CANDIDATE/name,'candidate/'+name)
for group,proof in qualified['groups'].items():
    relative=group+'/'+proof['attempt']
    attempt=CANDIDATE/relative
    for name in ('receipt.json','execution.json','junit.xml','pytest.log'):
        copy(attempt/name,'candidate/'+relative+'/'+name)
    if group=='report_export':
        receipt=json.loads((attempt/'receipt.json').read_text(encoding='utf-8'))
        evidence=[attempt/name for name in receipt['evidence_hashes']]
    else:
        evidence=sorted((attempt/'evidence').glob('*.json'))
    for path in evidence:
        copy(path,'candidate/'+path.relative_to(CANDIDATE).as_posix())
for gate,proof in qualified['external'].items():
    attempt=CANDIDATE/'external'/gate/proof['attempt']
    names=['receipt.json']
    names += list(LATENCY_FILES) if gate=='isolated_latency' else ['evidence/'+n for n in WINDOWS_FILES]
    for name in names:
        copy(attempt/name,'candidate/'+(attempt/name).relative_to(CANDIDATE).as_posix())
for name in ('source-hooks-junit.xml','source-hooks.log','source-commit-message.txt','contract-006.xml','contract-006.log','recovery-001.xml','recovery-001.log','native-preflight-003.log','ruff.log','mypy.log','windows-controller.json','windows-environment.json','windows-root.txt','windows-prepare.log','windows-user-directories.log','directories-user-3.log','windows-finish.log','register.log','windows-cleanup.log','database-cleanup.json','check_cleanup.py','write_docs.py','verify_delivery.py','run_qualification.py','windows_controller.py','prepare_windows_user.ps1','prepare_windows_directories.ps1','prepare_windows_owned.ps1','seal.py'):
    path=WORK/name
    if path.is_file():
        copy(path,'execution/'+name)
for path in sorted(WORK.glob('qualification-*.log')):
    copy(path,'execution/'+path.name)
root=Path((WORK/'windows-root.txt').read_text().strip())
for name in ('inbox/application-console.log','inbox/application-exit.txt','tooling/application-run.ps1'):
    copy(root/name,'execution/windows-public/'+name)
write_json(PUBLIC/'candidate-status.json',qualified)
write_json(PUBLIC/'source-bindings.json',{'code_commit':candidate['base_commit'],'candidate_sha256':fingerprint,'sources':candidate['sources']})
write_json(PUBLIC/'redactions.json',{'files':redactions})

def junit(path):
    rows=list(ET.parse(path).getroot().iter('testcase'))
    return {'tests':len(rows),**{key:sum(bool(row.findall(tag)) for row in rows) for key,tag in [('failures','failure'),('errors','error'),('skipped','skipped')]}}

failed=[]
for name in ('contract-001.xml','contract-003.xml','contract-005.xml'):
    path=WORK/name
    if path.is_file():
        failed.append({'path':path.relative_to(ROOT).as_posix(),'sha256':sha(path.read_bytes()),'qualified':False,**junit(path)})
for name in ('native-preflight.log','native-preflight-002.log','windows-controller-002-failed.json','windows-controller-003-failed.json','directories-user.log','directories-user-2.log'):
    path=WORK/name
    if path.is_file():
        failed.append({'path':path.relative_to(ROOT).as_posix(),'sha256':sha(path.read_bytes()),'qualified':False})
write_json(PUBLIC/'private-attempts.json',failed)
before=json.loads((CANDIDATE/'external/windows_two_identities'/qualified['external']['windows_two_identities']['attempt']/'evidence/inbox/application-before.json').read_text(encoding='utf-8-sig'))
report_attempt=CANDIDATE/'report_export'/qualified['groups']['report_export']['attempt']
browser=json.loads((report_attempt/'evidence/browser/report-signoff-export-browser.json').read_text(encoding='utf-8'))
def metadata(group,pattern):
    folder=CANDIDATE/group/qualified['groups'][group]['attempt']/'evidence'
    return [json.loads(path.read_text(encoding='utf-8')) for path in sorted(folder.glob(pattern))]
matrix=metadata('matrix','matrix-*.json')
crashes=metadata('crash','crash-*.json')
missing=metadata('crash','no-receipt-*.json')
late=metadata('late_owner','late-owner-*.json')
records=metadata('records','records-*.json')
audit=metadata('audit_database','audit-scale.json')[0]
assert len(matrix)==40 and all(row['status']=='passed' for row in matrix)
assert len(crashes)==30 and all(row['status']=='passed' and row['process_exit']!=0 and row['probe']['pid']!=row['launcher_pid'] and row['business_sends_before']==row['business_sends_after'] for row in crashes)
assert len(missing)==4 and all(row['status']=='passed' and row['final_call']=='unknown' and row['resume_attempts']==3 for row in missing)
assert len(late)==14 and all(row['new_owner_business_sends']==row['stale_local_writes']==0 for row in late)
assert len(records)==100 and all(row['secret_leaks']==0 for row in records)
assert audit['clean_events']==1000 and audit['detection_count']==90 and all(row['status']=='failed' and row['errors'] for row in audit['attacks'])
engineering={'matrix_cells':len(matrix),'real_process_terminations':len(crashes),'no_receipt_tools':len(missing),'no_receipt_resume_attempts_each':3,'late_owner_cases':len(late),'new_owner_sends':sum(row['new_owner_business_sends'] for row in late),'stale_local_writes':sum(row['stale_local_writes'] for row in late),'secret_fixtures':len(records),'secret_leaks':sum(row['secret_leaks'] for row in records),'audit_clean_events':audit['clean_events'],'audit_attacks_detected':audit['detection_count']}
results={'schema':'p6-report-unified-qualification-v1','code_commit':candidate['base_commit'],'candidate_sha256':fingerprint,'status':qualified['status'],'sources_verified':len(candidate['sources']),'groups':qualified['groups'],'tests_passed':sum(r['tests'] for r in qualified['groups'].values()),'tests_expected':sum(len(r['expected']) for r in candidate['groups'].values()),'hooks':junit(WORK/'source-hooks-junit.xml'),'focused_contract':junit(WORK/'contract-006.xml'),'report_proof_files':len(json.loads((report_attempt/'receipt.json').read_text(encoding='utf-8'))['evidence_hashes']),'report_bytes':browser['source_bytes'],'windows':qualified['external']['windows_two_identities'],'windows_storage':before['report_export'],'windows_application_python':before['python'],'windows_application_dependencies':before['dependencies'],'latency':qualified['external']['isolated_latency'],'latency_case_overlaps_governance':True,'owned_database_cleanup':json.loads((WORK/'windows-controller.json').read_text(encoding='utf-8')).get('owned_database_cleanup'),'production_enabled':False,'p6_closed':False,'model_calls':0,'pending':['human_financial_signoff','production_lifecycle'],'scope':'真实发布报告与Chrome/本地MCP/SQLite工程链路；Windows控制输入只验证存储与权限。'}
assert results['tests_passed']==results['tests_expected']
results['engineering']=engineering
assert results['owned_database_cleanup']=='passed'
write_json(PUBLIC/'results.json',results)
(PUBLIC/'README.md').write_text('# P6 报告导出新候选资格证据\n\n[最终结果](results.json)、[入口状态](candidate-status.json)、[源码绑定](source-bindings.json)及[实施记录](../../implementation/2026-10-23-p6-report-qualification.md)。\n\ncandidate/ 仅保存本候选最终有效尝试的白名单材料：冻结清单/收集身份、JUnit、日志、执行锁记录、回执及具名 JSON 元数据。真实报告组的 19 份正文边界、授权竞争、Chrome 和备份恢复证明由回执逐文件绑定。Windows 证据包含两实际身份和独立 MCP 子进程身份、数据库/WAL/SHM ACL、只读拒绝和重启回读。\n\n失败原件保留于 backend/var 私有工作目录，private-attempts.json 登记摘要；不能复用或拼接其成绩。Chrome profile、数据库文件、报告正文、私钥、client.json、private/state.json 与凭据不归档。URI 用户信息替换若发生，redactions.json 记录原始与公开摘要；资格由原始候选实际验得，SHA256SUMS.json 校验公开字节。\n\n复跑必须使用全新 backend/var 目录：freeze、独立 latency、逐组 run，Windows 必须绑定新指纹/nonce 和全新隔离目录。execution/ 的一次性编排仅供追溯，不要从归档路径原地执行。工程通过不代表财务内容人工签核或生产启用。\n',encoding='utf-8')
write_json(PUBLIC/'SHA256SUMS.json',{'algorithm':'sha256','files':[{'path':p.relative_to(PUBLIC).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())} for p in sorted(PUBLIC.rglob('*')) if p.is_file()]})
print(json.dumps({k:results[k] for k in ('status','code_commit','candidate_sha256','tests_passed','tests_expected','hooks','report_bytes','report_proof_files','owned_database_cleanup')},ensure_ascii=False))
