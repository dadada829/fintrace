"""核对最终公开代码包与实际执行/填入/权限/质量收据，保护历史；不读取私有内容。"""

from pathlib import Path
from urllib.parse import unquote
import hashlib
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=False)
    baseline = json.loads((BASE / 'protected-baseline.json').read_bytes())
    drift = [p for p, d in baseline.items() if sha((ROOT / p).read_bytes()) != d]
    quality = json.loads((BASE / 'quality-final/quality.json').read_bytes())
    code_drift = [p for p, d in quality['code_and_fixture_sha256'].items() if sha((ROOT / p).read_bytes()) != d]
    execution = json.loads((BASE / 'annotation-ai-draft-v4-execution.json').read_bytes())
    promotion = json.loads((BASE / 'annotation-ai-draft-v4-promotion.json').read_bytes())
    audit = json.loads((BASE / 'audit-final/audit.json').read_bytes())
    build = json.loads((BASE / 'build-756b88791a99fedd.json').read_bytes())
    bundle = ROOT / 'backend/var/p3-private-annotation-assist-v4/annotation-assist.tar.gz'
    package_match = sha(bundle.read_bytes()) == build['archive_sha256'] == execution['archive_sha256']
    private_code_match = sha((ROOT / 'scripts/p3_private_annotation_assist.py').read_bytes()) == build['source_sha256']['scripts/p3_private_annotation_assist.py']
    promotion_code_match = sha((ROOT / 'scripts/p3_promote_annotation_draft.py').read_bytes()) == promotion['script_sha256']
    counts_match = (execution['aggregate']['positive_drafts'] == promotion['aggregate']['positive_drafts'] == audit['positive_drafts'] == 23
                    and execution['aggregate']['negative_drafts'] == promotion['aggregate']['negative_drafts'] == audit['negative_drafts'] == 14)
    review_unclaimed = (execution['aggregate']['independent_review_complete'] is False
                        and promotion['aggregate']['independent_review_declarations_written'] == 0
                        and audit['independent_review_declarations'] == 0 and audit['annotation_complete'] is False)
    links, missing = 0, []
    for name in ('README.md', 'TODO.md', 'docs/evaluation/p3/README.md', 'docs/implementation/README.md',
                 'docs/implementation/2026-10-09-p3-private-annotation-assist.md',
                 'docs/evaluation/p3/private-annotation-assist-v1/guide.md'):
        path = ROOT / name
        for target in re.findall(r'\]\(([^)]+)\)', path.read_text(encoding='utf-8')):
            if target.startswith(('#', 'http:', 'https:', 'mailto:', 'app:', 'codex:')):
                continue
            local = unquote(target.split('#', 1)[0].strip('<>'))
            if local:
                links += 1
                check = (path.parent / local).resolve()
                if not check.exists() and check != output / 'verification.json':
                    missing.append({'file': name, 'target': target})
    result = {'protected_files': len(baseline), 'protected_drift': drift, 'quality_code_drift': code_drift,
              'fixed_package_hash_matched': package_match, 'executed_private_code_matched': private_code_match,
              'executed_promotion_code_matched': promotion_code_match, 'execution_promotion_audit_counts_matched': counts_match,
              'independent_review_not_fabricated': review_unclaimed, 'positive_drafts': 23, 'negative_drafts': 14,
              'remaining_positive_assignments': 17, 'remaining_negative_assignments': 7,
              'checked_links': links, 'missing_links': missing, 'private_content_returned': False,
              'formal_acceptance': False}
    result['passed_current_stage_checks'] = (not drift and not code_drift and not missing and package_match
                                            and private_code_match and promotion_code_match and counts_match and review_unclaimed
                                            and audit['passed_current_stage_checks'] and quality['passed'])
    (output / 'verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0 if result['passed_current_stage_checks'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
