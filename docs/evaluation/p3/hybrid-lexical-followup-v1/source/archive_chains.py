"""归档已经完成且 guard 通过的公开失效链路；不访问模型、数据库或 Holdout。"""
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RUN = Path(r'D:\fintrace-engineering\backend\var\p3-hybrid-isolated-20261020\sandbox-chain-run-v1')
OUT = ROOT / 'docs/evaluation/p3/hybrid-lexical-followup-v1'


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    import sys
    sys.path[:0] = [str(ROOT), str(ROOT / 'backend')]
    from scripts.p3_rank_metrics import aggregate
    results = RUN / 'results'
    exit_record = read(results / 'run-exit.json')
    assert exit_record['capture_exit'] == exit_record['failure_exit'] == 0
    source = results / 'rerank-failed-v1'
    report = read(source / 'report.json')
    assert report['status'] == 'rerank_failed_completed'
    assert report['guard']['before_after_equal'] and report['guard']['database_snapshot_shared']
    assert sha(source / 'guard/before.json') == sha(source / 'guard/after.json')
    strata = read(OUT / 'stratified-report.json')
    lexical = ROOT / 'docs/evaluation/p3/hybrid-lexical-isolated-environment-v2'
    assert read(source / 'candidate.json')['bindings'] == read(lexical / 'candidate.json')['bindings']
    populations = {s: v['gold_ids'] for s, v in strata['populations'].items()}
    rows = {arm: {p.stem: read(p) for p in (source / 'rerank_failed' / arm).glob('*.json')}
            for arm in ('baseline', 'candidate')}
    assert set(rows['baseline']) == set(rows['candidate']) and len(rows['baseline']) == 60
    layers = ('L1_narrative40', 'L1_table30', 'L2_rrf100', 'L3_rerank10', 'L4_delivered8')
    summaries = {}
    for space, ids in populations.items():
        summaries[space] = {'cases': len(ids), 'arms': {
            arm: {layer: aggregate([rows[arm][i]['ranking'][layer] for i in ids])
                  for layer in layers} for arm in rows}, 'paired': {}}
        for layer in layers:
            summaries[space]['paired'][layer] = {
                metric: {name: sum(predicate(rows['baseline'][i]['ranking'][layer][metric],
                                              rows['candidate'][i]['ranking'][layer][metric])
                                  for i in ids)
                         for name, predicate in (
                             ('improved', lambda a, b: b > a + 1e-12),
                             ('regressed', lambda a, b: b < a - 1e-12),
                             ('tied', lambda a, b: abs(a - b) <= 1e-12))}
                for metric in ('recall', 'mrr', 'ndcg')}
    calls = [c for arm in rows.values() for row in arm.values()
             for c in row['normal_rerank_inputs']]
    analysis = {
        'schema_version': 'p3-hybrid-failed-chain-stratified-v1',
        'source_report_sha256': sha(source / 'report.json'),
        'candidate_sha256': report['candidate_sha256'],
        'population_binding_verified_equal_to_lexical_run': True,
        'same_candidate_as_old_lexical_run': False,
        'populations': summaries,
        'execution_counts': {arm: {'total': len(rs),
                                  'executed': sum(r['status'] == 'executed' for r in rs.values()),
                                  'errors': sum(r['status'] != 'executed' for r in rs.values())}
                             for arm, rs in rows.items()},
        'normal_input_inventory': {
            'logical_requests': len(calls),
            'unique_bodies': len({c['request_sha256'] for c in calls}),
            'documents': sum(len(c['body']['documents']) for c in calls),
            'document_utf8_bytes': sum(len(d.encode('utf-8')) for c in calls for d in c['body']['documents']),
            'max_document_utf8_bytes': max((len(d.encode('utf-8')) for c in calls for d in c['body']['documents']), default=0),
            'query_utf8_bytes_repeated_per_document': sum(len(c['body']['query'].encode('utf-8')) * len(c['body']['documents']) for c in calls)},
        'model_calls': {'embedding_free': 45, 'rerank_paid': 0, 'retries': 0},
        'fee_cny': '0', 'normal_chain_status': 'not_run_unproven_total_billing_bound',
        'private_holdout_read': False, 'formal_promotion': False,
    }
    shutil.copytree(source, OUT / 'rerank-failed', dirs_exist_ok=False)
    shutil.copyfile(results / 'run-exit.json', OUT / 'chain-run-exit.json')
    shutil.copyfile(__file__, OUT / 'source/archive_chains.py')
    write(OUT / 'chain-stratified-report.json', analysis)
    measured = report['chains']['rerank_failed']
    table = []
    for label, arms in [('全部适用题', {a: measured['arms'][a]['layers'] for a in rows}),
                        *[(s, v['arms']) for s, v in summaries.items()]]:
        for layer in ('L2_rrf100', 'L4_delivered8'):
            b, c = arms['baseline'][layer], arms['candidate'][layer]
            table.append(f"| {label} / {layer} | {b['complete_cases']}/{b['cases']} → {c['complete_cases']}/{c['cases']} | {b['macro_mrr']:.6f} → {c['macro_mrr']:.6f} | {b['macro_ndcg']:.6f} → {c['macro_ndcg']:.6f} |")
    inv = analysis['normal_input_inventory']
    text = '''# P3 混合候选分项报告与重排失效实测

日期：2026-10-20（Asia/Shanghai）。表格 BM25、正文 ts_rank 继续作为独立候选，生产默认不变。本轮完成词法结果分项、查询向量冻结及基线/候选重排失效链路对照；正常付费链路未运行。

## 词法分项

本表是对已通过 guard 的旧词法实测重新汇总，按注册 gold 的所需空间划分；不是新增实测，不与下面的新候选成绩拼成同一次验收。

| 所需空间 / 对应词法通道 | 完整命中（基线 → 候选） | MRR | nDCG |
|---|---|---|---|
| 正文 27 题 | 24/27 → 24/27 | 0.612434 → 0.612434 | 0.676736 → 0.676736 |
| 表格 15 题 | 15/15 → 15/15 | 0.646667 → 1.000000 | 0.736100 → 1.000000 |

表格 MRR/nDCG 配对：9 题改善、6 题持平、0 题退步。正文词法顺序 27/27 相同。此前以全部 42 题作为每条通道分母的数字仍保留在历史报告，本表用于回答各类题目表现。

## 重排立即不可用链路

工程 Windows 身份下，以只读 v4 公开语料、Train 冻结参数、同一数据库快照运行两臂。每臂 60 道 Dev；42 道适用排名，18 道纯结构化题单列。使用同一批 45 条真实免费 BGE-M3 查询向量；运行过程中不再请求模型。记录实际重排输入后，在生产调用点注入 RerankUnavailableError，随后走生产 RRF 回落和原文核验。

| 范围 / 层 | 完整命中（基线 → 候选） | MRR | nDCG |
|---|---|---|---|
''' + '\n'.join(table) + f'''

执行错误：基线 {analysis['execution_counts']['baseline']['errors']}/60、候选 {analysis['execution_counts']['candidate']['errors']}/60。前后 guard 相等，共享数据库快照，Holdout 未读。L3 未成功重排，不能把 RRF 回落计为成功的模型重排。完整四路、融合候选、重排输入、实际交付和充分性均保留在逐题 JSON。

L4 的 MRR/nDCG 配对：正文 2 题改善、25 题持平、0 题退步；表格 4 题改善、11 题持平、0 题退步。两臂最终漏掉相同两题：`public160-diagnostic-jpm-2025-cfi_investing-2025-12-31`、`public160-narrative-jpm-2025-1`。覆盖没有新增，改善体现在已命中来源的排序。

两臂各 42 题降级、42 题 insufficient，另 18 道纯结构化题 sufficient。排名命中不能替代证据充分性；本轮未建立适用的混合分数校准，不能由 MRR 改善推导“能够可靠回答”。

该故障是“捕获输入后立即不可用”，向量读取使用缓存；耗时不能用于推断真实模型网络延迟、真实超时性能或生产速度收益。本轮候选/evaluator 有独立摘要，不能复用旧词法实测的候选身份或拼接最好成绩。

## 预算与正常链路

用户已授权总费用不超过 ¥1，最多 45 条 embedding、120 次 rerank、零重试。本轮实际发送免费 embedding 45 次、付费 rerank 0 次、重试 0 次，费用 ¥0。

失效实验捕获正常输入 {inv['logical_requests']} 份（{inv['unique_bodies']} 个不同请求体），含 {inv['documents']} 篇文档输入、{inv['document_utf8_bytes']} UTF-8 字节；最长单篇 {inv['max_document_utf8_bytes']} 字节。字节数仅为输入清单，不能当作计费 token。

已核对[官方价格](https://www.siliconflow.cn/pricing)：BAAI/bge-m3 免费，Qwen/Qwen3-Reranker-8B 为 ¥0.28/百万 token。[官方重排接口](https://docs.siliconflow.cn/docs/api/rerank-post)未给出本型号覆盖模板、query 重复、长文处理及失败情形的完整计费硬上界；价格与本地估算不足以证明总费用 ≤¥1。因此正常链路尚未发送，缺口记录在[预算决定](../evaluation/p3/hybrid-lexical-followup-v1/normal-budget-decision.json)。

下一步接入已有供应商询证的正式答复或供应商可执行的硬费用上限，按已冻结请求逐项计算预留额；证明落在已批准预算后，运行正常链路并与失效链路分开报告。无需再次询问同一个预算。

## 验证与证据

本次定向测试 50 通过、0 失败、0 错误、0 跳过，含新增链路 18、分项工具 11、既有候选 21；1 条第三方 Starlette 弃用警告。链路入口和测试的 Ruff、格式、mypy 通过，未运行全量测试。

- [词法分项 JSON](../evaluation/p3/hybrid-lexical-followup-v1/stratified-report.json)、[失效分项 JSON](../evaluation/p3/hybrid-lexical-followup-v1/chain-stratified-report.json)。
- [失效总报告](../evaluation/p3/hybrid-lexical-followup-v1/rerank-failed/report.json)、[免费向量调用记录](../evaluation/p3/hybrid-lexical-followup-v1/embedding-capture/report.json)。
- [预算授权](../evaluation/p3/hybrid-lexical-followup-v1/approved-budget.json)、[定向 JUnit](../evaluation/p3/hybrid-lexical-followup-v1/checks/chain-targeted.xml)、[文件摘要清单](../evaluation/p3/hybrid-lexical-followup-v1/files.sha256.json)。

运行入口：scripts/p3_hybrid_followup.py summarize / prepare-chains；scripts/p3_hybrid_chain_run.py capture-embeddings / rerank-failed。归档包含具体冻结输入、候选摘要、guard、逐题原始结果及生成本报告的脚本。报告未关闭 P3 总验收、未晋级候选、未切换生产默认。
'''
    (ROOT / 'docs/implementation/2026-10-20-p3-hybrid-chain-followup.md').write_text(text, encoding='utf-8')
    print(json.dumps({k: analysis[k] for k in ('execution_counts', 'normal_input_inventory')}, ensure_ascii=True))


if __name__ == '__main__':
    main()
