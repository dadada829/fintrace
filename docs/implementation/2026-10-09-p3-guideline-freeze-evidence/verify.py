"""核验实际用户审批、草案/冻结指南摘要和项目复核收据；不访问私有正文。"""

from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'backend'))
from scripts.p3_gold_contract import canonical_sha256
from scripts.p3_seal_holdout import GuidelineReceipt


def main():
    output = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else BASE / 'verification.json'
    draft = ROOT / 'docs/evaluation/p3/guideline-pilot-50-draft-v1'
    reviewed = ROOT / 'docs/evaluation/p3/guideline-pilot-50-reviewed-v1'
    request = json.loads((draft / 'review-request.json').read_bytes())
    approval = json.loads((reviewed / 'owner-approval.json').read_bytes())
    manifest = json.loads((reviewed / 'freeze-manifest.json').read_bytes())
    receipt = GuidelineReceipt.model_validate_json((reviewed / 'guideline-receipt.json').read_bytes())
    frozen_path = ROOT / 'docs/evaluation/p3/annotation-guide-v1.md'
    original = (draft / 'guide.md').read_bytes()
    frozen = frozen_path.read_bytes()
    checks = {
        'original_packet_sha256': canonical_sha256(request['files']) == request['artifact_sha256'],
        'all_six_approved_files_unchanged': all(hashlib.sha256((draft/name).read_bytes()).hexdigest() == digest for name, digest in request['files'].items()),
        'explicit_owner_response_registered': approval['response'] == '通过' and approval['basis'] == 'explicit_user_review_confirmation' and approval['question_item_id'] == 'call_aa7bac33f4854a3ba6063a638988b7e0/0',
        'approval_and_receipt_bind_same_packet': approval['artifact_sha256'] == receipt.independently_reviewed_artifact_sha256 == manifest['artifact_sha256'] == request['artifact_sha256'],
        'reviewed_50_train_questions': receipt.status == 'reviewed' and receipt.train_dev_questions == approval['train_dev_questions'] == request['questions'] == 50,
        'approved_guide_sha256': hashlib.sha256(original).hexdigest() == approval['approved_guide_sha256'] == manifest['approved_guide_sha256'],
        'frozen_guide_sha256': hashlib.sha256(frozen).hexdigest() == manifest['frozen_guide_sha256'],
        'only_title_and_status_updated': original.decode().splitlines()[3:] == frozen.decode().splitlines()[3:],
        'formal_and_isolation_gates_remain_open': all(manifest[key] is False for key in ('formal_acceptance', 'corpus_binding_verified', 'vm_engineering_isolation_verified', 'host_isolation_verified', 'task4_formal_ready')),
    }
    result = {'checks': checks, 'passed': all(checks.values()), 'passed_checks': sum(checks.values()),
              'failed_checks': sum(not passed for passed in checks.values()),
              'train_dev_questions': receipt.train_dev_questions,
              'independently_reviewed_artifact_sha256': receipt.independently_reviewed_artifact_sha256,
              'frozen_guide_sha256': manifest['frozen_guide_sha256'],
              'review_basis': 'explicit_user_review_confirmation', 'formal_acceptance': False,
              'task4_formal_ready': False}
    with output.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(json.dumps(result, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
