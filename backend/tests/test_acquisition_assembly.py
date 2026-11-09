"""Frozen deployment input and independent-worker profile assembly."""

import hashlib
from datetime import UTC, datetime

import pytest

from app.acquisition.directory import IssuerDirectory
from app.acquisition.runtime import assemble_acquisition
from app.api.product_access import AccessEntry
from app.config.models import AcquisitionSection, ConfigFile
from app.errors import ValidationError
from app.runs import worker
from tests.conftest import make_env


def test_directory_freezes_keys_and_rejects_changed_bytes(tmp_path):
    record = {
        "issuer": {"namespace": "cn-szse", "value": "000001"},
        "name": "明确标记的测试主体",
        "org_id": "isolated-test",
        "observed_at": datetime.now(UTC),
        "source_record_sha256": "a" * 64,
    }
    directory = IssuerDirectory(records=[record])
    path = tmp_path / "directory.json"
    path.write_bytes(directory.model_dump_json().encode())
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    loaded = IssuerDirectory.load(path, sha)
    assert loaded.resolve(directory.records[0].issuer).issuer.value == "000001"
    with pytest.raises(ValidationError, match="尚未登记"):
        loaded.resolve(directory.records[0].issuer.model_copy(update={"value": "000002"}))
    with pytest.raises(ValueError, match="重复"):
        IssuerDirectory(records=[record, record])
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="摘要"):
        IssuerDirectory.load(path, sha)


def test_enablement_requires_frozen_files_and_explicit_identity():
    with pytest.raises(ValueError, match="来源部署清单"):
        AcquisitionSection(enabled=True)
    cfg = AcquisitionSection(
        enabled=True,
        source_manifest_file="source.json",
        source_manifest_sha256="a" * 64,
        issuer_directory_file="directory.json",
        issuer_directory_sha256="b" * 64,
    )
    with pytest.raises(ValueError, match="产品访问清单"):
        ConfigFile(acquisition=cfg)
    with pytest.raises(ValueError, match="显式映射"):
        AccessEntry(principal="test-user", token_sha256="c" * 64, acquire=True)
    assert not AccessEntry(principal="legacy-user", token_sha256="c" * 64).acquire


async def test_disabled_assembly_has_no_io():
    assert await assemble_acquisition(None, ConfigFile()) is None


@pytest.mark.parametrize("serving_fails", [False, True])
def test_worker_entrypoint_routes_and_closes_separate_acquisition_profile(
    tmp_path, monkeypatch, serving_fails
):
    settings = make_env()
    monkeypatch.setattr("app.config.settings.EnvSettings", lambda: settings)
    factory, engine = object(), object()
    monkeypatch.setattr("app.db.session.init_engine", lambda *a, **k: engine)
    monkeypatch.setattr("app.db.session.get_session_factory", lambda: factory)
    closed = []

    class Registry:
        async def close(self):
            closed.append("regular")

    class Acquisition:
        registry = object()

        async def close(self):
            closed.append("acquisition")

    acquisition = Acquisition()

    async def build(*args):
        return Registry()

    async def assemble(selected, cfg):
        assert selected is factory
        return acquisition

    async def serve(selected, **kwargs):
        assert selected is factory
        assert kwargs["acquisition_registry"] is acquisition.registry
        if serving_fails:
            raise RuntimeError("isolated-serving-failure")

    async def dispose(selected):
        assert selected is engine
        closed.append("engine")

    monkeypatch.setattr("app.runs.wiring.build_action_registry", build)
    monkeypatch.setattr("app.acquisition.runtime.assemble_acquisition", assemble)
    monkeypatch.setattr("app.db.session.dispose_engine", dispose)
    monkeypatch.setattr(worker, "serve", serve)
    if serving_fails:
        with pytest.raises(RuntimeError, match="isolated-serving-failure"):
            worker._main()
    else:
        worker._main()
    assert closed == ["acquisition", "regular", "engine"]
