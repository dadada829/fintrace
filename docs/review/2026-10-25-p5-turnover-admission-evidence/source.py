"""固定周转三主体原件、候选、真实工程身份与专用库绑定；不补写候选字段。"""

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
PRIVATE = ROOT / "backend/var/p5-turnover-admission-20261025"
STAGE = Path("D:/fintrace-engineering/p5-turnover-admission-20261025/execution")
PYTHON = Path("D:/fintrace-engineering/backend/.venv/Scripts/python.exe")
ENGINEERING_SID = "S-1-5-21-209110835-2573414607-402027490-1011"
CIKS = {"MSFT": "789019", "ORCL": "1341439", "WMT": "104169"}
METRICS = {"total_revenue", "cost_of_revenue", "inventories", "accounts_receivable_net"}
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
        value["producer_commit"] != "4ec61ac"
        or value["protected_overlap"] != 0
        or {c["ticker"]: c["cik"] for c in value["cases"]} != CIKS
        or len(value["cases"]) != 3
        or len(value["documents"]) != 10
    ):
        raise ValueError("只接受固定固定周转三主体与已核验生产版本")
    return value


def case_spec(ticker):
    if ticker not in CIKS:
        raise ValueError("案例不属于固定固定周转三主体")
    return next(c for c in spec()["cases"] if c["ticker"] == ticker)


def document_spec(source_id):
    matches = [d for d in spec()["documents"] if d["source"]["source_id"] == source_id]
    if len(matches) != 1:
        raise ValueError("原件不属于固定十文件")
    return matches[0]


def original(source_id):
    source = document_spec(source_id)["source"]
    path = (ROOT / source["local_path"]).resolve(strict=True)
    if not path.is_relative_to((ROOT / "backend/var").resolve()):
        raise ValueError("原件路径越界")
    raw = path.read_bytes()
    if sha(raw) != source["sha256"] or len(raw) != source["bytes"]:
        raise ValueError("原件字节或摘要漂移")
    return raw


def plan():
    value = json.loads((BASE / "environment-plan.json").read_bytes())
    if not re.fullmatch(r"fintrace_p5_turnover_[0-9a-f]{16}", value["database"]):
        raise ValueError("目标不是本批新建专用库")
    token = value["database"].removeprefix("fintrace_p5_turnover_")
    if (
        value["writer_role"] != "p5_turn_wr_" + token
        or value["reader_role"] != "p5_turn_ro_" + token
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
    for document in spec()["documents"]:
        original(document["source"]["source_id"])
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


def candidate_record(fact):
    return json.loads(encoded(asdict(fact)))


def selected(parsed, raw, source_id):
    from app.facts.authority import candidate_order_key
    from app.facts.extractor import extract_facts

    document = document_spec(source_id)
    if sha(raw) != document["source"]["sha256"]:
        raise ValueError("原件绑定不符")
    facts, _ = extract_facts(parsed.tables, parsed.blocks)
    coordinates = {
        (c["source_table_ordinal"], tuple(c["source_cell"])) for c in document["expected"]
    }
    eligible = [
        f
        for f in facts
        if (f.source_table_ordinal, tuple(f.source_cell or ())) in coordinates
        and f.metric_code in METRICS
    ]
    observed = sorted(
        (candidate_record(f) for f in eligible),
        key=lambda c: (c["source_table_ordinal"], c["source_cell"]),
    )
    expected = sorted(
        document["expected"], key=lambda c: (c["source_table_ordinal"], c["source_cell"])
    )
    if observed != expected or not all(f.is_complete() for f in eligible):
        raise ValueError("固定源格的完整原生候选不符")
    return sorted(eligible, key=candidate_order_key)


def primary_expected(ticker):
    return {
        (c["candidate"]["metric_code"], c["candidate"]["period_end"]): c
        for c in case_spec(ticker)["expected"]
    }
