"""核对当前代码、已填入收据、质量门、原记录与用户文件保护及本地链接。"""
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT=Path(__file__).resolve().parents[3]
BASE=Path(__file__).parent


def read(name):return json.loads((BASE/name).read_bytes())
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    output=Path(sys.argv[1]).resolve()
    if output.exists():raise FileExistsError('结果禁止覆盖')
    quality=read('quality-v3/quality.json')
    execution=read('annotation-ai-draft-v19-execution.json')
    promotion=read('annotation-ai-draft-v19-promotion.json')
    audit=read('audit-v1/audit.json')
    baseline=read('protected-baseline.json')
    checks={
        'code_and_fixture_match_quality':all(digest(ROOT/p)==sha for p,sha in quality['code_and_fixture_sha256'].items()),
        'quality_passed':quality['passed'] and quality['unit']['tests']==2453 and quality['targeted']['tests']==45,
        'package_matches_quality':all(read('build-eae60a92e98c4fa7.json')['source_sha256'][p]==sha for p,sha in quality['code_and_fixture_sha256'].items() if p.startswith('scripts/')),
        'execution_matches_promotion':execution['aggregate']['private_draft_gold_sha256']==promotion['aggregate']['private_gold_sha256'],
        'counts_and_preservation':promotion['aggregate']['work_items_written']==6 and promotion['aggregate']['existing_work_items_preserved']==55 and promotion['aggregate']['existing_work_item_bytes_unchanged'],
        'vm_audit_passed':audit['passed_current_stage_checks'] and audit['positive_drafts']==40 and audit['negative_drafts']==21,
        'protected_history_and_user_files':all((ROOT/p).is_file() and digest(ROOT/p)==sha for p,sha in baseline.items()),
        'private_and_formal_boundaries':not execution['aggregate']['private_content_returned'] and not audit['formal_acceptance'] and audit['independent_review_declarations']==0,
    }
    missing=[];count=0
    for name in ('docs/implementation/2026-10-10-p3-ibm-annotation-completion.md','docs/implementation/README.md','docs/evaluation/p3/README.md','docs/evaluation/p3/private-annotation-assist-v1/guide.md'):
        path=ROOT/name
        for target in re.findall(r'\]\(([^)]+)\)',path.read_text(encoding='utf-8')):
            if target.startswith(('https:','http:','mailto:','#')):continue
            target=unquote(target.split('#')[0])
            count+=1
            if not (path.parent/target).resolve().exists():missing.append({'file':name,'target':target})
    checks['local_links_valid']=not missing
    result={'checks':checks,'protected_files':len(baseline),'local_links':count,'missing_links':missing,'passed':all(checks.values())}
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(result,ensure_ascii=False))
    return 0 if result['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
