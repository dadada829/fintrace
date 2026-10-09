"""独立重放六份资格元数据及拒绝路径；不读取私有报告/Gold，也不消费批次。"""

from pathlib import Path
import argparse
import copy
import hashlib
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from pydantic import ValidationError
from scripts.p3_gold_contract import canonical_sha256
from scripts.p3_split_contract import DocumentPlan, Qualification, RosterDocument, SplitArtifact, make_document_plan


def refused(model, payload):
    try:
        model.model_validate(payload)
    except ValidationError:
        return True
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    if args.output_dir.exists():
        raise FileExistsError('不覆盖既有验证')
    package = ROOT / 'docs/evaluation/p3/holdout-qualification-v1'
    index = json.loads((package/'qualification-index.json').read_bytes())
    review = json.loads((package/'family-review-request.json').read_bytes())
    review_digest = review.pop('artifact_sha256')
    family = json.loads((package/'owner-family-review.json').read_bytes())
    plan = DocumentPlan.model_validate_json((package/'document-split-v2.json').read_bytes())
    old = DocumentPlan.model_validate_json((ROOT/'docs/evaluation/p3/document-split-v1.json').read_bytes())
    split = SplitArtifact.model_validate_json((package/'split-v2.json').read_bytes())
    live = json.loads((package/'private-source-inventory.json').read_bytes())
    inventory = {r['filename'].rsplit('.',1)[0]:r for r in live['files']}
    source_raw = (package/'source-roster-owner-declarations.json').read_bytes()
    source = json.loads(source_raw)
    candidates = {r['candidate_id']:r for r in source['new_candidates']}
    docs = {d.document_id:d for d in plan.roster.documents}
    checks = {
        'all_record_hashes_verified': all(hashlib.sha256((package/n).read_bytes()).hexdigest()==digest for n,digest in index['record_hashes'].items()),
        'family_request_hash_verified': canonical_sha256(review)==review_digest==family['review_artifact_sha256']==index['review_artifact_sha256'],
        'owner_response_bound': family['response']=='无其他关联，家族复核通过' and family['question_item_id']=='call_b12cd5d9842c4186bd3a023742283707/0',
        'original_declarations_bound': hashlib.sha256(source_raw).hexdigest()==review['source_roster_sha256']==plan.roster.upstream_roster_sha256,
        'six_physical_sources_match': len(inventory)==6 and all(inventory[r['document_id']]['source_sha256']==r['source_sha256']==docs[r['document_id']].source_sha256 for r in review['documents']),
        'eighteen_ordinary_role_denials': all(not yes for r in inventory.values() for yes in r['ordinary_role_readable'].values()) and sum(len(r['ordinary_role_readable']) for r in inventory.values())==18,
        'family_assignments_unchanged': plan.groups==old.groups and make_document_plan(plan.roster, old.seed)==plan,
        'six_qualified_declarations_counted': split.audit['qualified_holdout_documents_declared']==index['qualified_holdout_documents_declared']==split.audit['holdout_minimum']==6,
        'original_fifty_public_questions_registered': len(split.questions)==50 and split.audit['matrix']['train']['questions']==50,
        'formal_and_isolation_not_upgraded': all(index[k] is False for k in ('vm_engineering_isolation_verified','host_isolation_verified','corpus_binding_verified','formal_acceptance','task4_formal_ready')) and split.formal_acceptance is False and split.task4_formal_ready is False,
    }
    references = 0
    for key, payload in index['qualifications'].items():
        qualification = Qualification.model_validate(payload)
        if docs[key].qualification != qualification:
            raise ValueError('plan 的资格与独立收据不一致')
        for name, digest in [('license-record.json',qualification.license_record_sha256),
                             ('exposure-record.json',qualification.exposure_record_sha256)]:
            raw = (package/f'documents/{key}/{name}').read_bytes()
            record = json.loads(raw)
            if hashlib.sha256(raw).hexdigest()!=digest or record['source_sha256']!=qualification.source_sha256:
                raise ValueError('声明收据摘要/来源不一致')
            declaration_key = 'license_review' if name=='license-record.json' else 'exposure'
            if record['declaration']!=candidates[key][declaration_key] or record['declared_by']!='project_owner':
                raise ValueError('既有负责人声明被改写')
            references += 1
        if hashlib.sha256((package/'owner-family-review.json').read_bytes()).hexdigest()!=qualification.family_review_sha256:
            raise ValueError('负责人家族复核摘要不符')
        references += 1
    checks['eighteen_qualification_references_verified'] = references==18
    example = next(d for d in plan.roster.documents if d.qualification is not None)
    example_payload = example.model_dump(mode='json')
    wrong_source = copy.deepcopy(example_payload)
    wrong_source['qualification']['source_sha256'] = '0'*64
    checks['wrong_source_receipt_refused'] = refused(RosterDocument,wrong_source)
    wrong_role = copy.deepcopy(example_payload['qualification'])
    wrong_role['prepared_by'] = 'engineer'
    checks['engineering_owner_impersonation_refused'] = refused(Qualification,wrong_role)
    missing_family = copy.deepcopy(example_payload['qualification'])
    missing_family.pop('family_review_sha256')
    checks['missing_family_receipt_refused'] = refused(Qualification,missing_family)
    args.output_dir.mkdir(parents=True,exist_ok=False)
    command = [sys.executable,'-X','utf8',str(ROOT/'scripts/p3_split_gold.py'),'audit',
               '--plan',str(package/'document-split-v2.json'),
               '--gold',str(ROOT/'docs/evaluation/p3/guideline-pilot-50-draft-v1/gold.json'),
               '--access-manifest',str(ROOT/'docs/evaluation/p3/guideline-pilot-50-draft-v1/gold.access.json'),
               '--formal','--output',str(args.output_dir/'formal-refused-split.json')]
    completed = subprocess.run(command,cwd=ROOT,capture_output=True)
    formal = json.loads(completed.stdout)
    (args.output_dir/'formal-refusal.json').write_text(json.dumps(formal,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
    checks['formal_entry_still_refused'] = completed.returncode==2 and formal['formal_acceptance'] is False and formal['task4_formal_ready'] is False
    checks['qualification_gaps_removed_only'] = 'holdout_qualification_receipts_incomplete' not in formal['incomplete'] and 'qualified_unseen_holdout_ratio_below_20_percent' not in formal['incomplete'] and 'live_private_isolation_not_verified' in formal['incomplete']
    result = {'checks':checks,'passed_checks':sum(checks.values()),'failed_checks':sum(not yes for yes in checks.values()),
              'passed':all(checks.values()),'qualified_holdout_documents_declared':6,
              'registered_reports':split.audit['unique_documents'],'minimum':split.audit['holdout_minimum'],
              'qualification_references':references,'family_assignments_unchanged':True,
              'formal_cli_exit_code':completed.returncode,'formal_acceptance':False,'task4_formal_ready':False}
    (args.output_dir/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(result,ensure_ascii=False))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
