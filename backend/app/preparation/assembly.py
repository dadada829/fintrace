"""复用应用 DB、配置和生命周期，来源连接只从受信任登记加载。"""

from app.config.settings import resolve_backend_path
from app.preparation.catalog import MaterialCatalog
from app.preparation.runtime import PreparationRuntime


async def assemble(factory, product_factory, config, *, acquisition=None, facts=None):
    if not config.preparation.enabled:
        return None
    if not config.p7.enabled:
        return None
    catalog = MaterialCatalog(
        resolve_backend_path(config.preparation.catalog_file), config.preparation.catalog_sha256
    )
    try:
        catalog.load()
    except BaseException:
        await catalog.close()
        raise
    service = PreparationRuntime(
        factory,
        product_factory,
        catalog=catalog,
        access_file=resolve_backend_path(config.ingest.product_access_file),
        access_sha256=config.ingest.product_access_sha256,
        runs_config=config.runs,
        config=config.preparation,
        handoff_path=(
            resolve_backend_path(config.preparation.handoff_manifest_file)
            if config.preparation.handoff_manifest_file
            else None
        ),
        handoff_public_key_b64=config.preparation.handoff_public_key_b64,
        acquisition=acquisition,
        facts=facts,
        ocr_enabled=config.ingest.ocr_enabled,
    )
    service.start()
    return service
