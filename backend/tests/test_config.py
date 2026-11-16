"""配置层测试。

覆盖三层合并的关键语义：
- config.yaml 缺失时用默认值（配置是可选覆盖，不是必需）
- 配置文件写错时报"人能照着修"的错误（含字段定位，不含原始值）
- 动态覆盖只接受白名单键，且非法值必须被拒绝而不是把服务改坏
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from app.config.loader import load_config_file
from app.config.manager import ConfigManager, is_overridable, overridable_keys
from app.config.models import ConfigFile
from app.errors import ConfigError
from tests.conftest import make_config_file, make_env


class TestLoader:
    def test_missing_file_falls_back_to_defaults(self, tmp_path: Path) -> None:
        """文件不存在 ≠ 启动失败。默认值必须自成一套可用配置。

        这保证了"新同学 clone 下来什么都不配就能跑起来"。
        """
        config = load_config_file(tmp_path / "nope.yaml")
        assert isinstance(config, ConfigFile)
        assert config.app.name == "FinTrace"
        assert config.logging.format == "json"

    def test_empty_file_uses_defaults(self, tmp_path: Path) -> None:
        path = tmp_path / "empty.yaml"
        path.write_text("", encoding="utf-8")
        assert load_config_file(path).app.name == "FinTrace"

    def test_reads_values(self, tmp_path: Path) -> None:
        path = tmp_path / "c.yaml"
        path.write_text(
            yaml.safe_dump({"logging": {"level": "DEBUG", "format": "console"}}),
            encoding="utf-8",
        )
        config = load_config_file(path)
        assert config.logging.level == "DEBUG"
        assert config.logging.format == "console"

    def test_invalid_yaml_syntax_reports_path(self, tmp_path: Path) -> None:
        path = tmp_path / "bad.yaml"
        path.write_text("logging: [unclosed\n", encoding="utf-8")
        with pytest.raises(ConfigError) as excinfo:
            load_config_file(path)
        assert excinfo.value.error_code.value == "SYS_1007"
        assert "YAML" in excinfo.value.message
        assert excinfo.value.details["path"] == str(path)

    def test_wrong_type_reports_field_location(self, tmp_path: Path) -> None:
        """字段类型错要能指出是哪个字段，而不是抛裸的 ValidationError。"""
        path = tmp_path / "wrong.yaml"
        path.write_text(yaml.safe_dump({"logging": {"level": 123}}), encoding="utf-8")
        with pytest.raises(ConfigError) as excinfo:
            load_config_file(path)

        issues = excinfo.value.details["issues"]
        assert any("level" in issue["loc"] for issue in issues)

    def test_unknown_field_is_rejected(self, tmp_path: Path) -> None:
        """extra=forbid：配置写错键名要报错，不能静默忽略。

        静默忽略的后果是"我明明改了配置却没生效"，排查成本极高。
        """
        path = tmp_path / "extra.yaml"
        path.write_text(yaml.safe_dump({"logging": {"levl": "DEBUG"}}), encoding="utf-8")
        with pytest.raises(ConfigError) as excinfo:
            load_config_file(path)
        assert any("levl" in str(issue["loc"]) for issue in excinfo.value.details["issues"])

    def test_root_must_be_mapping(self, tmp_path: Path) -> None:
        path = tmp_path / "list.yaml"
        path.write_text("- a\n- b\n", encoding="utf-8")
        with pytest.raises(ConfigError, match="根节点必须是对象"):
            load_config_file(path)

    def test_does_not_echo_sensitive_values_in_error(self, tmp_path: Path) -> None:
        """报错信息里不回显原始值：配置可能含内网地址等敏感信息。"""
        path = tmp_path / "sensitive.yaml"
        secret_like = "internal-host.corp.local"
        path.write_text(yaml.safe_dump({"logging": {"level": secret_like}}), encoding="utf-8")
        with pytest.raises(ConfigError) as excinfo:
            load_config_file(path)
        assert secret_like not in str(excinfo.value.details)

    @pytest.mark.parametrize("name", ["", "X Bad", "X:Bad", "X\r\nInjected"])
    def test_trace_header_must_be_valid_http_field_name(self, name: str) -> None:
        with pytest.raises(ValueError, match="trace_header"):
            ConfigFile(http={"trace_header": name})


class TestOverridableWhitelist:
    def test_known_keys_allowed(self):
        assert is_overridable("logging.level")
        assert is_overridable("health.timeout_s")
        assert is_overridable("llm.model")

    def test_structured_health_check_paths_allowed(self):
        assert is_overridable("health.checks.redis.critical")
        assert is_overridable("health.checks.database.timeout_s")

    def test_embedding_keys_allowed_but_dim_is_not(self):
        """embedding 的可调项与不可调项，边界写在白名单里。

        `model` / `batch_size` 允许覆盖（换模型、按服务端限流调批大小都是运营动作）；
        **`dim` 不允许** —— 它是 `chunk_embeddings.embedding` 的列维度契约（ADR-0019）。
        允许覆盖只会把"改配置"和"建迁移"混为一谈，而且症状出现在离动作很远的写入路径上。
        """
        for key in ("embedding.model", "embedding.batch_size", "embedding.timeout_s"):
            assert is_overridable(key), key
        assert not is_overridable("embedding.dim")

    def test_rerank_keys_allowed_but_base_url_is_not(self):
        """rerank 与 embedding 对称：五个键可覆盖，base_url 刻意不可（R-19）。

        改 rerank 参数是明示的运营动作 —— ADR-0020 写了"8B 计费不可接受时降档
        4B"（rerank.model）、候选集规模随检索质量调（rerank.max_documents）。
        这两个动作曾只能改 config.yaml + 重启；白名单里 llm 有 3 键、
        embedding 有 5 键而 rerank 一个都没有，读起来会"自然以为 rerank 也有"。
        `base_url` 不加：换供应商不是运行时动作（embedding 的也没加）。
        """
        for key in (
            "rerank.model",
            "rerank.timeout_s",
            "rerank.max_retries",
            "rerank.max_documents",
            "rerank.probe_on_ready",
        ):
            assert is_overridable(key), key
        assert not is_overridable("rerank.base_url")

    def test_overridable_keys_include_rerank_model_in_snapshot(self, tmp_path: Path):
        """/meta/config 的清单必须含 rerank 键：给出不完整清单比不给更糟。"""
        manager = ConfigManager(make_env(), file_config=make_config_file(tmp_path))

        keys = manager.effective_dict()["overridable_keys"]

        assert "rerank.model" in keys
        assert "rerank.max_documents" in keys

    def test_dangerous_keys_rejected(self):
        """这些键不在白名单，改它们会绕过部署流程或泄露信息。

        api_prefix 改了会让所有客户端 404；health.checks 整体替换会关掉
        就绪判定；storage.data_dir 改了会让服务写到意外位置。
        """
        for key in (
            "app.api_prefix",
            "health.checks",
            "storage.data_dir",
            "http.cors_origins",
            "logging",
        ):
            assert not is_overridable(key), key

    def test_overridable_keys_is_nonempty_and_sorted(self):
        keys = overridable_keys()
        assert keys
        assert keys == sorted(keys)

    def test_overridable_keys_expands_structural_paths(self, tmp_path: Path) -> None:
        """清单必须包含结构化路径的具体展开，且与 is_overridable 完全一致。

        旧实现只返回精确表：`health.checks.redis.critical` 明明允许覆盖，
        却不在清单里 —— /api/v1/meta/config 给出不完整清单比不给更糟
        （运维会据此得出"这个键不能调"的错误结论）。
        """
        manager = ConfigManager(make_env(), file_config=make_config_file(tmp_path))
        # 配置里声明了哪些检查，就展开哪些（而不是写死一份名单）
        config = make_config_file(tmp_path)
        config.health.checks["custom_probe"] = config.health.checks["database"].model_copy()

        keys = set(overridable_keys(config.health.checks))
        for name in ("database", "redis", "llm", "disk", "custom_probe"):
            for field in ("enabled", "critical", "timeout_s"):
                assert f"health.checks.{name}.{field}" in keys

        # 清单里的每一项都必须真的可覆盖（两边不能各说各话）
        assert all(is_overridable(key) for key in keys)
        # 反向：可覆盖的结构化路径也不能漏（用配置里的检查名逐一验证）
        for name in config.health.checks:
            assert f"health.checks.{name}.critical" in keys

        snapshot = manager.effective_dict()
        assert "health.checks.database.critical" in snapshot["overridable_keys"]

    def test_overridable_keys_without_health_section_stays_exact_only(self):
        """不传检查名时不凭空造键（调用方有义务给出当前生效的检查名）。"""
        keys = overridable_keys()
        assert keys
        assert all(is_overridable(key) for key in keys)
        assert not any(key.startswith("health.checks.") for key in keys)


class TestConfigManager:
    def test_dotted_get(self, tmp_path: Path) -> None:
        manager = ConfigManager(make_env(), file_config=make_config_file(tmp_path))
        assert manager.get("app.name") == "FinTrace"
        assert manager.get("logging.level") == "INFO"
        assert manager.get("health.checks.database.critical") is True
        assert manager.get("does.not.exist", "fallback") == "fallback"

    def test_env_overrides_file_for_log_settings(self, tmp_path: Path) -> None:
        """env 优先级高于 config.yaml（部署差异要能压过仓库里的默认值）。"""
        env = make_env(log_level="ERROR", log_format="console")
        manager = ConfigManager(env, file_config=make_config_file(tmp_path))
        assert manager.log_level == "ERROR"
        assert manager.log_format == "console"

    def test_apply_valid_overrides(self, tmp_path: Path) -> None:
        manager = ConfigManager(make_env(), file_config=make_config_file(tmp_path))
        manager.apply_overrides({"logging.level": "DEBUG", "llm.model": "gpt-4o"})

        assert manager.file.logging.level == "DEBUG"
        assert manager.file.llm.model == "gpt-4o"
        assert set(manager.overrides) == {"logging.level", "llm.model"}

    def test_rejects_non_whitelisted_keys(self, tmp_path: Path) -> None:
        manager = ConfigManager(make_env(), file_config=make_config_file(tmp_path))
        manager.apply_overrides({"app.api_prefix": "/hacked"})

        assert manager.file.app.api_prefix == "/api/v1"
        assert manager.overrides == {}

    def test_rejects_invalid_value_and_keeps_previous_config(self, tmp_path: Path) -> None:
        """非法值必须整批拒绝，且不能把服务改坏。

        "改动不生效"是可接受的降级；"配置被改坏导致起不来"不可接受。
        """
        manager = ConfigManager(make_env(), file_config=make_config_file(tmp_path))
        manager.apply_overrides({"logging.level": "DEBUG"})
        assert manager.file.logging.level == "DEBUG"

        manager.apply_overrides({"logging.level": "NOT_A_LEVEL"})  # 非法枚举值
        assert manager.file.logging.level == "DEBUG", "非法覆盖应保留最近有效配置"
        assert manager.overrides == {"logging.level": "DEBUG"}

    def test_mixed_valid_and_invalid_keeps_valid(self, tmp_path: Path) -> None:
        manager = ConfigManager(make_env(), file_config=make_config_file(tmp_path))
        manager.apply_overrides({"logging.level": "WARNING", "storage.data_dir": "/tmp/evil"})

        assert manager.file.logging.level == "WARNING"
        assert "storage.data_dir" not in manager.overrides

    def test_effective_dict_hides_secrets(self, tmp_path: Path) -> None:
        manager = ConfigManager(make_env(), file_config=make_config_file(tmp_path))
        snapshot = manager.effective_dict()

        assert snapshot["integrations"]["llm"]["key_state"] == "missing"
        assert snapshot["env"] == "test"
        assert "overridable_keys" in snapshot

    def test_llm_api_key_never_appears_in_plain_dict(self, tmp_path: Path) -> None:
        from pydantic import SecretStr

        env = make_env(llm_api_key=SecretStr("sk-fixtureA1b2C3d4E5f6"))
        manager = ConfigManager(env, file_config=make_config_file(tmp_path))

        assert manager.llm_api_key == "sk-fixtureA1b2C3d4E5f6"  # 内部可用
        assert "sk-fixtureA1b2C3d4E5f6" not in str(manager.effective_dict())  # 对外不可见

    def test_embedding_env_overrides_file_config(self, tmp_path: Path) -> None:
        """embedding 的三项走与 llm 相同的优先级：.env > config.yaml。"""
        from pydantic import SecretStr

        env = make_env(
            embedding_api_key=SecretStr("sk-fixtureA1b2C3d4E5f6"),
            embedding_base_url="https://embed.example.com/v1",
            embedding_model="BAAI/bge-large-zh-v1.5",
        )
        manager = ConfigManager(env, file_config=make_config_file(tmp_path))

        assert manager.embedding_base_url == "https://embed.example.com/v1"
        assert manager.embedding_model == "BAAI/bge-large-zh-v1.5"

        snapshot = manager.effective_dict()
        integration = snapshot["integrations"]["embedding"]
        # 只报状态，不回显密钥本身（同 llm 的 key_state）
        assert integration["key_state"] == "configured"
        assert integration["dim"] == 1024
        assert "sk-fixtureA1b2C3d4E5f6" not in str(snapshot)

    def test_embedding_missing_key_is_reported_as_missing(self, tmp_path: Path) -> None:
        manager = ConfigManager(make_env(), file_config=make_config_file(tmp_path))
        assert manager.effective_dict()["integrations"]["embedding"]["key_state"] == "missing"

    def test_rerank_defaults_come_from_config_file(self, tmp_path: Path) -> None:
        manager = ConfigManager(make_env(), file_config=make_config_file(tmp_path))
        assert manager.rerank_base_url == "https://api.siliconflow.cn/v1"
        assert manager.rerank_model == "Qwen/Qwen3-Reranker-8B"
        assert manager.file.rerank.max_documents == 100

    def test_rerank_env_overrides_file_config(self, tmp_path: Path) -> None:
        """rerank 三项走与 embedding 相同的优先级：.env > config.yaml。"""
        from pydantic import SecretStr

        env = make_env(
            rerank_api_key=SecretStr("sk-fixtureA1b2C3d4E5f6"),
            rerank_base_url="https://rerank.example.com/v1",
            rerank_model="custom/reranker",
        )
        manager = ConfigManager(env, file_config=make_config_file(tmp_path))

        assert manager.rerank_base_url == "https://rerank.example.com/v1"
        assert manager.rerank_model == "custom/reranker"

    def test_rerank_key_falls_back_to_embedding_key(self, tmp_path: Path) -> None:
        """同供应商同 key（硅基流动实测两边都通）：没单独配就复用 embedding 的。"""
        from pydantic import SecretStr

        env = make_env(embedding_api_key=SecretStr("sk-fixtureA1b2C3d4E5f6"))
        manager = ConfigManager(env, file_config=make_config_file(tmp_path))

        assert manager.rerank_api_key == "sk-fixtureA1b2C3d4E5f6"
        # 快照里只报状态；且 rerank 的 key_state 看回退后的 key，不能显示 missing
        snapshot = manager.effective_dict()
        assert snapshot["integrations"]["rerank"]["key_state"] == "configured"
        assert "sk-fixtureA1b2C3d4E5f6" not in str(snapshot)

    def test_rerank_key_overrides_embedding_key_when_both_set(self, tmp_path: Path) -> None:
        from pydantic import SecretStr

        env = make_env(
            embedding_api_key=SecretStr("sk-embed"),
            rerank_api_key=SecretStr("sk-rerank"),
        )
        manager = ConfigManager(env, file_config=make_config_file(tmp_path))

        assert manager.rerank_api_key == "sk-rerank"

    @pytest.mark.asyncio
    async def test_refresh_without_db_reloads_file(self, tmp_path: Path) -> None:
        """with_db=False 时只重载文件，不触碰数据库（测试与离线场景需要）。"""
        path = tmp_path / "config.yaml"
        path.write_text(yaml.safe_dump({"logging": {"level": "ERROR"}}), encoding="utf-8")

        manager = ConfigManager(make_env(config_file=str(path)))
        assert manager.file.logging.level == "ERROR"

        path.write_text(yaml.safe_dump({"logging": {"level": "WARNING"}}), encoding="utf-8")
        await manager.refresh(with_db=False)
        assert manager.file.logging.level == "WARNING"

    @pytest.mark.asyncio
    @pytest.mark.parametrize("initial", [False, True])
    async def test_presentation_file_refresh_survives_static_lock(
        self, tmp_path: Path, initial: bool
    ) -> None:
        path = tmp_path / "config.yaml"
        path.write_text(
            yaml.safe_dump({"answer_presentation": {"enabled": initial}}), encoding="utf-8"
        )
        manager = ConfigManager(make_env(config_file=str(path)))
        manager.lock_static_settings()

        path.write_text(
            yaml.safe_dump({"answer_presentation": {"enabled": not initial}}), encoding="utf-8"
        )
        await manager.refresh(with_db=False)

        assert manager.file.answer_presentation.enabled is not initial
        assert manager.file.answer_synthesis.enabled is False
        assert "answer_presentation.enabled" in manager.effective_dict()["overridable_keys"]

    def test_presentation_override_keeps_type_validation_and_static_boundaries(
        self, tmp_path: Path
    ) -> None:
        manager = ConfigManager(make_env(), file_config=make_config_file(tmp_path))
        manager.lock_static_settings()
        manager.apply_overrides({"answer_presentation.enabled": True})
        assert manager.file.answer_presentation.enabled is True
        manager.apply_overrides({"answer_presentation.enabled": "invalid"})
        assert manager.file.answer_presentation.enabled is True
        assert manager.overrides == {"answer_presentation.enabled": True}
        manager.apply_overrides({"answer_presentation.enabled": False})
        assert manager.file.answer_presentation.enabled is False
        for key in (
            "answer_synthesis.enabled",
            "answer_synthesis.text_evidence_enabled",
            "answer_synthesis.composite_enabled",
            "retrieval.calibration_file",
            "ingest.product_models_enabled",
        ):
            assert not is_overridable(key), key

    @pytest.mark.asyncio
    async def test_presentation_switch_cannot_refresh_alongside_static_change(
        self, tmp_path: Path
    ) -> None:
        path = tmp_path / "config.yaml"
        path.write_text(
            yaml.safe_dump({"answer_presentation": {"enabled": True}}), encoding="utf-8"
        )
        manager = ConfigManager(make_env(config_file=str(path)))
        manager.lock_static_settings()
        path.write_text(
            yaml.safe_dump(
                {
                    "answer_presentation": {"enabled": False},
                    "answer_synthesis": {"enabled": True},
                }
            ),
            encoding="utf-8",
        )

        await manager.refresh(with_db=False)

        assert manager.file.answer_presentation.enabled is True
        assert manager.file.answer_synthesis.enabled is False

    @pytest.mark.asyncio
    async def test_refresh_keeps_last_known_good_overrides_when_db_unavailable(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from app.config.store import DynamicConfigUnavailableError

        manager = ConfigManager(make_env(), file_config=make_config_file(tmp_path))
        manager.apply_overrides({"logging.level": "DEBUG"})

        async def unavailable() -> dict[str, Any]:
            raise DynamicConfigUnavailableError("database unavailable")

        monkeypatch.setattr(manager, "load_overrides_from_db", unavailable)
        await manager.refresh()

        assert manager.file.logging.level == "DEBUG"
        assert manager.overrides == {"logging.level": "DEBUG"}

    @pytest.mark.asyncio
    async def test_refresh_clears_overrides_when_db_healthy_but_empty(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        manager = ConfigManager(make_env(), file_config=make_config_file(tmp_path))
        manager.apply_overrides({"logging.level": "DEBUG"})

        async def empty() -> dict[str, Any]:
            return {}

        monkeypatch.setattr(manager, "load_overrides_from_db", empty)
        await manager.refresh()

        assert manager.file.logging.level == "INFO"
        assert manager.overrides == {}


class TestMachineReadableFilesStayAscii:
    """回归测试：机器读取的配置文件必须保持纯 ASCII。

    实际踩过的坑：`alembic upgrade head` 在中文 Windows 上直接失败
    UnicodeDecodeError: 'gbk' codec can't decode byte 0x80。
    原因是 Alembic 用 encoding="locale" 读 alembic.ini（见 alembic/util/compat.py），
    而中文 Windows 的 locale 编码是 GBK —— 只要该文件里有 UTF-8 的中文注释，
    它在读到任何迁移脚本之前就崩了，且错误信息与"迁移有问题"完全不像。

    所以：中文说明写进 .py（Python 按 UTF-8 读），ini 保持 ASCII。
    """

    def _non_ascii_lines(self, path: Path) -> list[tuple[int, str]]:
        text = path.read_text(encoding="utf-8")
        bad = []
        for lineno, line in enumerate(text.splitlines(), start=1):
            try:
                line.encode("ascii")
            except UnicodeEncodeError:
                bad.append((lineno, line.strip()[:60]))
        return bad

    def test_alembic_ini_is_ascii_only(self):
        ini = Path(__file__).resolve().parents[1] / "alembic.ini"
        assert ini.exists()
        bad = self._non_ascii_lines(ini)
        assert bad == [], (
            "alembic.ini 含非 ASCII 字符，在非 UTF-8 locale（如中文 Windows 的 GBK）"
            f"下会导致 alembic 无法启动：{bad}"
        )

    def test_env_example_is_usable_after_copy(self):
        """`.env.example` 必须能被原样复制为 .env 并通过配置校验。

        模板里如果混入了占位符或非法值，用户 `cp` 之后会启动失败，
        而错误信息指向的是"配置非法"而不是"模板有问题"。
        """
        from app.config.settings import EnvSettings

        example = Path(__file__).resolve().parents[1] / ".env.example"
        assert example.exists()
        settings = EnvSettings(_env_file=example)
        settings.validate_for_env()  # 不应抛异常
