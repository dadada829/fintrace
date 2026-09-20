"""EnvSettings 校验测试。

fail-fast 的价值全在这里：这些配置错误如果不在启动期拦住，会在
"某个功能被触发时"以完全无关的症状暴露出来（例如同步驱动阻塞事件循环
表现为"压测时 QPS 上不去"）。
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.config.settings import EnvSettings
from app.errors import ConfigError


def _env(**overrides: object) -> EnvSettings:
    base: dict[str, object] = {"_env_file": None}
    base.update(overrides)
    return EnvSettings(**base)  # type: ignore[arg-type]


class TestDatabaseUrl:
    def test_accepts_asyncpg(self):
        assert _env(database_url="postgresql+asyncpg://u:p@h:5432/db").database_url

    def test_rejects_sync_driver(self):
        """同步驱动会阻塞事件循环 —— 必须在配置阶段就拦住。

        这是最值得 fail-fast 的一类错误：症状（吞吐低）与原因（驱动类型）
        之间隔得很远，线上排查要花很久。
        """
        with pytest.raises(ValueError, match="asyncpg"):
            _env(database_url="postgresql://u:p@h:5432/db")

    def test_rejects_psycopg_driver(self):
        with pytest.raises(ValueError, match="asyncpg"):
            _env(database_url="postgresql+psycopg://u:p@h/db")

    def test_rejects_missing_host(self):
        with pytest.raises(ValueError):
            _env(database_url="postgresql+asyncpg:///db")


class TestRedisUrl:
    def test_accepts_redis_schemes(self):
        for url in ("redis://127.0.0.1:6379/0", "rediss://cache:6379/1"):
            assert _env(redis_url=url).redis_url == url

    def test_rejects_http_scheme(self):
        with pytest.raises(ValueError, match="redis"):
            _env(redis_url="http://127.0.0.1:6379")


class TestValidateForEnv:
    def test_defaults_are_valid(self):
        _env().validate_for_env()

    def test_prod_rejects_debug(self):
        with pytest.raises(ConfigError) as excinfo:
            _env(env="prod", debug=True).validate_for_env()
        assert "debug" in str(excinfo.value.details["problems"])

    def test_prod_rejects_console_logging(self):
        """生产必须 json 日志，否则采集端解析不了。"""
        with pytest.raises(ConfigError) as excinfo:
            _env(env="prod", log_format="console").validate_for_env()
        assert any("json" in p for p in excinfo.value.details["problems"])

    def test_prod_with_json_logging_is_ok(self):
        _env(env="prod", log_format="json").validate_for_env()

    def test_local_allows_console_and_debug(self):
        _env(env="local", debug=True, log_format="console").validate_for_env()

    def test_error_code_is_config_error(self):
        with pytest.raises(ConfigError) as excinfo:
            _env(env="prod", debug=True).validate_for_env()
        assert excinfo.value.error_code.value == "SYS_1007"
        assert excinfo.value.http_status_value == 500


class TestDefaults:
    def test_llm_api_key_absent_by_default(self):
        """默认不配置模型密钥：本地开发不应该被迫申请密钥才能跑起来。"""
        assert _env().llm_api_key is None

    def test_embedding_credentials_absent_by_default(self):
        """向量化是**独立**的凭证（DeepSeek 不提供 embedding 接口，见 ADR-0019）。"""
        env = _env()
        assert env.embedding_api_key is None
        assert env.embedding_base_url is None
        assert env.embedding_model is None

    def test_redis_enabled_by_default(self):
        assert _env().redis_enabled is True

    def test_pool_defaults_are_sane(self):
        env = _env()
        assert env.db_pool_size >= 1
        assert env.db_pool_max_overflow >= 0


class TestEnvFileDiscovery:
    """`.env` 的发现必须与当前工作目录无关。

    实际踩到的坑：`env_file=(".env",)` 是 cwd 相对的。只有在 `backend/` 下启动
    才会读到 .env；从仓库根或 IDE（工作目录设成项目根）启动时，.env 被**静默忽略**，
    回落到 localhost 占位值。症状是"连不上数据库，但配置文件明明写对了" ——
    排查方向会被完全带偏，因为没人会怀疑"文件没被读到"。
    """

    def test_env_file_is_absolute_and_anchored_to_backend(self):
        from app.config.settings import BACKEND_DIR, ENV_FILE

        assert ENV_FILE.is_absolute(), "env_file 必须是绝对路径，否则受 cwd 影响"
        assert ENV_FILE.name == ".env"
        assert ENV_FILE.parent == BACKEND_DIR

    def test_model_config_uses_absolute_env_file(self):
        """守住实现：model_config 里也必须是绝对路径。

        只断言模块常量不够 —— 有人可能把常量算对了却在 SettingsConfigDict 里
        又写回相对路径，那样测试仍会"通过"而 bug 依然存在。
        """
        env_file = EnvSettings.model_config.get("env_file")
        assert env_file, "env_file 未配置"
        paths = [env_file] if isinstance(env_file, str) else list(env_file)
        for p in paths:
            assert Path(p).is_absolute(), f"env_file 含相对路径 {p!r}，会受 cwd 影响"

    def test_env_file_is_loaded_from_another_cwd(self, tmp_path, monkeypatch):
        """切到别的目录后，.env 依然被读到（绝对路径生效的证明）。"""
        env_file = tmp_path / "custom.env"
        env_file.write_text(
            "FINTRACE_DATABASE_URL=postgresql+asyncpg://u:p@example.host:5432/db\n",
            encoding="utf-8",
        )
        monkeypatch.setitem(EnvSettings.model_config, "env_file", (str(env_file),))

        monkeypatch.chdir(tmp_path)
        settings = EnvSettings()
        assert settings.database_url == "postgresql+asyncpg://u:p@example.host:5432/db"

    def test_missing_env_file_falls_back_silently(self, tmp_path):
        """`.env` 不存在时必须能正常构造（新克隆的仓库不该因此起不来）。"""
        missing = tmp_path / "nope.env"
        settings = EnvSettings(_env_file=str(missing))
        assert settings.database_url  # 回落到默认值，不抛异常


class TestBackendPathAnchoring:
    """R-03：相对路径必须锚定到 backend/，与当前工作目录无关。

    `.env` 已经修过完全相同的坑（见 TestEnvFileDiscovery），但 `config.yaml`
    与 `storage.data_dir` 漏了。症状是静默的：文件读不到时 `load_config_file`
    返回全默认值，不报错也不打日志，而 `app_created` 日志里照样打印
    `config_file: config.yaml`，反向误导排障人以为配置已加载。
    """

    def test_relative_config_file_is_anchored_to_backend(self, tmp_path, monkeypatch):
        from app.config import settings as settings_module
        from app.config.manager import ConfigManager
        from tests.conftest import make_env

        fake_backend = tmp_path / "backend"
        fake_backend.mkdir()
        (fake_backend / "config.yaml").write_text("logging:\n  level: ERROR\n", encoding="utf-8")
        monkeypatch.setattr(settings_module, "BACKEND_DIR", fake_backend)

        elsewhere = tmp_path / "elsewhere"
        elsewhere.mkdir()
        monkeypatch.chdir(elsewhere)

        manager = ConfigManager(make_env(config_file="config.yaml"))

        assert Path(manager.config_path) == fake_backend / "config.yaml"
        # 关键断言：读到的必须是文件里的值，而不是默认值 INFO
        assert manager.file.logging.level == "ERROR"

    def test_absolute_config_file_is_left_alone(self, tmp_path, monkeypatch):
        from app.config import settings as settings_module
        from app.config.manager import ConfigManager
        from tests.conftest import make_env

        monkeypatch.setattr(settings_module, "BACKEND_DIR", tmp_path / "backend")
        config_path = tmp_path / "custom" / "c.yaml"
        config_path.parent.mkdir()
        config_path.write_text("logging:\n  level: WARNING\n", encoding="utf-8")

        manager = ConfigManager(make_env(config_file=str(config_path)))
        assert Path(manager.config_path) == config_path
        assert manager.file.logging.level == "WARNING"

    def test_relative_data_dir_is_anchored_and_input_not_mutated(self, tmp_path, monkeypatch):
        """storage.data_dir 同理；并且不能就地改调用方持有的配置对象。"""
        from app.config import settings as settings_module
        from app.config.manager import ConfigManager
        from app.config.models import ConfigFile, StorageSection
        from tests.conftest import make_env

        fake_backend = tmp_path / "backend"
        monkeypatch.setattr(settings_module, "BACKEND_DIR", fake_backend)

        passed_in = ConfigFile(storage=StorageSection(data_dir="./var/data", min_free_mb=0))
        manager = ConfigManager(make_env(), file_config=passed_in)

        assert Path(manager.file.storage.data_dir) == fake_backend / "var" / "data"
        assert passed_in.storage.data_dir == "./var/data", "锚定不能就地修改入参"

    def test_backend_dir_is_absolute(self):
        from app.config.settings import BACKEND_DIR, resolve_backend_path

        assert BACKEND_DIR.is_absolute()
        assert resolve_backend_path("var/data") == BACKEND_DIR / "var" / "data"


class TestPlaceholderConfigDetection:
    """能识别"当前用的是占位默认值"，从而把"配置缺失"与"依赖挂了"区分开。"""

    def test_defaults_are_detected_as_placeholder(self):
        settings = EnvSettings(_env_file=None)
        assert settings.is_using_default_database() is True
        assert settings.is_using_default_redis() is True

    def test_explicit_values_are_not_placeholder(self):
        settings = EnvSettings(
            _env_file=None,
            database_url="postgresql+asyncpg://real:pw@192.168.100.128:5432/postgres",
            redis_url="redis://:pw@192.168.100.128:6379/0",
        )
        assert settings.is_using_default_database() is False
        assert settings.is_using_default_redis() is False

    @pytest.mark.asyncio
    async def test_database_check_reports_placeholder_config_in_failure(self):
        """占位配置下的连接失败，必须在原因里点明"配置没生效"。

        否则排障人看到的只是"连接失败：ConnectionRefusedError"，
        会去查数据库服务，而真正的问题是 .env 没被读到。
        """
        from app.db.session import init_engine
        from app.health.checks import make_database_check
        from app.health.registry import CheckStatus

        init_engine("postgresql+asyncpg://u:p@127.0.0.1:1/none")

        with_flag = await make_database_check(using_placeholder_config=True)()
        without_flag = await make_database_check(using_placeholder_config=False)()

        assert with_flag.status is CheckStatus.FAILED
        assert "占位配置" in with_flag.message
        assert without_flag.status is CheckStatus.FAILED
        assert "占位配置" not in without_flag.message


class TestDefaultConstants:
    def test_placeholder_defaults_point_at_localhost(self):
        """占位值指向 127.0.0.1 —— 忘了配 .env 时立刻连接失败（fail fast），
        而不是悄悄连上某个意外的库。"""
        from app.config.settings import DEFAULT_DATABASE_URL, DEFAULT_REDIS_URL

        assert "127.0.0.1" in DEFAULT_DATABASE_URL
        assert "127.0.0.1" in DEFAULT_REDIS_URL

    def test_settings_module_contains_no_real_host(self):
        """守住边界：真实部署地址与密码绝不允许写进这个 Git 跟踪的文件。

        这是一条安全约束而不是风格偏好 —— settings.py 进 Git，
        一旦写入密码就等于提交进版本历史，后续删除也无法挽回。
        """
        source = Path(__file__).resolve().parents[1] / "app" / "config" / "settings.py"
        text = source.read_text(encoding="utf-8")
        for forbidden in ("192.168.100.128", "1234@", "postgres:1234"):
            assert forbidden not in text, f"settings.py 中出现了真实凭据片段：{forbidden}"
