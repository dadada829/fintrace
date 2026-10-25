"""三案原件、候选、真实工程身份与专用库绑定；不补写候选字段。"""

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
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
OUT = BASE / "artifacts"
PRIVATE = ROOT / "backend/var/p5-r10-peer-admission-20261025"
STAGE = Path("D:/fintrace-engineering/p5-r10-peer-admission-20261025/execution")
PYTHON = Path("D:/fintrace-engineering/backend/.venv/Scripts/python.exe")
ENGINEERING_SID = "S-1-5-21-209110835-2573414607-402027490-1011"
CIKS = {"S": "1583708", "OKTA": "1660134", "CRWD": "1535527"}
METRICS = {"total_revenue", "cost_of_revenue", "gross_profit"}
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_new(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError(f"冻结文件不一致：{path.name}")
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
    value = json.loads((BASE / "source-spec.json").read_bytes())
    if (
        value["producer_commit"] != "e4439f3"
        or value["protected_overlap"] != 0
        or {c["source"]["ticker"]: c["source"]["entity_key"] for c in value["cases"]} != CIKS
        or len(value["cases"]) != 3
    ):
        raise ValueError("只接受固定三案与已核验生产版本")
    return value


def case_spec(ticker):
    if ticker not in CIKS:
        raise ValueError("案例不属于固定三案")
    return next(c for c in spec()["cases"] if c["source"]["ticker"] == ticker)


def original(ticker):
    source = case_spec(ticker)["source"]
    path = (ROOT / source["local_path"]).resolve(strict=True)
    if not path.is_relative_to((ROOT / "backend/var").resolve()):
        raise ValueError("原件路径越界")
    raw = path.read_bytes()
    if sha(raw) != source["sha256"] or len(raw) != source["bytes"]:
        raise ValueError("原件字节或摘要漂移")
    return raw


def plan():
    value = json.loads((BASE / "environment-plan.json").read_bytes())
    if not re.fullmatch(r"fintrace_p5_r10_peers_[0-9a-f]{16}", value["database"]):
        raise ValueError("目标不是本批新建专用库")
    token = value["database"].removeprefix("fintrace_p5_r10_peers_")
    if (
        value["writer_role"] != "p5_r10p_wr_" + token
        or value["reader_role"] != "p5_r10p_ro_" + token
        or value["engineering_sid"] != ENGINEERING_SID
        or Path(value["engineering_root"]) != STAGE
        or Path(value["engineering_python"]) != PYTHON
    ):
        raise ValueError("角色或执行环境不属于同一批次登记")
    return value


def verify_runtime():
    frozen = json.loads((BASE / "runtime-manifest.json").read_bytes())
    if str(ROOT) not in frozen["allowed_roots"] or dependencies() != frozen["dependencies"]:
        raise ValueError("代码根目录或运行依赖未登记")
    for relative, digest in frozen["files"].items():
        path = (ROOT / relative).resolve(strict=True)
        if not path.is_relative_to(ROOT) or sha(path.read_bytes()) != digest:
            raise ValueError(f"运行文件绑定变化：{relative}")
    for ticker in CIKS:
        original(ticker)
    return frozen


def actor():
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
    if identity["sid"] != plan()["engineering_sid"] or ROOT != STAGE:
        raise ValueError("写入须在独立目录并使用登记的真实 Windows 工程账户")
    return identity


def checked_url(kind):
    from dotenv import dotenv_values
    from sqlalchemy.engine import make_url

    if kind not in {"reader", "writer"}:
        raise ValueError("未知角色")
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
    connect, connect_ex = socket.socket.connect, socket.socket.connect_ex

    def allowed(address):
        if not isinstance(address, tuple) or address[:2] != (expected["host"], expected["port"]):
            raise ValueError("本批仅允许登记数据库网络，不允许模型或其他连接")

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


def candidate_record(fact, table):
    result = json.loads(encoded(asdict(fact)))
    result.update(
        missing=list(fact.missing()),
        pdf_pages=table.pages,
        raw_source_cell=table.grid[fact.source_cell[0]][fact.source_cell[1]]
        if fact.source_cell
        else None,
    )
    return result


def selected(parsed, raw, ticker):
    from app.facts.authority import candidate_order_key
    from app.facts.extractor import extract_facts

    case = case_spec(ticker)
    if sha(raw) != case["source"]["sha256"]:
        raise ValueError("候选不属于登记原件")
    facts, _ = extract_facts(parsed.tables, parsed.blocks)
    tables = {t.ordinal: t for t in parsed.tables}
    eligible = [
        f
        for f in facts
        if f.metric_code in METRICS
        and str(f.period_start) == "2025-02-01"
        and str(f.period_end) == "2026-01-31"
        and f.source_authority == "statement"
        and case["source"]["statement_page"] in tables[f.source_table_ordinal].pages
    ]
    observed = sorted(
        (candidate_record(f, tables[f.source_table_ordinal]) for f in eligible),
        key=lambda c: (c["source_table_ordinal"], c["source_cell"]),
    )
    expected = sorted(case["expected"], key=lambda c: (c["source_table_ordinal"], c["source_cell"]))
    if observed != expected or not all(f.is_complete() for f in eligible):
        raise ValueError("原生候选与冻结年度、源格或口径不唯一匹配")
    if len(eligible) != case["candidate_count"] or {f.metric_code for f in eligible} != METRICS:
        raise ValueError("主表候选分母不符")
    return sorted(eligible, key=candidate_order_key)


def primary_expected(ticker):
    # 使用 Committer 同一排序的已冻结来源坐标；同值重复不产生第四项事实。
    result = {}
    for candidate in sorted(
        case_spec(ticker)["expected"], key=lambda c: (c["source_table_ordinal"], c["source_cell"])
    ):
        result.setdefault(candidate["metric_code"], candidate)
    return result
