"""Current source qualification for new consumption of a historical binding."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from app.acquisition.source_store import SourceStore


def source_access(config: dict[str, Any]) -> tuple[bool, str | None]:
    path = config.get("source_manifest_file")
    sha256 = config.get("source_manifest_sha256")
    if not path or not sha256:
        return False, "source_deployment_unavailable"
    try:
        source = SourceStore(Path(path), sha256)
        if source.manifest.deployment_id != config.get("source_deployment_id"):
            return False, "source_deployment_changed"
        source.require_enabled()
    except (OSError, ValueError, sqlite3.Error):
        return False, "source_unavailable"
    return True, None
