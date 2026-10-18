"""独立 worker 必须遵守 API 同一配置路径，且启动失败也释放写连接池。"""

import pytest

from app.config.settings import EnvSettings
from app.runs import worker


@pytest.mark.parametrize("assembly_fails", [False, True])
def test_worker_uses_selected_config_and_disposes_engine(tmp_path, monkeypatch, assembly_fails):
    path = tmp_path / "isolated.yaml"
    path.write_text("runs:\n  scanner_poll_s: 0.125\n  max_attempts: 1\n", encoding="utf-8")
    settings = EnvSettings(_env_file=None, env="test", config_file=str(path))
    monkeypatch.setattr("app.config.settings.EnvSettings", lambda: settings)
    engine, factory = object(), object()
    closed = []
    observed = {}
    monkeypatch.setattr("app.db.session.init_engine", lambda *args, **kwargs: engine)
    monkeypatch.setattr("app.db.session.get_session_factory", lambda: factory)

    class Registry:
        async def close(self):
            closed.append("registry")

    async def assemble(env, config):
        observed["path"] = config.config_path
        if assembly_fails:
            raise RuntimeError("fixture-assembly-failed")
        return Registry()

    async def serve(selected_factory, **kwargs):
        assert selected_factory is factory
        observed.update(kwargs)

    async def dispose(selected_engine):
        assert selected_engine is engine
        closed.append("engine")

    monkeypatch.setattr("app.runs.wiring.build_action_registry", assemble)
    monkeypatch.setattr(worker, "serve", serve)
    monkeypatch.setattr("app.db.session.dispose_engine", dispose)
    if assembly_fails:
        with pytest.raises(RuntimeError, match="fixture-assembly-failed"):
            worker._main()
        assert closed == ["engine"]
    else:
        worker._main()
        assert observed["scanner_poll_s"] == 0.125
        assert observed["max_attempts"] == 1
        assert closed == ["registry", "engine"]
    assert observed["path"] == str(path)
