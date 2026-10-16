"""P4 runs 配置段（ADR-0034 D3 / OQ5 拍板值）与 worker 实例身份的单元测试。"""

from __future__ import annotations

import pytest

from app.config.loader import load_config_file
from app.runs.worker import worker_instance_id


def test_runs_section_defaults_match_oq5() -> None:
    from app.config.models import RunsSection

    runs = RunsSection()
    assert runs.lease_ttl_s == 60
    assert runs.heartbeat_interval_s == 20.0
    assert runs.suspect_after_missed_heartbeats == 2
    assert runs.max_attempts == 3


def test_backend_config_yaml_has_runs_section() -> None:
    from pathlib import Path

    config = load_config_file(Path(__file__).resolve().parents[1] / "config.yaml")
    assert config.runs.lease_ttl_s == 60
    assert config.runs.heartbeat_interval_s == 20.0
    assert config.runs.fake_provider_dir.endswith("p4-fake-provider")


def test_runs_section_rejects_unknown_keys() -> None:
    from pydantic import ValidationError

    from app.config.models import RunsSection

    with pytest.raises(ValidationError):
        RunsSection(lease_ttl_seconds=60)  # type: ignore[call-arg]


def test_runs_section_rejects_invalid_lease() -> None:
    from pydantic import ValidationError

    from app.config.models import RunsSection

    with pytest.raises(ValidationError):
        RunsSection(lease_ttl_s=1)  # ge=5：短于一次外调的 TTL 会误抢
    with pytest.raises(ValidationError):
        RunsSection(heartbeat_interval_s=0)


def test_worker_instance_id_is_process_unique() -> None:
    first = worker_instance_id()
    second = worker_instance_id()
    assert first != second  # 不能只用可复用的 PID
    assert first.count(":") == 2
