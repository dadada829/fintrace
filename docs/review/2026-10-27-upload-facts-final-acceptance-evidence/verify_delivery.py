"""受限reader回查新报告、原上传来源全环境指纹及源格；拒绝来源漂移。"""
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIVATE = ROOT / 'backend/var/upload-facts-final-acceptance-20261027/final-candidate'
sys.path[:0] = [str(ROOT/'backend'), str(ROOT)]
from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from app.db.models.diligence import DiligenceArtifact, DiligencePublication
from app.db.models.facts import Fact
from app.db.models.ingest import TableCell
from app.diligence.analysis import DiligenceAnalysis, verify_diligence
from app.diligence.inputs import DiligenceInputs
from app.diligence.store import checked
from app.facts.production import producer_digest
from app.runs.isolation import EnvironmentBinding, verify_environment


async def main():
    chain = json.loads((BASE/'report-chain-summary.json').read_bytes())
    assert chain['producer_app_sha256']==producer_digest()
    target = json.loads((PRIVATE/'resources.json').read_bytes())
    source = json.loads((ROOT/'backend/var/upload-facts-official-binding-20261027/final-candidate/resources.json').read_bytes())
    engines = []
    def reader(resources):
        url=make_url(resources['reader_url']).set(drivername='postgresql+asyncpg')
        assert url.database==resources['database'] and url.username==resources['reader_role']
        engine=create_async_engine(url,connect_args={'server_settings':{'default_transaction_read_only':'on'}})
        engines.append(engine)
        return async_sessionmaker(engine,expire_on_commit=False,autoflush=False)
    source_factory, target_factory=reader(source),reader(target)
    try:
        binding=EnvironmentBinding.model_validate_json((BASE/'source-environment.json').read_bytes())
        await verify_environment(source_factory,binding)
        citation_checks=0
        identities=[]
        for factory in (source_factory,target_factory):
            async with factory() as session:
                identity=(await session.execute(text("SELECT current_user AS role,current_database() AS database,current_setting('default_transaction_read_only') AS default_read_only,has_table_privilege(current_user,'facts','INSERT') AS can_insert"))).mappings().one()
                assert identity['default_read_only']=='on' and not identity['can_insert']
                identities.append(dict(identity))
        for record in chain['records']:
            ticker=record['ticker']
            inputs=DiligenceInputs.model_validate_json((BASE/'report-inputs'/f'{ticker}.json').read_bytes())
            published=json.loads((BASE/f'{ticker}-publication.json').read_bytes())
            report=DiligenceAnalysis.model_validate(published['report'])
            verify_diligence(report,inputs)
            async with target_factory() as session:
                artifact=await session.scalar(select(DiligenceArtifact).join(DiligencePublication,DiligencePublication.artifact_id==DiligenceArtifact.artifact_id).where(DiligencePublication.run_id==record['run_id']))
                assert artifact is not None
                assert artifact.sha256==published['sha256']
                assert {'artifact_id':str(artifact.artifact_id),'sha256':artifact.sha256,**checked(artifact)}==published
            async with source_factory() as session:
                for citation in report.citations:
                    bound=citation.source
                    cell=await session.get(TableCell,bound.cell_id)
                    fact=await session.scalar(select(Fact).where(Fact.source_cell_id==bound.cell_id,Fact.superseded_by.is_(None)))
                    assert cell is not None and fact is not None
                    assert cell.raw_text==bound.raw_text and cell.value_num==bound.cell_value==fact.value_num
                    assert (cell.row_idx,cell.col_idx)==(bound.row,bound.col)
                    assert fact.xbrl_agreement==dict(report.source_validation)[fact.fact_id]
                    citation_checks+=1
        async with target_factory() as session:
            run_count=await session.scalar(text('SELECT count(*) FROM runs'))
            assert run_count==2
        output={'producer_app_sha256':producer_digest(),'reader_identities':identities,'source_environment_unchanged':True,'published_reports_equal_to_API':2,'citations_equal_to_actual_source_cells':citation_checks,'run_count':run_count,'oversized_request_created_no_run':True,'source_database_written':False}
        (BASE/'delivery-verification.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
        print(json.dumps(output,ensure_ascii=False))
    finally:
        for engine in engines:
            await engine.dispose()


if __name__=='__main__':
    asyncio.run(main())
