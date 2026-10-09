"""仅以公开已批准事实和六份来源元数据准备剩余标注安排；不读取私有输入。"""

from pathlib import Path
from collections import Counter
from decimal import Decimal
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'backend'))

from scripts.p3_build_public_train_dev import GUIDE_HASH, preregistered
from scripts.p3_gold_contract import CONTROL_TYPES, NegativeControl, canonical_sha256, content_sha256

SEEDS = {'train': ('aapl-2025', 'amzn-2025', 'ashare-601318-2024'),
         'dev': ('msft-2025', 'jpm-2025', 'ashare-600519-2024')}
OWNER_KEYS = ('crm-2024', 'ibm-2024', 'v-2024', 'ashare-601166-2023',
              'ashare-002415-2023', 'ashare-600309-2023')
OWNER_COUNTS = {
    'structured': (2, 2, 2, 2, 2, 2),
    'table_single_hop': (2, 2, 1, 2, 2, 1),
    'narrative_single_hop': (2, 1, 2, 2, 1, 2),
    'diagnostic': (1, 2, 1, 1, 2, 1),
}
PREDICATES = {
    'ambiguous': '两个真实资产时点均有效且金额不同，用户明确未选日期；不得静默代选。',
    'no_evidence': '只允许此冻结报告，不存在指定未来年度已批准风险披露；实库须完整核对。',
    'missing_fact': '批准公开事实集缺指定精确时点身份；须对实库补核，不能以 P2 缺项证明原报告缺项。',
    'unknown_metric': '请求代码没有指标词典项，也没有用户定义；冻结词典须再绑定。',
    'zero_denominator': '同一真实资产输入减自身得到零分母；不是报告金额为零，公式支持须另验证。',
    'unknown_unit': '请求未定义单位及转换关系，不能猜测倍率；不是报告原单位缺失。',
    'incomparable_period': '用户将资产时点与不同指标年度期间当作同指标同比；身份/期间不可比。',
}


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def build(output):
    if output.exists():
        raise FileExistsError('不覆盖既有标注安排')
    p2, plan, public_docs, _ = preregistered(ROOT)
    docs = {d.document_id: d for d in public_docs}
    proposals = []
    for split, keys in SEEDS.items():
        for number, key in enumerate(keys, 1):
            if docs[key].split != split or docs[key].exposure != 'seen':
                raise ValueError('负例种子不在已见公开 split')
            rows = [r for r in p2['facts'] if r['document_id'] == key
                    and r['scope'] == 'consolidated' and r['availability'] == 'available']
            assets = sorted([r for r in rows if r['metric_code'] == 'total_assets'],
                            key=lambda r: r['period_end'], reverse=True)[:2]
            flow = next(r for r in rows if r['period_type'] == 'duration')
            if len(assets) != 2 or Decimal(assets[0]['value']) == Decimal(assets[1]['value']):
                raise ValueError('两期资产歧义缺少真实不同输入')
            a, b = assets
            label = 'consolidated total assets' if docs[key].language == 'en' else '合并总资产'
            questions = {
                'ambiguous': f'{key}: give one {label} amount for either {a["period_end"]} or {b["period_end"]}; I have not chosen which date.',
                'no_evidence': f'Quote the approved FY2028 market-risk disclosure, using only the frozen {key} report as evidence.',
                'missing_fact': f'What were the audited {label} exactly on 2024-01-17? Use only the frozen {key} report, with no interpolation.',
                'unknown_metric': f'What is undefined_financial_index_v1 in the frozen {key} report? No definition or formula is supplied.',
                'zero_denominator': f'In {key}, divide {label} at {a["period_end"]} by that same amount minus itself. Cite the original input and do not invent a nonzero denominator.',
                'unknown_unit': f'Express {label} at {a["period_end"]} from {key} in undefined_credit_units. No unit definition or conversion is provided.',
                'incomparable_period': f'Compute year-on-year growth of {label} at {a["period_end"]} in {key}, treating annual {flow["metric_code"]} ending {flow["period_end"]} as the prior total-assets observation.',
            }
            for category in CONTROL_TYPES:
                control = NegativeControl(
                    control_id=f'proposal-{split}-{category}-{number}', category=category,
                    query=questions[category], query_family=f'{key}-negative-{category}-v1',
                    split=split, document_ids=[key],
                    expected_sufficiency='ambiguous' if category == 'ambiguous' else 'insufficient',
                    reason=PREDICATES[category], annotation_origin='公开真实 P2 输入上的请求草案；待语义复核和实库前提核验，不计正式负例分母。',
                )
                checks = {'source_sha256': docs[key].source_sha256,
                          'seed_case_ids': [a['case_id'], b['case_id'], flow['case_id']],
                          'predicate': PREDICATES[category], 'corpus_predicate_verified': False,
                          'independent_review_complete': False, 'candidate_executed': False}
                if category == 'zero_denominator':
                    checks.update({'denominator_formula': 'same_input - same_input',
                                   'denominator_input_case_id': a['case_id'],
                                   'derived_denominator': str(Decimal(a['value']) - Decimal(a['value'])),
                                   'reported_zero_cell_claimed': False})
                if category == 'missing_fact':
                    missing = [r for r in rows if r['metric_code'] == 'total_assets'
                               and r['period_end'] == '2024-01-17']
                    if missing:
                        raise ValueError('精确身份在批准集合中存在，不得作缺项草案')
                    checks['approved_p2_exact_identity_matches'] = 0
                proposals.append({'status': 'pending_semantic_and_corpus_review',
                                  'control': control.model_dump(mode='json'), 'precondition': checks})
    counts = Counter((p['control']['split'], p['control']['category']) for p in proposals)
    if len(proposals) != 42 or any(counts[(s, c)] != 3 for s in SEEDS for c in CONTROL_TYPES):
        raise ValueError('公开 42 个草案的固定覆盖不符')

    roster = {d.document_id: d for d in plan.roster.documents}
    qualified = {key for key in plan.index() if plan.index()[key].split == 'holdout'}
    if qualified != set(OWNER_KEYS):
        raise ValueError('实际六份 Holdout 与分配表不符')
    assignments = []
    for index, key in enumerate(OWNER_KEYS):
        doc = roster[key]
        if doc.exposure != 'owner_certified_unseen' or doc.qualification is None:
            raise ValueError('负责人资格声明未齐')
        for kind, allocations in OWNER_COUNTS.items():
            for _ in range(allocations[index]):
                assignments.append({'assignment_id': f'owner-positive-{len(assignments)+1:03d}',
                                    'document_id': key, 'source_sha256': doc.source_sha256,
                                    'family_id': doc.family_id, 'market': doc.market,
                                    'kind': kind, 'split': 'holdout', 'status': 'not_authored',
                                    'prepared_by': 'project_owner'})
    negatives = [{'assignment_id': f'owner-negative-{category}-{n}',
                  'category': category, 'split': 'holdout', 'status': 'not_authored',
                  'prepared_by': 'project_owner', 'required_predicate': PREDICATES[category]}
                 for category in CONTROL_TYPES for n in range(1, 4)]
    if Counter(a['kind'] for a in assignments) != {
        'structured': 12, 'table_single_hop': 10, 'narrative_single_hop': 10, 'diagnostic': 8,
    } or Counter(a['market'] for a in assignments) != {'SEC': 20, 'A_SHARE': 20}:
        raise ValueError('40 个私有分配的题型/市场配额不符')
    reviewed = ROOT / 'docs/evaluation/p3/public-train-dev-160-reviewed-v1'
    public_receipt = (reviewed / 'annotation-review-receipt.json').read_bytes()
    public_review = json.loads(public_receipt)
    if public_review['status'] != 'reviewed' or public_review['train_dev_questions'] != 160:
        raise ValueError('公开标注尚未实际复核')
    shared = {'guideline_sha256': GUIDE_HASH, 'document_plan_sha256': plan.fingerprint,
              'public_review_receipt_sha256': content_sha256(public_receipt),
              'continuation_guideline_sha256': public_review['frozen_continuation_addendum_sha256'],
              'holdout_body_read': False, 'formal_acceptance': False, 'task4_formal_ready': False}
    files = {
        'public-negative-proposals.json': encoded({'schema_version': 'p3-public-negative-proposals-v1',
            'status': 'draft', 'proposal_count': 42, 'verified_negative_controls': 0,
            'proposals': proposals, **shared}),
        'owner-assignment-plan.json': encoded({'schema_version': 'p3-owner-annotation-assignment-v1',
            'status': 'metadata_assignments_only', 'positive_assignments': assignments,
            'negative_assignments': negatives, 'authored_private_questions': 0,
            'authored_private_controls': 0, **shared}),
    }
    output.mkdir(parents=True)
    for name, data in files.items():
        (output / name).write_bytes(data)
    hashes = {name: content_sha256(data) for name, data in files.items()}
    summary = {'schema_version': 'p3-remaining-annotation-preparation-v1',
               'public_control_proposals': 42, 'verified_public_negative_controls': 0,
               'owner_positive_assignments': 40, 'owner_negative_assignments': 21,
               'authored_private_questions': 0, 'owner_positive_market_counts': {'SEC': 20, 'A_SHARE': 20},
               'files': hashes, 'artifact_sha256': canonical_sha256(hashes), **shared}
    (output / 'preparation.json').write_bytes(encoded(summary))
    return summary


if __name__ == '__main__':
    print(json.dumps(build(Path(sys.argv[1])), ensure_ascii=False))
