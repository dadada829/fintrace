"""本批原件、代码、目标库和原生候选的共同绑定；不生成或修补事实。"""

from __future__ import annotations

import csv
import hashlib
import importlib.metadata
import json
import platform
import re
import socket
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
OUT = BASE / "artifacts"
PRIVATE = ROOT / "backend/var/p5-r10-admission-20261025"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_new(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError(f"已存在的冻结文件不一致：{path.name}")
    else:
        with path.open("xb") as stream:
            stream.write(raw)


def dependencies():
    return {
        "python": platform.python_version(),
        "packages": {
            name: importlib.metadata.version(name)
            for name in ("PyMuPDF", "SQLAlchemy", "asyncpg", "psycopg", "pydantic", "alembic")
        },
    }


def spec():
    result = json.loads((BASE / "source-spec.json").read_bytes())
    if result["source"]["entity_key"] != "1943896" or result["protected_overlap"] != 0:
        raise ValueError("只接受本批已排除保护主体的 Rubrik 原件")
    return result


def original():
    source = spec()["source"]
    path = (ROOT / source["local_path"]).resolve(strict=True)
    if not path.is_relative_to((ROOT / "backend/var").resolve()):
        raise ValueError("原件路径越界")
    raw = path.read_bytes()
    if sha(raw) != source["sha256"] or len(raw) != source["bytes"]:
        raise ValueError("原件字节不符")
    return raw


def plan():
    value = json.loads((BASE / "environment-plan.json").read_bytes())
    if not re.fullmatch(r"fintrace_p5_r10_[0-9a-f]{16}", value["database"]):
        raise ValueError("目标不是本批新建专用库")
    token = value["database"].removeprefix("fintrace_p5_r10_")
    if value["writer_role"] != "p5_r10_wr_" + token or value["reader_role"] != "p5_r10_ro_" + token:
        raise ValueError("角色不属于同一专用库登记")
    return value


def verify_runtime():
    frozen = json.loads((BASE / "runtime-manifest.json").read_bytes())
    if str(ROOT) not in frozen["allowed_roots"]:
        raise ValueError("未登记的代码根目录")
    for relative, digest in frozen["files"].items():
        path = (ROOT / relative).resolve(strict=True)
        if not path.is_relative_to(ROOT) or sha(path.read_bytes()) != digest:
            raise ValueError(f"运行绑定变化：{relative}")
    if dependencies() != frozen["dependencies"]:
        raise ValueError("执行依赖版本与工程预备不符")
    original()
    return frozen


def actor():
    # 固定系统命令，仅取进程令牌身份，不涉及密码或其他终端内容。
    row = next(
        csv.reader(
            subprocess.check_output(
                ["C:/Windows/System32/whoami.exe", "/user", "/fo", "csv", "/nh"], text=True
            ).splitlines()
        )
    )
    return {"name": row[0], "sid": row[1]}


def engineering_actor():
    identity = actor()
    if identity["sid"] != plan()["engineering_sid"]:
        raise ValueError("写入须由登记的真实 Windows 工程账户执行")
    if str(ROOT) != plan()["engineering_root"]:
        raise ValueError("写入须在独立工程目录执行")
    return identity


def checked_url(kind):
    from dotenv import dotenv_values
    from sqlalchemy.engine import make_url

    url = make_url(dotenv_values(PRIVATE / f"{kind}.env")["DATABASE_URL"])
    expected = plan()
    if (url.host, url.port, url.database, url.username) != (
        expected["host"],
        expected["port"],
        expected["database"],
        expected[f"{kind}_role"],
    ):
        raise ValueError("连接不属于本批专用库和登记角色")
    return url.set(drivername="postgresql+asyncpg")


@contextmanager
def database_network_only():
    expected = plan()
    connect = socket.socket.connect
    connect_ex = socket.socket.connect_ex

    def allowed(address):
        if not isinstance(address, tuple) or address[:2] != (expected["host"], expected["port"]):
            raise ValueError("本批仅允许连接登记的数据库，不允许模型或其他网络")

    def guarded(sock, address):
        allowed(address)
        return connect(sock, address)

    def guarded_ex(sock, address):
        allowed(address)
        return connect_ex(sock, address)

    with (
        patch.object(socket.socket, "connect", guarded),
        patch.object(socket.socket, "connect_ex", guarded_ex),
    ):
        yield


def selected(parsed, raw):
    from app.facts.extractor import extract_facts

    if sha(raw) != spec()["source"]["sha256"]:
        raise ValueError("候选不属于登记原件")
    facts, _ = extract_facts(parsed.tables, parsed.blocks)
    result = []
    for expected in spec()["expected"]:
        matches = []
        for fact in facts:
            table = next(t for t in parsed.tables if t.ordinal == fact.source_table_ordinal)
            actual = {
                "metric": fact.metric_code,
                "value": str(fact.value),
                "scale": fact.scale,
                "currency": fact.currency,
                "authority": fact.source_authority,
                "precision": fact.period_precision,
                "scope": fact.scope,
                "table_ordinal": fact.source_table_ordinal,
                "source_cell": list(fact.source_cell) if fact.source_cell else None,
                "source_pages": table.pages,
                "unit": fact.unit,
                "missing_fields": list(fact.missing()),
            }
            if (
                actual == expected
                and str(fact.period_start) == "2025-02-01"
                and str(fact.period_end) == "2026-01-31"
            ):
                matches.append(fact)
        if len(matches) != 1:
            raise ValueError("原生候选与已核验源格/口径不唯一匹配")
        result.append(matches[0])
    if len(result) != 6 or sum(f.source_authority == "statement" for f in result) != 3:
        raise ValueError("本批只接受三项主表与三项同值 MD&A 候选")
    # 故意先给低等级候选，真实 Committer 仍须独立选择更高等级主表。
    return sorted(result, key=lambda f: f.source_authority == "statement")
