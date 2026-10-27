"""F-06～F-08新实例原件重放，保持旧五项并复核真实负数计算。"""

from __future__ import annotations

import asyncio
import importlib.util
import sys
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIVATE = ROOT / "backend/var/upload-facts-boundary-fix-20261027"
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
import psycopg
from app.facts.calculations import calculate_metric, check_balance_sheet
from app.facts.production import producer_digest
from app.facts.query import to_view
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def _previous_checks(resources, receipts):
    previous = module("previous_five_checks", ROOT / "docs/review/2026-10-27-upload-facts-scope-date-fix-evidence/run.py")
    old_five = previous.financial_checks(resources, receipts)
    url = make_url(resources["reader_url"])
    assert url.database == resources["database"] and url.username == resources["reader_role"]
    result = {"old_F01_F05": old_five}
    with psycopg.connect(url.set(drivername="postgresql").render_as_string(hide_password=False), row_factory=dict_row, connect_timeout=5) as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        identity = conn.execute("SELECT current_user,current_database(),has_table_privilege(current_user,'facts','INSERT') AS can_insert").fetchone()
        assert not identity["can_insert"]
        result["reader_identity"] = identity
        for receipt in receipts:
            rows = conn.execute("SELECT f.* FROM facts f JOIN table_cells tc ON tc.cell_id=f.source_cell_id JOIN tables t ON t.table_id=tc.table_id WHERE t.doc_id=%s AND f.superseded_by IS NULL ORDER BY f.metric_code,f.period_end,f.period_start", (receipt["ingestion"]["doc_id"],)).fetchall()
            if receipt["ticker"] == "CVX":
                assert not [f for f in rows if f["metric_code"] in {"deposits", "general_and_administrative"}]
                gaps = conn.execute("SELECT source_table_ordinal,source_row,label,reason FROM fact_gaps WHERE document_id=%s ORDER BY source_table_ordinal,source_row", (receipt["ingestion"]["doc_id"],)).fetchall()
                rejected = [g for g in gaps if (g["source_table_ordinal"],g["source_row"]) in {(156,6),(142,11),(152,12)}]
                assert {(g["source_table_ordinal"],g["source_row"]) for g in rejected} == {(156,6),(142,11),(152,12)}
                result.update(F06={"misclassified_time_deposit_facts_remaining":0,"original_two_rejected":True}, F07={"combined_sga_as_standalone_ga_remaining":0,"original_eleven_rejected":True,"rejection_rows":rejected})
            else:
                expected = {
                    "net_income": {2026:"-348828",2025:"-1154820",2024:"-354158"},
                    "operating_income": {2026:"-345416",2025:"-1134032",2024:"-306506"},
                    "income_before_tax": {2026:"-326473",2025:"-1148452",2024:"-327469"},
                    "total_equity": {2026:"-519562",2025:"-553734"},
                    "accounts_receivable_net": {2026:"256773",2025:"177627"},
                }
                restored=[]
                for code,values in expected.items():
                    selected=[f for f in rows if f["metric_code"]==code]
                    assert {(f['period_end'].year,f['value_num']) for f in selected} == {(year,Decimal(value)) for year,value in values.items()}
                    assert all(f['period_end'].month==1 and f['period_end'].day==31 and f['period_precision']=='exact' and f['scale']==1000 and f['currency']=='USD' for f in selected)
                    assert all((f['period_start'] is None) if code in {'total_equity','accounts_receivable_net'} else (str(f['period_start'])==f"{f['period_end'].year-1}-02-01") for f in selected)
                    restored.extend(selected)
                assert len(restored)==13
                calculations=[]
                for year in (2024,2025,2026):
                    views=[to_view(SimpleNamespace(**f)) for f in rows if f['period_end'].year==year]
                    margin=calculate_metric('net_margin',views)
                    revenue=next(f.value for f in views if f.metric_code=='total_revenue')
                    assert margin.value == Decimal(expected['net_income'][year])/revenue
                    balance=check_balance_sheet(views)
                    if year in (2025,2026):assert balance.status=='pass'
                    calculations.append({'year':year,'net_margin':margin.value,'balance_status':balance.status,'balance_residual':balance.residual})
                ga=[f for f in rows if f['metric_code']=='general_and_administrative']
                assert {f['value_num'] for f in ga}=={Decimal(257029),Decimal(355695),Decimal(100377)}
                result['F08']={'selected_period_values_restored':13,'facts':restored,'calculations':calculations,'standalone_ga_preserved':3}
    return result


def financial_checks(resources, receipts):
    result = _previous_checks(resources, receipts)
    from app.facts.source_snapshot import restore_source
    from app.facts.extractor import extract_table
    from app.facts.models import Scope
    from app.facts.authority import table_authority
    url = make_url(resources['reader_url'])
    assert url.database == resources['database'] and url.username == resources['reader_role']
    with psycopg.connect(url.set(drivername='postgresql').render_as_string(hide_password=False), row_factory=dict_row, connect_timeout=5) as conn:
        conn.execute('SET TRANSACTION READ ONLY')
        for receipt in receipts:
            rows=conn.execute('SELECT f.* FROM facts f JOIN table_cells tc ON tc.cell_id=f.source_cell_id JOIN tables t ON t.table_id=tc.table_id WHERE t.doc_id=%s AND f.superseded_by IS NULL ORDER BY f.metric_code,f.period_end,f.period_start',(receipt['ingestion']['doc_id'],)).fetchall()
            job=conn.execute('SELECT source_snapshot,source_snapshot_sha256 FROM fact_production_jobs WHERE job_id=%s',(receipt['facts']['job_id'],)).fetchone()
            parsed=restore_source(job['source_snapshot'],job['source_snapshot_sha256'])
            tables={t.ordinal:t for t in parsed.tables}
            if receipt['ticker']=='CVX':
                assert not [f for f in rows if f['metric_code']=='total_operating_expenses']
                assert not [f for f in rows if f['source_table_ordinal'] in (183,186)]
                assert not extract_table(tables[183],scope=Scope.CONSOLIDATED).candidates
                assert not extract_table(tables[186],scope=Scope.CONSOLIDATED).candidates
                result['F09']={'component_facts_under_total_code_remaining':0,'original_eleven_rejected':True}
            else:
                assert not [f for f in rows if f['metric_code'] in {'deferred_revenue','deferred_revenue_total'}]
                for code,values in {'deferred_revenue_current':{2026:'1068754',2025:'777135'},'deferred_revenue_noncurrent':{2026:'776547',2025:'642370'}}.items():
                    selected=[f for f in rows if f['metric_code']==code]
                    assert {(f['period_end'].year,f['value_num']) for f in selected}=={(year,Decimal(value)) for year,value in values.items()}
                    assert all(f['period_start'] is None and str(f['period_end'])==f"{f['period_end'].year}-01-31" and f['period_precision']=='exact' and f['currency']=='USD' and f['scale']==1000 for f in selected)
                assert not [f for f in rows if f['source_table_ordinal']==159]
                assert not extract_table(tables[159],scope=Scope.CONSOLIDATED).candidates
                assert table_authority(tables[159])=='note'
                assert {f['value_num'] for f in rows if f['metric_code']=='total_operating_expenses'}=={Decimal('1399730'),Decimal('1754828'),Decimal('789436')}
                result['F10']={'current_values_preserved_as_current':2,'noncurrent_values_restored':2,'unqualified_or_guessed_total_facts':0,'facts':[f for f in rows if f['metric_code'].startswith('deferred_revenue')]}
    result['F11']={'original_sixteen_subset_candidates_remaining':0,'active_subset_facts':0,'stock_compensation_authority':'note'}
    return result


def main():
    initial = module("initial_application", ROOT / "docs/review/2026-10-26-upload-facts-app-evidence/run.py")
    initial.PRIVATE = PRIVATE
    resources=initial.load(PRIVATE/'resources.json')
    assert resources['database'] not in {'fintrace_upload_facts_f57574387910','fintrace_upload_facts_98a061cd53e3','fintrace_upload_facts_9ec9df1357f8','fintrace_upload_facts_243f06af56f5','fintrace_upload_facts_5ec4ca5b47af'}
    cases=initial.sources();candidate=producer_digest()
    loop=asyncio.new_event_loop();asyncio.set_event_loop(loop)
    try:
        with initial.database_only(resources) as network:
            receipts=loop.run_until_complete(initial.application(resources,cases))
    finally:
        loop.run_until_complete(loop.shutdown_asyncgens());loop.close()
    assert producer_digest()==candidate
    readback=initial.reader(resources,receipts)
    checks=financial_checks(resources,receipts)
    for name,value in [('application-results.json',receipts),('reader-results.json',readback),('financial-checks.json',checks)]:initial.save(BASE/name,value)
    initial.save(BASE/'application-summary.json',{'status':'F09_F11_and_previous_eight_defects_passed','producer_app_sha256':candidate,'database':resources['database'],'application_role':resources['app_role'],'reader_role':resources['reader_role'],'documents':len(receipts),'auto_identified_documents':sum(r['facts']['confirmation'] is None for r in receipts),'facts_written':sum(r['facts']['result']['commit']['written'] for r in receipts),'facts_read_back':sum(len(d['facts']) for d in readback['documents']),'facts_by_document':{r['ticker']:r['facts']['result']['commit']['written'] for r in receipts},'prior_rubrik_snapshot_values_matched':readback['prior_rubrik_snapshot_values_matched'],'reported_misclassified_facts_remaining':0,'reported_missing_values_restored':13,'old_five_defects_retained':True,'rbrk_dates_checked':checks['old_F01_F05']['F05']['date_checks_total'],'python_socket_guard':network,'new_downloads':0,'model_calls':0,'gold_delta':0,'production_enabled':False})
    print('F09费用组成项0，F10明确两层且无猜测总额，F11原16组成项候选0；旧八项保持')


if __name__ == '__main__':
    main()
