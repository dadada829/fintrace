"""已登记旧/新公开生产目标的逐字配置与跨库拒绝回归。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_prepare_public_rebuild import validate_admin
from scripts.p3_public_runtime import REGISTRATIONS, rebuild_runtime, registered


def test_registered_rebuild_descriptor_is_exact_and_default_preserves_legacy():
    assert registered("public-v2-20261011").describe() == {
        "name": "public-v2-20261011",
        "target": ["192.168.100.128", 15432, "fintrace_eval_20261011_v2"],
        "revision": "20261011_0200_p3_drop_dup_idx",
        "writer": "fintrace_eval_v2_ingest",
        "reader": "fintrace_eval_v2_readonly",
    }
    assert registered("legacy-v1").private_directory == Path("backend/var/p3-eval")
    assert registered("public-v2-20261011").private_directory == Path("backend/var/p3-eval-v2")


@pytest.mark.parametrize("name", ["", "development", "holdout", "public-v3"])
def test_unknown_runtime_never_falls_back(name):
    with pytest.raises(ValueError, match="version_not_registered"):
        registered(name)


@pytest.mark.parametrize("name", list(REGISTRATIONS))
@pytest.mark.parametrize("role", ["writer", "reader"])
def test_only_registered_database_and_exact_role_are_accepted(name, role):
    entry = registered(name)
    user = entry.writer if role == "writer" else entry.reader
    good = f"postgresql+asyncpg://{user}:fixture@192.168.100.128:15432/{entry.target[2]}"
    entry.validate(good, role)
    for bad in [
        good.replace(":15432/", ":5432/"),
        good.replace(entry.target[2], "fintrace_holdout"),
        good.replace(entry.target[2], "postgres"),
        good.replace(user + ":", "fintrace_eval:"),
    ]:
        with pytest.raises(ValueError, match="target_or_role_forbidden"):
            entry.validate(bad, role)
    other = registered("legacy-v1" if name != "legacy-v1" else "public-v2-20261011")
    with pytest.raises(ValueError, match="target_or_role_forbidden"):
        entry.validate(good.replace(entry.target[2], other.target[2]), role)


def test_admin_can_migrate_only_registered_new_database():
    legacy = "postgresql+psycopg://fintrace_eval:fixture@192.168.100.128:15432/fintrace_eval"
    new = legacy.rsplit("/", 1)[0] + "/fintrace_eval_20261011_v2"
    validate_admin(legacy, new=False)
    validate_admin(new, new=True)
    with pytest.raises(ValueError, match="target_not_registered"):
        validate_admin(legacy, new=True)
    with pytest.raises(ValueError, match="target_not_registered"):
        validate_admin(new.replace(":15432/", ":5432/"), new=True)
    with pytest.raises(ValueError, match="role_not_registered"):
        validate_admin(new.replace("fintrace_eval:", "postgres:"), new=True)


def test_sourcefix_database_is_distinct_and_never_migrates_v2():
    target = rebuild_runtime("public-v3-sourcefix-20261011")
    assert target.target == ("192.168.100.128", 15432, "fintrace_eval_20261011_v3")
    assert target.writer == "fintrace_eval_v3_ingest"
    assert target.reader == "fintrace_eval_v3_readonly"
    assert target.private_directory == Path("backend/var/p3-eval-v3")
    prefix = "postgresql+psycopg://fintrace_eval:fixture@192.168.100.128:15432/"
    validate_admin(prefix + target.target[2], new=True, runtime=target)
    for name in ("fintrace_eval", "fintrace_eval_20261011_v2", "postgres", "fintrace_holdout"):
        with pytest.raises(ValueError, match="target_not_registered"):
            validate_admin(prefix + name, new=True, runtime=target)
    with pytest.raises(ValueError, match="target_not_registered"):
        rebuild_runtime("legacy-v1")
