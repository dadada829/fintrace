import asyncio
import json
import os
import sys
import time
from pathlib import Path

root = Path.cwd()
sys.path[:0] = [str(root), str(root / 'backend')]
os.environ['FINTRACE_P3_PUBLIC_RUNTIME'] = 'public-v4-complete-source-20261011'
from scripts.p3_public_preaccept import *
from scripts.p3_gold_contract import GoldManifest

q = root / 'backend/var/p3-runtime-closure-v1'
old = root / 'backend/var/p3-public-rebuild-v4'

async def main():
    sources, _ = inventory()
    gold = GoldManifest.model_validate_json((old / 'binding/gold.json').read_bytes())
    catalog = SourceCatalog.model_validate_json((old / 'binding/sources.json').read_bytes())
    recipe = json.loads((old / 'binding/producer.json').read_bytes())
    selected = []
    for p in sorted((old / 'preaccept/queries').glob('*.json')):
        r = json.loads(p.read_bytes())
        if r['bundle']['retrieval_health'] == 'degraded' or r.get('category') == 'incomparable_period':
            selected.append(r)
    assert len(selected) == 9
    config = ConfigManager(); eo = config.file.embedding; ro = config.file.rerank
    embedding = EmbeddingClient(base_url=config.embedding_base_url, api_key=config.embedding_api_key,
        model=config.embedding_model, dim=eo.dim, batch_size=eo.batch_size, timeout_s=eo.timeout_s, max_retries=eo.max_retries)
    rerank = RerankClient(base_url=config.rerank_base_url, api_key=config.rerank_api_key,
        model=config.rerank_model, timeout_s=ro.timeout_s, max_retries=ro.max_retries)
    engine = create_async_engine(runtime_dsn('reader'), connect_args={'timeout':10})
    reader = async_sessionmaker(engine, expire_on_commit=False)
    originals = {s.document.source_sha256: verified_bytes(s) for s in sources}
    dsn = make_url(runtime_dsn('reader')).set(drivername='postgresql').render_as_string(hide_password=False)
    results = []
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute('SET TRANSACTION READ ONLY')
            adapter = ActualAdapter(catalog, conn, recipe['parser_version'], json.loads((old / 'binding/unit-bindings.json').read_bytes()))
            async def original_source(doc_id, source_sha256):
                assert adapter.documents[source_sha256]['doc_id'] == str(doc_id)
                return originals.get(source_sha256)
            deps = RetrievalDeps(session_factory=reader, embedding=embedding, rerank=rerank, original_source=original_source)
            cases = {c.gold_id:c for c in gold.cases}
            for r in selected:
                constraints = r['bundle']['constraints']
                kwargs = {k:constraints[k] for k in ('allowed_doc_ids','entity_id')}
                if r['positive']:
                    kwargs.update({k:constraints[k] for k in ('metric_code','scope','currency','period_start','period_end','period_type')})
                body = RetrieveRequest(query=r['bundle']['query'], **kwargs,
                    manifest=RetrieveManifest(parser_version=recipe['parser_version'], evaluation_schema_frozen=False))
                actual = bundle_to_model(await run_evidence_retrieval(deps, body=body, deadline=time.monotonic()+45)).model_dump(mode='json')
                result = {'id':r['id'],'positive':r['positive'],'bundle':actual}
                if r['positive']:
                    result['score'] = adapter.score(cases[r['id']], actual)
                else:
                    result['expected_sufficiency'] = r['expected_sufficiency']
                    result['expected_status_matched'] = actual['sufficiency'] == r['expected_sufficiency']
                    result['no_numeric_answer'] = len(actual['answer_slots']) == 0
                results.append(result)
                print(json.dumps({'id':r['id'],'health':actual['retrieval_health'], 'complete': result.get('score',{}).get('complete'), 'sufficiency':actual['sufficiency']}), flush=True)
        with (q / 'targeted-live.json').open('xb') as stream:
            stream.write((json.dumps({'results':results,'private_holdout_read':False}, ensure_ascii=False, indent=2)+'\n').encode())
        assert all(r['bundle']['retrieval_health']=='normal' for r in results)
        assert all(r['score']['complete'] if r['positive'] else r['expected_status_matched'] and r['no_numeric_answer'] for r in results)
    finally:
        await embedding.close(); await rerank.close(); await engine.dispose()

asyncio.run(main())
