"""核验剩余安排与真实公开输入，并验证未完成内容不会被计作正式标注。"""

from pathlib import Path
from collections import Counter
from copy import deepcopy
from decimal import Decimal
from urllib.parse import unquote
import hashlib
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'backend'))

from scripts.p3_build_public_train_dev import preregistered
from scripts.p3_gold_contract import CONTROL_TYPES, NegativeControl, canonical_sha256, content_sha256
from app.facts.metric_dict import by_code


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_contents(negative, owner, p2, plan):
    rows = {r['case_id']: r for r in p2['facts']}
    docs = {d.document_id: d for d in plan.roster.documents}
    require(negative['verified_negative_controls'] == 0, '草案不能计作正式负例')
    require(negative['proposal_count'] == len(negative['proposals']) == 42, '负例草案分母不符')
    counts = Counter()
    inputs = 0
    zero_derivations = 0
    for item in negative['proposals']:
        control = NegativeControl.model_validate(item['control'])
        require(control.split in ('train', 'dev'), '公开草案不得包含 Holdout')
        require(len(control.document_ids) == 1, '草案来源文档不唯一')
        key = control.document_ids[0]
        require(docs[key].exposure == 'seen' and plan.index()[key].split == control.split, '草案来源未见或切分不符')
        proof = item['precondition']
        require(proof['source_sha256'] == docs[key].source_sha256, '公开来源字节摘要不符')
        require(item['status'] == 'pending_semantic_and_corpus_review', '尚未复核不得改为已完成')
        require(all(proof[k] is False for k in ('corpus_predicate_verified', 'independent_review_complete', 'candidate_executed')), '前提检查不能冒充实库/语义/候选验收')
        require(len(proof['seed_case_ids']) == len(set(proof['seed_case_ids'])) == 3, '真实输入缺失或重复')
        seeds = [rows[c] for c in proof['seed_case_ids']]
        require(all(r['document_id'] == key and r['availability'] == 'available' and r['scope'] == 'consolidated' for r in seeds), '公开输入与已批准来源不符')
        a, b, flow = seeds
        require(a['metric_code'] == b['metric_code'] == 'total_assets' and a['period_end'] != b['period_end'] and Decimal(a['value']) != Decimal(b['value']), '歧义前提缺真实不同资产时点')
        require(a['period_type'] == 'point_in_time' and flow['period_type'] == 'duration', '不可比期间前提不符')
        if control.category == 'missing_fact':
            require(proof['approved_p2_exact_identity_matches'] == 0 and not any(r['document_id'] == key and r['metric_code'] == 'total_assets' and r['period_end'] == '2024-01-17' for r in rows.values()), '批准集缺项前提不符')
        if control.category == 'unknown_metric':
            require(by_code('undefined_financial_index_v1') is None, '未知指标已被定义')
        if control.category == 'zero_denominator':
            require(proof['reported_zero_cell_claimed'] is False, '不能把计算零当原报告零格')
            require(proof['denominator_input_case_id'] == a['case_id'] and proof['denominator_formula'] == 'same_input - same_input', '零分母不是同一真实输入')
            require(Decimal(proof['derived_denominator']) == Decimal(a['value']) - Decimal(a['value']) == 0, '零分母推导不符')
            zero_derivations += 1
        counts[(control.split, control.category)] += 1
        inputs += len(seeds)
    require(all(counts[(s, c)] == 3 for s in ('train', 'dev') for c in CONTROL_TYPES), '七类逐 split 覆盖缺项')
    assignments = owner['positive_assignments']
    negative_assignments = owner['negative_assignments']
    require(owner['authored_private_questions'] == owner['authored_private_controls'] == 0, '安排不能冒充已标注')
    require(len(assignments) == 40 and len({a['assignment_id'] for a in assignments}) == 40, '40 个正例分配不唯一')
    require(Counter(a['kind'] for a in assignments) == {'structured': 12, 'table_single_hop': 10, 'narrative_single_hop': 10, 'diagnostic': 8}, '私有题型配额不符')
    private = {key for key, group in plan.index().items() if group.split == 'holdout'}
    require(len(private) == 6 and {a['document_id'] for a in assignments} == private, '实际六份 Holdout 未全部分配')
    for assignment in assignments:
        key = assignment['document_id']
        require(set(assignment) == {'assignment_id', 'document_id', 'source_sha256', 'family_id', 'market', 'kind', 'split', 'status', 'prepared_by'}, '公开安排不得包含私有问题/引文/答案')
        require(assignment['status'] == 'not_authored' and assignment['prepared_by'] == 'project_owner' and assignment['split'] == 'holdout', '私有分配状态或角色不符')
        require(docs[key].exposure == 'owner_certified_unseen' and docs[key].qualification is not None, '私有来源资格未齐')
        require(assignment['source_sha256'] == docs[key].source_sha256 and assignment['family_id'] == docs[key].family_id and assignment['market'] == docs[key].market, '私有来源身份不符')
    require(Counter(a['market'] for a in assignments) == {'SEC': 20, 'A_SHARE': 20}, '私有市场配额不符')
    require(len(negative_assignments) == 21 and Counter(a['category'] for a in negative_assignments) == {c: 3 for c in CONTROL_TYPES}, '私有负例分配缺项')
    require(all(a['status'] == 'not_authored' and a['prepared_by'] == 'project_owner' and a['split'] == 'holdout' for a in negative_assignments), '私有负例未经标注不能完成')
    require(all(set(a) == {'assignment_id', 'category', 'split', 'status', 'prepared_by', 'required_predicate'} for a in negative_assignments), '私有负例安排不得携带内容')
    require(all(p[k] is False for p in (negative, owner) for k in ('holdout_body_read', 'formal_acceptance', 'task4_formal_ready')), '安排不得关闭正式验收')
    require(all(p['document_plan_sha256'] == plan.fingerprint for p in (negative, owner)), '安排未绑定出题前计划')
    reviewed = ROOT / 'docs/evaluation/p3/public-train-dev-160-reviewed-v1'
    receipt = (reviewed / 'annotation-review-receipt.json').read_bytes()
    require(all(p['public_review_receipt_sha256'] == content_sha256(receipt) for p in (negative, owner)), '安排未绑定实际公开审批')
    require(all(p['continuation_guideline_sha256'] == content_sha256((reviewed / 'annotation-guide-continuation-v1.md').read_bytes()) for p in (negative, owner)), '跨页补充规则未冻结或漂移')
    return {'public_control_proposals_checked': 42, 'approved_public_input_references_checked': inputs,
            'derived_zero_denominators_checked': zero_derivations,
            'qualified_holdout_documents_checked': len(private),
            'owner_positive_assignments_checked': 40, 'owner_negative_assignments_checked': 21}


def main():
    output = Path(sys.argv[1])
    if output.exists():
        raise FileExistsError('不覆盖旧验证')
    packet = ROOT / 'docs/evaluation/p3/remaining-annotation-plan-v1'
    preparation = json.loads((packet / 'preparation.json').read_bytes())
    require(canonical_sha256(preparation['files']) == preparation['artifact_sha256'], '准备包摘要不符')
    require(all(content_sha256((packet / name).read_bytes()) == digest for name, digest in preparation['files'].items()), '安排文件摘要漂移')
    negative = json.loads((packet / 'public-negative-proposals.json').read_bytes())
    owner = json.loads((packet / 'owner-assignment-plan.json').read_bytes())
    p2, plan, _, _ = preregistered(ROOT)
    result = validate_contents(negative, owner, p2, plan)
    refusals = []
    variants = (
        ('derived_zero_changed', lambda n, o: next(p for p in n['proposals'] if p['control']['category'] == 'zero_denominator')['precondition'].__setitem__('derived_denominator', '1')),
        ('reported_zero_fabricated', lambda n, o: next(p for p in n['proposals'] if p['control']['category'] == 'zero_denominator')['precondition'].__setitem__('reported_zero_cell_claimed', True)),
        ('draft_counted_as_verified', lambda n, o: n.__setitem__('verified_negative_controls', 42)),
        ('holdout_inserted_in_public', lambda n, o: n['proposals'][0]['control'].__setitem__('split', 'holdout')),
        ('actual_corpus_review_fabricated', lambda n, o: n['proposals'][0]['precondition'].__setitem__('corpus_predicate_verified', True)),
        ('negative_category_missing', lambda n, o: n['proposals'].pop()),
        ('assignment_counted_as_authored', lambda n, o: o.__setitem__('authored_private_questions', 40)),
        ('private_question_inserted', lambda n, o: o['positive_assignments'][0].__setitem__('query', 'private content must not enter public packet')),
        ('private_source_sha_changed', lambda n, o: o['positive_assignments'][0].__setitem__('source_sha256', '0' * 64)),
        ('private_status_fabricated', lambda n, o: o['positive_assignments'][0].__setitem__('status', 'reviewed')),
    )
    for name, mutate in variants:
        n, o = deepcopy(negative), deepcopy(owner)
        mutate(n, o)
        rejected = False
        try:
            validate_contents(n, o, p2, plan)
        except ValueError:
            rejected = True
        refusals.append({'check': name, 'rejected': rejected})
    baseline = json.loads((BASE / 'protected-baseline.json').read_bytes())
    drift = [p for p, digest in baseline.items() if hashlib.sha256((ROOT / p).read_bytes()).hexdigest() != digest]
    links, missing = 0, []
    for name in ('README.md', 'TODO.md', 'docs/evaluation/p3/README.md', 'docs/implementation/README.md',
                 'docs/implementation/2026-10-09-p3-remaining-annotation.md',
                 'docs/evaluation/p3/remaining-annotation-plan-v1/owner-runbook.md',
                 'docs/evaluation/p3/remaining-annotation-plan-v1/public-review.md'):
        path = ROOT / name
        for target in re.findall(r'\]\(([^)]+)\)', path.read_text(encoding='utf-8')):
            if target.startswith(('#', 'http:', 'https:', 'mailto:', 'codex:', 'app:')):
                continue
            local = unquote(target.split('#', 1)[0].strip('<>'))
            if local:
                links += 1
                target_path = (path.parent / local).resolve()
                if not target_path.exists() and target_path != output.resolve():
                    missing.append({'file': name, 'target': target})
    result.update({'refusal_checks': refusals, 'refusal_checks_passed': sum(r['rejected'] for r in refusals),
                   'refusal_checks_total': len(refusals), 'protected_files': len(baseline),
                   'protected_drift': drift, 'checked_links': links, 'missing_links': missing,
                   'passed': all(r['rejected'] for r in refusals) and not drift and not missing,
                   'verified_negative_controls': 0, 'authored_private_questions': 0,
                   'formal_acceptance': False, 'holdout_body_read': False})
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
