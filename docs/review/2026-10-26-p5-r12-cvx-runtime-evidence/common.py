"""Chevron R12 单案的代码、身份、来源及独立业务库边界。"""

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
PRIVATE = ROOT / "backend/var/p5-r12-cvx-runtime-20261026"
STAGE = Path("D:/fintrace-engineering/p5-r12-runtime-20261026/execution")
PYTHON = Path("D:/fintrace-engineering/backend/.venv/Scripts/python.exe")
ENGINEERING_SID = "S-1-5-21-209110835-2573414607-402027490-1011"
OWNER_SID = "S-1-5-21-209110835-2573414607-402027490-1003"
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n").encode()


def save(path, value):
    raw = encoded(value)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError(f"冻结结果变化：{path.name}")
    else:
        with path.open("xb") as stream:
            stream.write(raw)


def actor():
    row = next(
        csv.reader(
            subprocess.check_output(
                ["C:/Windows/System32/whoami.exe", "/user", "/fo", "csv", "/nh"], text=True
            ).splitlines()
        )
    )
    return {"name": row[0], "sid": row[1]}


def plan():
    value = load(BASE / "environment-plan.json")
    if not re.fullmatch(r"fintrace_p5_r12_run_[0-9a-f]{16}", value["database"]):
        raise ValueError("不是本批独立业务库")
    suffix = value["database"][-16:]
    if (value["host"], value["port"], value["writer_role"], value["reader_role"]) != (
        "192.168.100.128",
        5432,
        "p5_r12_wr_" + suffix,
        "p5_r12_ro_" + suffix,
    ):
        raise ValueError("专用库主机及角色绑定不符")
    return value


def url(kind):
    from dotenv import dotenv_values
    from sqlalchemy.engine import make_url

    if kind not in {"source", "writer", "reader"}:
        raise ValueError("未知连接用途")
    result = make_url(dotenv_values(PRIVATE / f"{kind}.env")["DATABASE_URL"])
    expected = plan()
    database, role = (
        ("fintrace_p5_r09_cvx_c3a9a1371a774af5", "p5_r09c_ro_c3a9a1371a774af5")
        if kind == "source"
        else (expected["database"], expected[f"{kind}_role"])
    )
    if (result.host, result.port, result.database, result.username) != (
        expected["host"],
        expected["port"],
        database,
        role,
    ):
        raise ValueError("连接不属于指定用途和角色")
    return result.set(drivername="postgresql+asyncpg")


def verify_package():
    if ROOT != STAGE:
        raise ValueError("真实执行仅允许固定工程目录")
    manifest = load(BASE / "runtime-manifest.json")
    if manifest["dependencies"] != {
        "python": platform.python_version(),
        "packages": {
            name: importlib.metadata.version(name) for name in ("SQLAlchemy", "asyncpg", "pydantic")
        },
    }:
        raise ValueError("冻结运行依赖不符")
    for relative, digest in manifest["files"].items():
        path = (ROOT / relative).resolve(strict=True)
        if not path.is_relative_to(ROOT) or sha(path.read_bytes()) != digest:
            raise ValueError(f"运行包文件变化：{relative}")
    return manifest


@contextmanager
def database_network_only():
    original, original_ex = socket.socket.connect, socket.socket.connect_ex

    def check(address):
        if not isinstance(address, tuple) or address[:2] != ("192.168.100.128", 5432):
            raise ValueError("仅允许指定数据库网络；禁止模型和其他外部请求")

    def connect(sock, address):
        check(address)
        return original(sock, address)

    def connect_ex(sock, address):
        check(address)
        return original_ex(sock, address)

    with (
        patch.object(socket.socket, "connect", connect),
        patch.object(socket.socket, "connect_ex", connect_ex),
    ):
        yield
