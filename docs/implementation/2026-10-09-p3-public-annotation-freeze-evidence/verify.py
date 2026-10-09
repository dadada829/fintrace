"""核对公开标注审批、冻结摘要和历史保护；不读取 Holdout。"""

from pathlib import Path
from urllib.parse import unquote
import hashlib
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'backend'))
from scripts.p3_gold_contract import canonical_sha256, content_sha256
from scripts.p3_validate_public_train_dev import check_packet


def main():
    output = Path(sys.argv[1])
    if output.exists():
        raise FileExistsError('不覆盖旧验证')
    packet = ROOT / 'docs/evaluation/p3/public-train-dev-160-draft-v1'
    reviewed = ROOT / 'docs/evaluation/p3/public-train-dev-160-reviewed-v1'
    gold, _, _ = check_packet(packet)
    request = json.loads((packet / 'review-request.json').read_bytes())
    approval = json.loads((reviewed / 'owner-approval.json').read_bytes())
    receipt = json.loads((reviewed / 'annotation-review-receipt.json').read_bytes())
    frozen = json.loads((reviewed / 'freeze-manifest.json').read_bytes())
    old = json.loads((ROOT / 'docs/evaluation/p3/guideline-pilot-50-reviewed-v1/guideline-receipt.json').read_bytes())
    original = (packet / 'continuation-addendum.md').read_text(encoding='utf-8').splitlines()
    actual = (reviewed / 'annotation-guide-continuation-v1.md').read_text(encoding='utf-8').splitlines()
    actual_body = [line for line in actual[1:] if not line.startswith('状态：')]
    checks = {
        'owner_statement_actual': approval['statement'] == '通过' and approval['source'] == 'current_conversation_user_answer',
        'approval_bound_same_request': approval['review_request'] == request,
        'approved_packet_hash': approval['artifact_sha256'] == receipt['independently_reviewed_artifact_sha256'] == canonical_sha256(request['files']),
        'reviewed_110_plus_prior_50': receipt['status'] == 'reviewed' and receipt['new_questions_reviewed'] == 110 and receipt['previously_reviewed_questions'] == 50 and receipt['train_dev_questions'] == len(gold.cases) == 160,
        'actual_approval_digest': receipt['owner_approval_sha256'] == content_sha256((reviewed / 'owner-approval.json').read_bytes()),
        'prior_50_receipt_bound': receipt['prior_50_artifact_sha256'] == old['independently_reviewed_artifact_sha256'] and old['status'] == 'reviewed',
        'gold_snapshot_unchanged': receipt['gold_sha256'] == request['files']['gold.json'] == content_sha256((packet / 'gold.json').read_bytes()),
        'source_snapshot_unchanged': receipt['sources_sha256'] == request['files']['sources.json'],
        'canonical_guide_unchanged': receipt['canonical_guideline_sha256'] == content_sha256((ROOT / 'docs/evaluation/p3/annotation-guide-v1.md').read_bytes()),
        'approved_addendum_bound': receipt['approved_continuation_addendum_sha256'] == content_sha256((packet / 'continuation-addendum.md').read_bytes()),
        'frozen_addendum_bound': receipt['frozen_continuation_addendum_sha256'] == content_sha256((reviewed / 'annotation-guide-continuation-v1.md').read_bytes()),
        'normative_body_unchanged': [line for line in actual_body if line] == [line for line in original[1:] if line],
        'freeze_files_bound': all(content_sha256((reviewed / name).read_bytes()) == digest for name, digest in frozen['files'].items()),
        'unbound_and_not_formal': all(c.binding.state == 'unbound' for c in gold.cases) and all(receipt[k] is False for k in ('corpus_binding_verified', 'formal_acceptance', 'task4_formal_ready', 'holdout_body_read')),
    }
    baseline = json.loads((BASE / 'protected-baseline.json').read_bytes())
    drift = [p for p, digest in baseline.items() if hashlib.sha256((ROOT / p).read_bytes()).hexdigest() != digest]
    missing, links = [], 0
    for name in ('README.md', 'TODO.md', 'docs/evaluation/p3/README.md', 'docs/implementation/README.md', 'docs/implementation/2026-10-09-p3-public-annotation-freeze.md'):
        path = ROOT / name
        for target in re.findall(r'\]\(([^)]+)\)', path.read_text(encoding='utf-8')):
            if target.startswith(('#', 'http:', 'https:', 'mailto:', 'codex:', 'app:')):
                continue
            local = unquote(target.split('#', 1)[0].strip('<>'))
            if local:
                links += 1
                target_path = (path.parent / local).resolve()
                # 当前验证文件在本函数末尾新建；仅允许这一个明确输出的前向链接。
                if not target_path.exists() and target_path != output.resolve():
                    missing.append({'file': name, 'target': target})
    result = {'checks': checks, 'checks_passed': sum(checks.values()), 'checks_total': len(checks),
              'protected_files': len(baseline), 'protected_drift': drift,
              'checked_links': links, 'missing_links': missing,
              'passed': all(checks.values()) and not drift and not missing,
              'formal_acceptance': False, 'holdout_body_read': False}
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
