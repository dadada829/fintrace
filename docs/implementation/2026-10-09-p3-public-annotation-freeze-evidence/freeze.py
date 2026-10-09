"""将此次真实用户复核结论绑定到已提交的公开包；保持草案和旧审批逐字不变。"""

from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'backend'))

from scripts.p3_gold_contract import canonical_sha256, content_sha256
from scripts.p3_validate_public_train_dev import check_packet

APPROVED_PACKET = '94532047cfc0a360742d13412eb06f57bce80a099557b5b16fb50b84b70165bf'


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def main():
    output = Path(sys.argv[1])
    if output.exists():
        raise FileExistsError('不覆盖旧审批或冻结')
    packet = ROOT / 'docs/evaluation/p3/public-train-dev-160-draft-v1'
    gold, _, _ = check_packet(packet)
    request = json.loads((packet / 'review-request.json').read_bytes())
    if request['artifact_sha256'] != APPROVED_PACKET or canonical_sha256(request['files']) != APPROVED_PACKET:
        raise ValueError('此次真实审批不覆盖其它包')
    old = json.loads((ROOT / 'docs/evaluation/p3/guideline-pilot-50-reviewed-v1/guideline-receipt.json').read_bytes())
    if old['status'] != 'reviewed' or old['train_dev_questions'] != 50:
        raise ValueError('旧 50 题真实审批未齐')
    original_addendum = (packet / 'continuation-addendum.md').read_text(encoding='utf-8')
    frozen = original_addendum.replace('（待独立复核）', '（已冻结）', 1)
    frozen = frozen.replace('\n\n', '\n\n状态：负责人对绑定的新增 110 题及本补充回复“通过”；原草案保留，规范正文不变。\n\n', 1)
    frozen_bytes = frozen.encode()
    approval = {
        'schema_version': 'p3-public-annotation-owner-approval-v1', 'status': 'approved',
        'statement': '通过', 'recorded_date': '2026-10-09', 'prepared_by': 'project_owner',
        'source': 'current_conversation_user_answer',
        'question_item_id': '["request_user_input_async","call_de3dc5c126fa4cfd8603412791b564b5",0]',
        'scope': '新增110题及跨页原表补充规则的实际独立复核',
        'artifact_sha256': APPROVED_PACKET,
        'review_request': request,
        'formal_acceptance': False,
    }
    approval_bytes = encoded(approval)
    receipt = {
        'schema_version': 'p3-public-annotation-review-receipt-v1', 'status': 'reviewed',
        'train_dev_questions': len(gold.cases), 'new_questions_reviewed': 110,
        'previously_reviewed_questions': 50,
        'independently_reviewed_artifact_sha256': APPROVED_PACKET,
        'prior_50_artifact_sha256': old['independently_reviewed_artifact_sha256'],
        'owner_approval_sha256': content_sha256(approval_bytes),
        'gold_sha256': request['files']['gold.json'],
        'sources_sha256': request['files']['sources.json'],
        'canonical_guideline_sha256': request['files']['guide.snapshot.md'],
        'approved_continuation_addendum_sha256': request['files']['continuation-addendum.md'],
        'frozen_continuation_addendum_sha256': content_sha256(frozen_bytes),
        'corpus_binding_verified': False, 'formal_acceptance': False,
        'task4_formal_ready': False, 'holdout_body_read': False,
    }
    receipt_bytes = encoded(receipt)
    manifest = {
        'schema_version': 'p3-public-annotation-freeze-v1', 'status': 'public_annotation_review_complete',
        'artifact_sha256': APPROVED_PACKET,
        'gold_snapshot_path': 'docs/evaluation/p3/public-train-dev-160-draft-v1/gold.json',
        'gold_snapshot_sha256': receipt['gold_sha256'],
        'files': {'owner-approval.json': content_sha256(approval_bytes),
                  'annotation-review-receipt.json': content_sha256(receipt_bytes),
                  'annotation-guide-continuation-v1.md': content_sha256(frozen_bytes)},
        'formal_acceptance': False, 'task4_formal_ready': False,
    }
    output.mkdir(parents=True)
    for name, raw in {'owner-approval.json': approval_bytes, 'annotation-review-receipt.json': receipt_bytes,
                      'annotation-guide-continuation-v1.md': frozen_bytes, 'freeze-manifest.json': encoded(manifest)}.items():
        (output / name).write_bytes(raw)
    print(json.dumps(receipt, ensure_ascii=False))


if __name__ == '__main__':
    main()
