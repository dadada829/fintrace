"""归档实际负责人家族结论和既有声明，补齐资格元数据；不读取报告正文。"""

from pathlib import Path
import argparse
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).parent
sys.path.insert(0, str(ROOT))
from scripts.p3_gold_contract import canonical_sha256
from scripts.p3_split_contract import DocumentPlan, Qualification, SplitRoster, audit_registry, make_document_plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    if args.output_dir.exists():
        raise FileExistsError('不覆盖既有资格版本')
    review_path = BASE / 'verified/family-review.json'
    review = json.loads(review_path.read_bytes())
    digest = review.pop('artifact_sha256')
    if digest != '6237696b262115161efe5bf88af4348d08bdac711afea415f1bc0b21fbbbddd4' or canonical_sha256(review) != digest:
        raise ValueError('负责人确认的家族包摘要不符')
    source_raw = (ROOT / 'docs/evaluation/p3/source-roster-draft-v1.json').read_bytes()
    if hashlib.sha256(source_raw).hexdigest() != review['source_roster_sha256']:
        raise ValueError('原声明来源漂移')
    old = DocumentPlan.model_validate_json((ROOT / 'docs/evaluation/p3/document-split-v1.json').read_bytes())
    if old.fingerprint != review['document_plan_sha256']:
        raise ValueError('出题前家族计划漂移')
    roster = old.roster.model_dump(mode='json')
    source = json.loads(source_raw)
    candidates = {d['candidate_id']: d for d in source['new_candidates']}
    files = {
        'source-roster-owner-declarations.json': source_raw,
        'private-source-inventory.json': (BASE / 'verified/live.json').read_bytes(),
        'family-review-request.json': review_path.read_bytes(),
    }
    def add(name, value):
        body = (json.dumps(value, ensure_ascii=False, indent=2)+'\n').encode()
        files[name] = body
        return hashlib.sha256(body).hexdigest()
    family_record = {
        'schema_version': 'p3-owner-family-review-record-v1', 'status': 'reviewed',
        'declared_by': 'project_owner', 'materialized_by': 'engineering_metadata_tool',
        'basis': 'explicit_user_family_review_confirmation',
        'question_item_id': 'call_b12cd5d9842c4186bd3a023742283707/0',
        'response': '无其他关联，家族复核通过', 'recorded_at_utc': '2026-10-09T09:17:28Z',
        'review_artifact_sha256': digest,
        'review_artifact_file_sha256': hashlib.sha256(review_path.read_bytes()).hexdigest(),
        'document_ids': sorted(r['document_id'] for r in review['documents']),
        'scope': '六份预留 Holdout 的已登记及清单外镜像/更正/关联报告家族声明；不宣称内容近重复算法或隔离通过。',
    }
    family_hash = add('owner-family-review.json', family_record)
    qualifications = {}
    for row in review['documents']:
        key = row['document_id']
        declaration = candidates[key]
        if declaration['exposure'] != 'owner_certified_unseen' or declaration['license_review'] != 'owner_confirmed_2026-10-06':
            raise ValueError('不得猜测原负责人未见或许可声明')
        common = {'document_id': key, 'source_sha256': row['source_sha256'],
                  'source_url': row['source_url'], 'declared_by': 'project_owner',
                  'materialized_by': 'engineering_metadata_tool',
                  'declaration_source_roster_sha256': review['source_roster_sha256']}
        license_hash = add(f'documents/{key}/license-record.json', {
            'schema_version': 'p3-source-license-declaration-record-v1', **common,
            'declaration': declaration['license_review'],
            'basis': 'existing_owner_confirmation_in_source_roster',
        })
        exposure_hash = add(f'documents/{key}/exposure-record.json', {
            'schema_version': 'p3-source-exposure-declaration-record-v1', **common,
            'declaration': declaration['exposure'], 'declaration_history': declaration['exposure_reason'],
            'basis': 'existing_owner_attestation_in_source_roster',
            'current_inventory_report_text_returned': False,
            'current_inventory_gold_read': False, 'candidate_consumption_added': False,
        })
        qualification = Qualification(source_sha256=row['source_sha256'],
                                      license_record_sha256=license_hash,
                                      exposure_record_sha256=exposure_hash,
                                      family_review_sha256=family_hash, prepared_by='project_owner')
        qualifications[key] = qualification.model_dump(mode='json')
        add(f'documents/{key}/qualification.json', qualifications[key])
    for doc in roster['documents']:
        if doc['document_id'] in qualifications:
            if doc['qualification'] is not None:
                raise ValueError('已有资格须保留，不能覆盖')
            doc['qualification'] = qualifications[doc['document_id']]
    updated = SplitRoster.model_validate(roster)
    plan = make_document_plan(updated, old.seed)
    if plan.groups != old.groups:
        raise ValueError('补元数据不能改变出题前家族切分')
    add('split-roster-v2.json', updated.model_dump(mode='json'))
    add('document-split-v2.json', plan.model_dump(mode='json'))
    audit = audit_registry(plan, [])
    add('qualification-index.json', {
        'schema_version': 'p3-holdout-qualification-index-v1',
        'status': 'owner_declarations_materialized', 'review_artifact_sha256': digest,
        'original_document_plan_sha256': old.fingerprint, 'document_plan_sha256': plan.fingerprint,
        'document_family_assignments_unchanged': True,
        'qualified_holdout_documents_declared': audit['qualified_holdout_documents_declared'],
        'holdout_minimum': audit['holdout_minimum'],
        'qualifications': qualifications, 'record_hashes': {n: hashlib.sha256(b).hexdigest() for n,b in sorted(files.items())},
        'vm_engineering_isolation_verified': False, 'host_isolation_verified': False,
        'corpus_binding_verified': False, 'formal_acceptance': False, 'task4_formal_ready': False,
    })
    args.output_dir.mkdir(parents=True, exist_ok=False)
    for name, body in files.items():
        path = args.output_dir/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    print(json.dumps({'qualification_receipts': len(qualifications),
                      'qualified_holdout_documents_declared': audit['qualified_holdout_documents_declared'],
                      'holdout_minimum': audit['holdout_minimum'],
                      'groups_unchanged': True, 'document_plan_sha256': plan.fingerprint,
                      'formal_acceptance': False, 'task4_formal_ready': False}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
