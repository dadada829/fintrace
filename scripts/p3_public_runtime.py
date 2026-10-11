"""公开评测目标登记；显式选择版本，不接受任意目标或开发/私有库回落。"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy.engine import make_url


@dataclass(frozen=True)
class PublicRuntime:
    name: str
    target: tuple[str, int, str]
    revision: str
    writer: str
    reader: str
    private_directory: Path

    def describe(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "target": list(self.target),
            "revision": self.revision,
            "writer": self.writer,
            "reader": self.reader,
        }

    def validate(self, dsn: str, role: str) -> None:
        if role not in {"writer", "reader"}:
            raise ValueError("public_runtime_role_not_registered")
        url = make_url(dsn)
        expected = self.writer if role == "writer" else self.reader
        if (url.host, url.port, url.database) != self.target or url.username != expected:
            raise ValueError("public_runtime_target_or_role_forbidden")


REGISTRATIONS = {
    "legacy-v1": PublicRuntime(
        "legacy-v1",
        ("192.168.100.128", 15432, "fintrace_eval"),
        "20261005_1200_p3_blocks_anchor",
        "fintrace_eval_ingest",
        "fintrace_eval_readonly",
        Path("backend/var/p3-eval"),
    ),
    "public-v2-20261011": PublicRuntime(
        "public-v2-20261011",
        ("192.168.100.128", 15432, "fintrace_eval_20261011_v2"),
        "20261011_0200_p3_drop_dup_idx",
        "fintrace_eval_v2_ingest",
        "fintrace_eval_v2_readonly",
        Path("backend/var/p3-eval-v2"),
    ),
    "public-v3-sourcefix-20261011": PublicRuntime(
        "public-v3-sourcefix-20261011",
        ("192.168.100.128", 15432, "fintrace_eval_20261011_v3"),
        "20261011_0200_p3_drop_dup_idx",
        "fintrace_eval_v3_ingest",
        "fintrace_eval_v3_readonly",
        Path("backend/var/p3-eval-v3"),
    ),
    "public-v4-complete-source-20261011": PublicRuntime(
        "public-v4-complete-source-20261011",
        ("192.168.100.128", 15432, "fintrace_eval_20261011_v4"),
        "20261011_0200_p3_drop_dup_idx",
        "fintrace_eval_v4_ingest",
        "fintrace_eval_v4_readonly",
        Path("backend/var/p3-eval-v4"),
    ),
}


def registered(name: str) -> PublicRuntime:
    if name not in REGISTRATIONS:
        raise ValueError("public_runtime_version_not_registered")
    return REGISTRATIONS[name]


def rebuild_runtime(name: str) -> PublicRuntime:
    if name not in {
        "public-v2-20261011",
        "public-v3-sourcefix-20261011",
        "public-v4-complete-source-20261011",
    }:
        raise ValueError("public_rebuild_target_not_registered")
    return registered(name)


ACTIVE = registered(os.environ.get("FINTRACE_P3_PUBLIC_RUNTIME", "legacy-v1"))
