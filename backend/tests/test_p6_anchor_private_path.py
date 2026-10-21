"""显式隔离私钥位置；旧配置继续兼容，不把兼容模式当作权限隔离。"""

from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.config.manager import ConfigManager
from app.config.models import ConfigFile, GovernanceSection
from app.config.settings import EnvSettings
from app.gating import anchor
from app.gating.audit import load_public_key


def config(public, private=None, public_key=None):
    return ConfigManager(
        EnvSettings(_env_file=None),
        file_config=ConfigFile(
            governance=GovernanceSection(
                audit_anchor_dir=str(public),
                audit_private_key_file=str(private) if private is not None else None,
                audit_public_key_file=str(public_key) if public_key is not None else None,
            )
        ),
    )


def test_legacy_key_location_remains_compatible(tmp_path):
    assert anchor._key_path(config(tmp_path)) == tmp_path / anchor.PRIVATE_KEY_FILE


@pytest.mark.parametrize("relative", ["key.json", "nested/key.json", "nested/../key.json"])
def test_explicit_private_key_inside_public_tree_is_rejected(tmp_path, relative):
    with pytest.raises(anchor.AnchorError, match="公开锚点"):
        anchor._key_path(config(tmp_path, tmp_path / relative))


def test_private_key_cannot_overwrite_explicit_public_key(tmp_path):
    path = tmp_path / "private/key.json"
    with pytest.raises(anchor.AnchorError, match="可信公钥"):
        anchor._key_path(config(tmp_path / "public", path, path))


def test_empty_explicit_key_path_is_invalid():
    with pytest.raises(ValidationError):
        GovernanceSection(audit_private_key_file="")


def test_relative_private_key_uses_backend_base(tmp_path, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "BACKEND_DIR", tmp_path)
    assert (
        anchor._key_path(config(tmp_path / "public", "private/key.json"))
        == tmp_path / "private/key.json"
    )


def test_init_writes_key_only_in_private_directory_and_never_overwrites(tmp_path, monkeypatch):
    @contextmanager
    def connect():
        yield SimpleNamespace(execute=lambda *args: SimpleNamespace(first=lambda: ("a" * 64,)))

    monkeypatch.setattr(anchor, "_sync_engine", lambda cfg: SimpleNamespace(connect=connect))
    private = tmp_path / "private/key.json"
    public = tmp_path / "public"
    cfg = config(public, private)
    anchor.init_anchor(cfg)
    assert private.is_file()
    assert not (public / anchor.PRIVATE_KEY_FILE).exists()
    assert load_public_key(public / anchor.PUBLIC_KEY_FILE)
    key_before = private.read_bytes()
    with pytest.raises(anchor.AnchorError, match="已存在"):
        anchor.init_anchor(cfg)
    assert private.read_bytes() == key_before
