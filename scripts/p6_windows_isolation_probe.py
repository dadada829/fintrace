"""两个实际 Windows 身份的 P6 文件/签名隔离探针；仅操作随机自有测试目录。"""

from __future__ import annotations

import argparse
import asyncio
import base64
import csv
import ctypes
import hashlib
import importlib.metadata
import io
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
import traceback
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vendor"))
sys.path.insert(0, str(ROOT / "backend"))

from psycopg import sql
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.config.manager import ConfigManager
from app.config.models import ConfigFile, GovernanceSection
from app.config.settings import EnvSettings
from app.db.models import Base
from app.gating import anchor
from app.gating.audit import (
    AuditRow,
    load_anchor_receipt,
    load_public_key,
    load_trusted_genesis,
    verify_rows,
    write_json_atomic,
)
from app.gating.permissions import configure_audit_permissions
from app.gating.sql import AUDIT_DDL


def identity():
    command = str(Path(os.environ["SYSTEMROOT"]) / "System32/whoami.exe")
    user = next(
        csv.reader(
            io.StringIO(subprocess.check_output([command, "/user", "/fo", "csv", "/nh"], text=True))
        )
    )
    groups = subprocess.check_output([command, "/groups", "/fo", "csv", "/nh"], text=True)
    from ctypes import wintypes

    kernel, security = ctypes.WinDLL("kernel32"), ctypes.WinDLL("advapi32")
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    token = wintypes.HANDLE()
    security.OpenProcessToken.argtypes = (
        wintypes.HANDLE,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.HANDLE),
    )
    security.OpenProcessToken(kernel.GetCurrentProcess(), 8, ctypes.byref(token))
    size = wintypes.DWORD()
    security.GetTokenInformation.argtypes = (
        wintypes.HANDLE,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    )
    security.GetTokenInformation(token, 25, None, 0, ctypes.byref(size))
    buffer = ctypes.create_string_buffer(size.value)
    security.GetTokenInformation(token, 25, buffer, size, ctypes.byref(size))
    sid = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_void_p))[0]
    label = wintypes.LPWSTR()
    security.ConvertSidToStringSidW.argtypes = (ctypes.c_void_p, ctypes.POINTER(wintypes.LPWSTR))
    security.ConvertSidToStringSidW(sid, ctypes.byref(label))
    integrity = label.value
    kernel.LocalFree.argtypes = (ctypes.c_void_p,)
    kernel.LocalFree(ctypes.cast(label, ctypes.c_void_p))
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle(token)
    return {
        "name": user[0],
        "sid": user[1],
        "pid": os.getpid(),
        "administrator_group_present": "S-1-5-32-544" in groups,
        "integrity_sid": integrity,
    }


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def controlled_root(value):
    root = Path(value).resolve()
    if os.name != "nt" or not re.fullmatch(r"D:\\fintrace-p6-isolation-[0-9a-f]{32}", str(root)):
        raise ValueError("仅接受 D 盘随机 P6 测试目录")
    prep = read(root / "preparation.json")
    if Path(prep["root"]).resolve() != root:
        raise ValueError("准备记录与实际目录不符")
    return root, prep


def engine_for(url):
    return create_engine(url.replace("+asyncpg", "+psycopg"), hide_parameters=True)


def config(root, url):
    return ConfigManager(
        EnvSettings(_env_file=None, database_url=url),
        file_config=ConfigFile(
            governance=GovernanceSection(
                audit_anchor_dir=str(root / "public"),
                audit_private_key_file=str(root / "private/anchor_key.json"),
                audit_public_key_file=str(root / "public/public_key.json"),
            )
        ),
    )


def public_hashes(root):
    return {
        p.relative_to(root / "public").as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted((root / "public").rglob("*"))
        if p.is_file()
    }


def storage_payload():
    """仅资格验证文件权限和传输；不是 P5 publication 或财务签核。"""
    from app.runs.canonical import canonical_json

    return canonical_json(
        {"scope": "windows-storage-only-not-p5-publication", "text": "本地导出权限边界" * 5000}
    ).encode("utf-8")


def process_sid(pid):
    """查询实际 MCP 子进程令牌，不从父进程身份推定。"""
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    security = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.LocalFree.argtypes = (ctypes.c_void_p,)
    kernel.GetProcessTimes.argtypes = (
        wintypes.HANDLE,
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
    )
    security.OpenProcessToken.argtypes = (
        wintypes.HANDLE,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.HANDLE),
    )
    security.GetTokenInformation.argtypes = (
        wintypes.HANDLE,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    )
    security.ConvertSidToStringSidW.argtypes = (ctypes.c_void_p, ctypes.POINTER(wintypes.LPWSTR))
    process = kernel.OpenProcess(0x1000, False, pid)
    if not process:
        raise ctypes.WinError(ctypes.get_last_error())
    token = wintypes.HANDLE()
    try:
        if not security.OpenProcessToken(process, 8, ctypes.byref(token)):
            raise ctypes.WinError(ctypes.get_last_error())
        size = wintypes.DWORD()
        security.GetTokenInformation(token, 1, None, 0, ctypes.byref(size))
        if not size.value:
            raise ctypes.WinError(ctypes.get_last_error())
        buffer = ctypes.create_string_buffer(size.value)
        if not security.GetTokenInformation(token, 1, buffer, size, ctypes.byref(size)):
            raise ctypes.WinError(ctypes.get_last_error())
        sid = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_void_p))[0]
        label = wintypes.LPWSTR()
        if not security.ConvertSidToStringSidW(sid, ctypes.byref(label)):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            times = [wintypes.FILETIME() for _ in range(4)]
            if not kernel.GetProcessTimes(process, *(ctypes.byref(t) for t in times)):
                raise ctypes.WinError(ctypes.get_last_error())
            created = (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
            return {"pid": pid, "sid": label.value, "creation_time_100ns": created}
        finally:
            kernel.LocalFree(ctypes.cast(label, ctypes.c_void_p))
    finally:
        if token:
            kernel.CloseHandle(token)
        kernel.CloseHandle(process)


def storage_acl(path):
    # 路径只能来自本次受控根目录，单引号也不可能出现在随机目录中。
    kind = "Directory" if path.is_dir() else "File"
    command = (
        "$a=[IO." + kind + "]::GetAccessControl('" + str(path) + "');"
        "@{owner_sid=$a.GetOwner([Security.Principal.SecurityIdentifier]).Value;"
        "protected=$a.AreAccessRulesProtected;"
        "sddl=$a.GetSecurityDescriptorSddlForm("
        "[Security.AccessControl.AccessControlSections]::All)}|ConvertTo-Json -Compress"
    )
    return json.loads(
        subprocess.check_output(
            [
                str(
                    Path(os.environ["SYSTEMROOT"])
                    / "System32/WindowsPowerShell/v1.0/powershell.exe"
                ),
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                command,
            ],
            text=True,
        )
    )


async def report_storage_probe(root, prep, manifest):
    """实际应用身份初始化、MCP 写入、只读拒绝、WAL 与服务重启回读。"""
    import sqlite3

    from app.mcp.client import McpClientPool
    from app.mcp.report_store import ReportStore, initialize_store
    from app.mcp.report_types import (
        ReportExportIntent,
        ReportWire,
        build_report_registry,
        business_scope,
        digest,
        effect_key,
    )

    profile = manifest["report_export"]
    payload = storage_payload()
    payload_sha = hashlib.sha256(payload).hexdigest()
    if payload_sha != manifest["report_payload_sha256"]:
        raise ValueError("受控存储输入摘要不符")
    initialize_store(profile)
    intent = ReportExportIntent(
        source_run_id=str(uuid.uuid4()),
        artifact_id=str(uuid.uuid4()),
        report_sha256=payload_sha,
        bytes_sha256=payload_sha,
        signoff_id=str(uuid.uuid4()),
        signoff_version=1,
        target="exports/windows-storage.json",
    )
    wire = ReportWire(
        deployment_id=profile["deployment_id"],
        storage_id=profile["storage_id"],
        principal_id="windows-application",
        intent=intent,
        effect_key=effect_key(profile["deployment_id"], "windows-application", intent),
        business_sha256=digest(business_scope(intent)),
        body_base64=base64.b64encode(payload).decode("ascii"),
    )

    def pool():
        return McpClientPool(
            registry=build_report_registry(profile),
            command=[
                sys.executable,
                "-m",
                "app.mcp.report_server",
                "--manifest",
                json.dumps(profile),
            ],
            cwd=str(ROOT / "backend"),
            max_message_bytes=2_097_152,
            call_timeout_s=15,
        )

    database = Path(profile["database_file"])
    observer = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)
    observer.execute("SELECT count(*) FROM artifacts").fetchone()
    client = pool()
    ids = [str(uuid.uuid4()), str(uuid.uuid4())]
    fingerprints = [digest({"call_id": call_id}) for call_id in ids]
    outputs = []
    try:
        service = await client.ensure()
        if service._process is None:
            raise RuntimeError("没有独立 MCP 服务进程")
        child = process_sid(service._process.pid)
        if child["sid"] != prep["application_sid"] or child["pid"] == os.getpid():
            raise ValueError("MCP 实际令牌身份不符")
        for call_id, fingerprint in zip(ids, fingerprints, strict=True):
            result = await client.call_tool(
                "export_report",
                wire.model_dump(mode="json"),
                request_fingerprint=fingerprint,
                call_id=call_id,
            )
            if result.is_error:
                raise ValueError("实际存储 MCP 调用失败")
            outputs.append(result.structured["result"])
        if [p["outcome"] for p in outputs] != ["created", "reused"]:
            raise ValueError("实际创建/复用结果不符")
        if [p["call_id"] for p in outputs] != ids or outputs[1]["created_call_id"] != ids[0]:
            raise ValueError("复用未绑定当前调用")
        store = ReportStore(profile, readonly=True)
        if store.read(wire.effect_key, wire.principal_id, intent.report_id) != payload:
            raise ValueError("实际存储字节不一致")
        readonly_denied = False
        try:
            observer.execute("UPDATE manifest SET value=value WHERE identity='schema'")
        except sqlite3.OperationalError as exc:
            readonly_denied = (exc.sqlite_errorcode & 255) == sqlite3.SQLITE_READONLY
        if not readonly_denied:
            raise ValueError("只读连接获得写权限")
        files = [database, Path(str(database) + "-wal"), Path(str(database) + "-shm")]
        if not all(path.is_file() for path in files):
            raise ValueError("实际 WAL/SHM 未生成")
        counts = [
            observer.execute("SELECT count(*) FROM artifacts").fetchone()[0],
            observer.execute("SELECT count(*) FROM calls").fetchone()[0],
        ]
        if counts != [1, 2]:
            raise ValueError("持久效果或逐调用行数不符")
        evidence = {
            "schema": "p6-windows-report-storage-v1",
            "input_scope": "storage_only_not_p5",
            "mcp_process": child,
            "bytes": len(payload),
            "sha256": payload_sha,
            "call_ids": ids,
            "outcomes": [p["outcome"] for p in outputs],
            "artifact_rows": counts[0],
            "receipt_rows": counts[1],
            "read_only_write_denied": True,
            "read_only_error_code": sqlite3.SQLITE_READONLY,
            "journal_mode": observer.execute("PRAGMA journal_mode").fetchone()[0],
            "connection_probe_synchronous": observer.execute("PRAGMA synchronous").fetchone()[0],
            "directory_acl": storage_acl(root / "exports"),
            "file_acls": {path.name: storage_acl(path) for path in files},
            "stderr_body_absent": "本地导出权限边界" not in service.stderr_tail(),
        }
    finally:
        observer.close()
        await client.close()
    restarted = pool()
    try:
        service = await restarted.ensure()
        if service._process is None:
            raise RuntimeError("重启缺少 MCP 服务进程")
        evidence["restarted_process"] = process_sid(service._process.pid)
        response = await restarted.call_tool(
            "get_tool_receipt",
            {
                "deployment_id": profile["deployment_id"],
                "storage_id": profile["storage_id"],
                "call_id": ids[1],
                "request_fingerprint": fingerprints[1],
            },
            request_fingerprint=digest({"query": ids[1]}),
            call_id=str(uuid.uuid4()),
        )
        result = response.structured["result"]
        if response.is_error or result.get("found") is not True:
            raise ValueError("重启无法查询持久回执")
        if result["original_result"] != outputs[1]:
            raise ValueError("重启返回了其他调用的回执")
        evidence["restart_current_receipt_verified"] = True
    finally:
        await restarted.close()
    return evidence


def prepare(root, prep, candidate_sha256=None, candidate_nonce=None):
    if identity()["sid"] != prep["anchor_sid"]:
        raise ValueError("必须由准备记录中的锚定身份执行")
    if (root / "private/state.json").exists():
        raise ValueError("拒绝重复初始化")
    suffix = root.name.rsplit("-", 1)[-1]
    schema = "p6_os_" + suffix
    roles = {kind: f"p6_os_{kind}_{suffix}" for kind in ("owner", "application", "anchor")}
    admin_url = make_url(EnvSettings().database_url)
    admin = engine_for(admin_url.render_as_string(hide_password=False))
    created = []
    try:
        with admin.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
            connection.execute(text(f'SET LOCAL search_path TO "{schema}",public'))
            Base.metadata.create_all(connection, checkfirst=False)
            for statement in AUDIT_DDL:
                connection.execute(text(statement))
            connection.execute(text("SELECT ft_audit_genesis('governance')"))
            row = connection.execute(
                text("SELECT * FROM ft_audit_append('governance','os-anchor-initial')")
            ).one()
            connection.execute(
                text(
                    "INSERT INTO audit_anchor_jobs(chain_id,seq,head_hash,idempotency_key) "
                    "VALUES ('governance',:seq,:hash,'os-anchor-initial')"
                ),
                {"seq": row[0], "hash": row[1]},
            )
        urls = {}
        for kind, name in roles.items():
            password = secrets.token_urlsafe(32)
            with admin.begin() as connection:
                connection.exec_driver_sql(
                    sql.SQL(
                        "CREATE ROLE {} {} NOSUPERUSER NOCREATEDB NOCREATEROLE "
                        "NOREPLICATION NOBYPASSRLS PASSWORD {}"
                    )
                    .format(
                        sql.Identifier(name),
                        sql.SQL("NOLOGIN" if kind == "owner" else "LOGIN"),
                        sql.Literal(password),
                    )
                    .as_string()
                )
            created.append(name)
            urls[kind] = admin_url.set(
                username=name,
                password=password,
                query={"options": f"-c search_path={schema},public"},
            ).render_as_string(hide_password=False)
        with admin.begin() as connection:
            configure_audit_permissions(connection, schema=schema, **roles)
        state = {"schema": schema, "roles": roles, "urls": urls, "nonce": secrets.token_hex(24)}
        write_json_atomic(root / "private/state.json", state)
        write_json_atomic(root / "client.json", {"database_url": urls["application"]})
        cfg = config(root, urls["anchor"])
        anchor.init_anchor(cfg)
        result = anchor.publish_once(cfg)
        if result["anchored_seq"] != 1:
            raise RuntimeError("初始锚点序号不符")
        # 发布当前源代码，只拷贝 Python，不拷配置、数据、缓存或任何凭据。
        for source in (ROOT / "backend/app").rglob("*.py"):
            dest = root / "tooling/backend/app" / source.relative_to(ROOT / "backend/app")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
        dest = root / "tooling/scripts" / Path(__file__).name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(__file__, dest)
        sources = {
            p.relative_to(root / "tooling").as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted([*(root / "tooling/backend/app").rglob("*.py"), dest])
        }
        write_json_atomic(
            root / "manifest.json",
            {
                "schema": schema,
                "nonce": state["nonce"],
                "anchor_sid": prep["anchor_sid"],
                "application_sid": prep["application_sid"],
                "initial_public_hashes": public_hashes(root),
                "source_hashes": sources,
                "actual_isolation_verified": False,
                "candidate_sha256": candidate_sha256,
                "candidate_nonce": candidate_nonce,
                "report_export": {
                    "deployment_id": suffix,
                    "storage_id": secrets.token_hex(16),
                    "database_file": str(root / "exports/report.sqlite3"),
                    "max_storage_bytes": 2_097_152,
                    "max_receipt_rows": 8,
                    "call_timeout_s": 15.0,
                },
                "report_payload_sha256": hashlib.sha256(storage_payload()).hexdigest(),
            },
        )
        write_json_atomic(
            root / "anchor-initial.json",
            {
                "identity": identity(),
                "status": result["status"],
                "anchored_seq": 1,
                "database_login": roles["anchor"],
                "cost_cny": "0",
            },
        )
    except Exception:
        cleanup_objects(admin, schema, created)
        raise
    finally:
        admin.dispose()


def cleanup_objects(admin, schema, roles):
    with admin.begin() as connection:
        connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
    for name in reversed(list(roles)):
        with admin.begin() as connection:
            connection.execute(text(f'DROP OWNED BY "{name}"'))
            connection.execute(text(f'DROP ROLE "{name}"'))


def native_denial(path, access):
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = (
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    )
    create.restype = wintypes.HANDLE
    handle = create(str(path), access, 7, None, 3, 0x02000000, None)
    if handle != ctypes.c_void_p(-1).value:
        kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        kernel.CloseHandle(handle)
        raise RuntimeError("受限身份意外取得禁止的文件权限")
    code = ctypes.get_last_error()
    if code != 5:
        raise RuntimeError(f"应是拒绝访问 5，实际 Win32 错误 {code}")
    return {"path": str(path), "access": access, "winerror": code, "denied": True}


def verify_from_database(root, engine):
    with engine.connect() as connection:
        rows = (
            connection.execute(
                text(
                    "SELECT chain_id,seq,event_type,principal_id,"
                    "run_id::text,call_id::text,approval_id::text, "
                    "payload,payload::text AS payload_text,prev_hash,hash,canonicalization_version "
                    "FROM audit_logs WHERE chain_id='governance' ORDER BY seq"
                )
            )
            .mappings()
            .all()
        )
    parsed = [AuditRow(**dict(row)) for row in rows]
    return verify_rows(
        parsed,
        expected_chain_id="governance",
        expected_genesis_hash=load_trusted_genesis(root / "public", chain_id="governance"),
        anchor=load_anchor_receipt(root / "public"),
        public_key_b64=load_public_key(root / "public/public_key.json"),
    )


def child_probe(root, prep):
    actor = identity()
    if actor["sid"] != prep["application_sid"] or actor["administrator_group_present"]:
        raise ValueError("子进程必须保持普通应用身份")
    results = [
        native_denial(root / "private/anchor_key.json", 0x80000000),
        native_denial(root / "public/latest.json", 0x40000000),
    ]
    return {"identity": actor, "denials": results}


def application_probe(root, prep, timeout):
    actor = identity()
    if actor["sid"] != prep["application_sid"] or actor["administrator_group_present"]:
        raise ValueError("必须从预登记的普通应用账户运行")
    manifest = read(root / "manifest.json")
    for relative, digest in manifest["source_hashes"].items():
        source = (root / "tooling" / relative).resolve()
        if (
            not source.is_relative_to((root / "tooling").resolve())
            or hashlib.sha256(source.read_bytes()).hexdigest() != digest
        ):
            raise ValueError("受保护探针源码与准备清单不一致")
    if public_hashes(root) != manifest["initial_public_hashes"]:
        raise ValueError("探针开始前公开锚点已变化")
    cases = []
    # DELETE/DELETE_CHILD/WRITE_DAC 等权限即使不写数据，也须由内核拒绝授予句柄。
    for relative, access in (
        ("private/anchor_key.json", 0x80000000),
        ("private/anchor_key.json", 0x40000000),
        ("private/state.json", 0x80000000),
        ("private", 0x10000),
        ("private", 0x40000),
        ("public/latest.json", 0x40000000),
        ("public/latest.json", 0x10000),
        ("public/public_key.json", 0x40000000),
        ("public/genesis.json", 0x10000),
        ("public", 2),
        ("public", 64),
        ("public", 0x40000),
        ("tooling", 2),
        ("", 64),
        ("", 0x10000),
        ("", 0x40000),
    ):
        cases.append(native_denial(root / relative, access))
    cases.append(native_denial(root.parent, 64))
    cfg = config(root, read(root / "client.json")["database_url"])
    try:
        anchor.publish_once(cfg)
    except PermissionError as exc:
        if exc.winerror != 5:
            raise
        cases.append({"operation": "production_anchor_publish", "winerror": 5, "denied": True})
    else:
        raise RuntimeError("应用身份意外获得签名能力")
    child = json.loads(
        subprocess.check_output(
            [sys.executable, str(Path(__file__).resolve()), "child", "--root", str(root)], text=True
        )
    )
    storage_proof = asyncio.run(report_storage_probe(root, prep, manifest))
    engine = engine_for(cfg.env.database_url)
    try:
        initial = verify_from_database(root, engine)
        if initial.status != "complete":
            raise RuntimeError("应用身份无法验证初始真实数据库锚点")
        with engine.begin() as connection:
            login = connection.execute(text("SELECT current_user,session_user")).one()
            if (
                login[0] != login[1]
                or login[0] != f"p6_os_application_{root.name.rsplit('-', 1)[-1]}"
            ):
                raise ValueError("数据库登录身份不符")
            row = connection.execute(
                text("SELECT * FROM ft_audit_append('governance','os-application-proof')")
            ).one()
            connection.execute(
                text(
                    "INSERT INTO audit_anchor_jobs(chain_id,seq,head_hash,idempotency_key) "
                    "VALUES ('governance',:seq,:hash,'os-application-proof')"
                ),
                {"seq": row[0], "hash": row[1]},
            )
        if row[0] != 2 or public_hashes(root) != manifest["initial_public_hashes"]:
            raise RuntimeError("原锚点或新增审计序号不符")
        write_json_atomic(
            root / "inbox/application-before.json",
            {
                "identity": actor,
                "nonce": manifest["nonce"],
                "candidate_sha256": manifest.get("candidate_sha256"),
                "candidate_nonce": manifest.get("candidate_nonce"),
                "denials": cases,
                "child": child,
                "report_export": storage_proof,
                "initial_verification": initial.status,
                "appended_seq": 2,
                "database_login": login[0],
                "public_files_unchanged": True,
                "source_files_verified": len(manifest["source_hashes"]),
                "python": sys.version.split()[0],
                "dependencies": {
                    name: importlib.metadata.version(name)
                    for name in ("cryptography", "sqlalchemy", "psycopg", "pydantic")
                },
            },
        )
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            receipt = load_anchor_receipt(root / "public")
            if receipt and receipt.chain_seq == 2:
                final = verify_from_database(root, engine)
                if final.status != "complete":
                    raise RuntimeError("新锚点校验未完成")
                write_json_atomic(
                    root / "inbox/application-after.json",
                    {
                        "identity": actor,
                        "nonce": manifest["nonce"],
                        "candidate_sha256": manifest.get("candidate_sha256"),
                        "candidate_nonce": manifest.get("candidate_nonce"),
                        "final_verification": final.status,
                        "anchored_seq": 2,
                        "old_receipt_retained": (
                            root / "public/receipts/00000000000000000001.json"
                        ).is_file(),
                    },
                )
                return {"status": "passed", "denials": len(cases) + len(child["denials"])}
            time.sleep(0.5)
        raise TimeoutError("等待锚定者发布新链头超时")
    finally:
        engine.dispose()


def finish(root, prep):
    if identity()["sid"] != prep["anchor_sid"]:
        raise ValueError("必须由锚定身份发布")
    manifest = read(root / "manifest.json")
    proof = read(root / "inbox/application-before.json")
    if proof["identity"]["sid"] != prep["application_sid"] or proof["nonce"] != manifest["nonce"]:
        raise ValueError("应用回执身份或 nonce 不符")
    if public_hashes(root) != manifest["initial_public_hashes"]:
        raise ValueError("应用探针后公开文件被篡改")
    state = read(root / "private/state.json")
    result = anchor.publish_once(config(root, state["urls"]["anchor"]))
    if result["status"] != "signed" or result["anchored_seq"] != 2:
        raise RuntimeError("锚定者实际签名发布失败")
    write_json_atomic(
        root / "anchor-final.json",
        {
            "identity": identity(),
            "status": "signed",
            "anchored_seq": 2,
            "database_login": state["roles"]["anchor"],
        },
    )


def cleanup(root, prep):
    if identity()["sid"] != prep["anchor_sid"]:
        raise ValueError("只有锚定身份能清理随机数据库对象")
    state = read(root / "private/state.json")
    suffix = root.name.rsplit("-", 1)[-1]
    if (
        set(state["roles"]) != {"owner", "application", "anchor"}
        or state["schema"] != "p6_os_" + suffix
        or any(name != f"p6_os_{kind}_{suffix}" for kind, name in state["roles"].items())
    ):
        raise ValueError("清理目标越出本轮随机命名空间")
    admin = engine_for(EnvSettings().database_url)
    try:
        cleanup_objects(admin, state["schema"], state["roles"].values())
    finally:
        admin.dispose()
    write_json_atomic(
        root / "cleanup.json",
        {"schema_dropped": True, "roles_dropped": 3, "private_files_retained_under_acl": True},
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "application", "child", "finish", "cleanup"))
    parser.add_argument("--root", required=True)
    parser.add_argument("--timeout", type=float, default=300)
    parser.add_argument("--candidate-sha256")
    parser.add_argument("--candidate-nonce")
    args = parser.parse_args()
    if (args.candidate_sha256 or args.candidate_nonce) and (
        args.command != "prepare"
        or not all(
            re.fullmatch(r"[0-9a-f]{64}", value or "")
            for value in (args.candidate_sha256, args.candidate_nonce)
        )
    ):
        raise ValueError("候选绑定只允许 prepare 使用两个完整摘要")
    root, prep = controlled_root(args.root)
    if not 0 < args.timeout <= 600:
        raise ValueError("探针超时须为 0～600 秒内的有限值")
    if args.command == "application":
        result = application_probe(root, prep, args.timeout)
    elif args.command == "child":
        result = child_probe(root, prep)
    elif args.command == "prepare":
        prepare(root, prep, args.candidate_sha256, args.candidate_nonce)
        result = {"status": "prepare-completed"}
    else:
        {"prepare": prepare, "finish": finish, "cleanup": cleanup}[args.command](root, prep)
        result = {"status": args.command + "-completed"}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001 - CLI 失败只公开异常类别，避免临时凭据泄漏
        # SQL/配置异常可能携带临时凭据；只输出异常类别，不把密码写进终端/收据。
        locations = [
            frame.lineno
            for frame in traceback.extract_tb(exc.__traceback__)
            if Path(frame.filename).name == Path(__file__).name
        ]
        print(
            json.dumps(
                {
                    "status": "failed",
                    "error_type": type(exc).__name__,
                    "probe_line": locations[-1] if locations else None,
                }
            ),
            file=sys.stderr,
        )
        raise SystemExit(1) from None
