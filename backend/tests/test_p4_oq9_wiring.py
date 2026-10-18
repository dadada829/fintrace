"""OQ9 装配失败应在连接和外调之前拒绝；本文件不需要数据库。"""

import pytest
from pydantic import SecretStr

from app.config.manager import ConfigManager
from app.config.settings import EnvSettings
from app.errors import ConfigError, ValidationError
from app.runs.isolation import EnvironmentBinding
from app.runs.retrieval import RetrievalManifest
from app.runs.wiring import build_action_registry
from tests.conftest import make_config_file
from tests.test_p4_oq9_usage import profile


@pytest.mark.parametrize("case", ["disabled", "missing_dsn", "same_role", "prod", "unverified"])
async def test_wiring_refuses_unregistered_or_unverified_runtime(tmp_path, monkeypatch, case):
    manifest = RetrievalManifest(
        parser_version="fixture-v1",
        allowed_doc_ids=["00000000-0000-0000-0000-000000000001"],
        embedding=profile(verified=case != "unverified"),
        rerank=profile(kind="rerank", usage_schema="rerank-meta-v1"),
        reader=EnvironmentBinding(
            host="127.0.0.1",
            port=5432,
            database="fixture",
            role="reader",
            schema_name="fixture",
            search_path=["fixture", "public"],
            forbidden_databases=["p3_eval"],
            schema_sha256="0" * 64,
            tables={"documents": "0" * 64},
            migration_revisions=["fixture-v1"],
        ),
    )
    path = tmp_path / "manifest.json"
    path.write_text(manifest.model_dump_json(), encoding="utf-8")
    writer = "postgresql+asyncpg://writer:fixture@127.0.0.1/fixture"
    reader = writer if case == "same_role" else writer.replace("writer:", "reader:")
    settings = EnvSettings(
        _env_file=None,
        env="prod" if case == "prod" else "local",
        database_url=writer,
        runs_retrieval_database_url=None if case == "missing_dsn" else reader,
        embedding_api_key=SecretStr("fixture"),
    )
    config = ConfigManager(
        settings,
        file_config=make_config_file(
            tmp_path, runs={"retrieval_manifest_path": None if case == "disabled" else str(path)}
        ),
    )

    def forbid_engine(*args, **kwargs):
        raise AssertionError("拒绝条件尚未通过，不应创建数据库连接")

    monkeypatch.setattr("app.runs.wiring.create_async_engine", forbid_engine)
    if case == "disabled":
        registry = await build_action_registry(settings, config)
        with pytest.raises(ValidationError):
            registry.get("p3.retrieve@1")
    else:
        with pytest.raises(ConfigError):
            await build_action_registry(settings, config)
