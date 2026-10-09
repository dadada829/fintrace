"""Task 4 私有访问契约：SQLite 持久化先于访问；分账、不可覆盖、失败不重置。"""

from __future__ import annotations

import importlib
import json
import os
import sqlite3
import stat
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import Field, model_validator

from scripts.p3_gold_contract import Digest, StrictModel, Text, canonical_sha256, read_json

EventKind = Literal[
    "preparation_access",
    "inputs_sealed",
    "candidate_consumed",
    "outputs_sealed",
    "scoring_access",
    "failed",
]


class Boundary(StrictModel):
    schema_version: Literal["p3-private-boundary-v1"]
    owner_uid: Literal[0]
    runner_uid: int = Field(gt=0)
    scorer_uid: int = Field(gt=0)
    engineer_uids: list[int] = Field(min_length=1)
    privileged_engineering_access_absent_record_sha256: Digest

    @model_validator(mode="after")
    def separate_principals(self) -> Boundary:
        roles = [self.owner_uid, self.runner_uid, self.scorer_uid, *self.engineer_uids]
        if any(uid <= 0 for uid in self.engineer_uids) or len(set(roles)) != len(roles):
            raise ValueError("工程/独立准备/候选/评分身份不能重合，工程不能有 root 身份")
        return self


def require_owner(root: Path, boundary: Boundary) -> Path:
    if os.name != "posix" or not hasattr(os, "geteuid"):
        raise PermissionError("正式私有入口只支持登记的 POSIX 独立负责人环境")
    if os.geteuid() != boundary.owner_uid:
        raise PermissionError("命令行角色声明不能替代独立负责人 OS 身份")
    if not root.is_absolute() or root == Path("/"):
        raise PermissionError("私有根目录必须为明确的专用绝对目录")
    for path in (root, *root.parents):
        if path.is_symlink():
            raise PermissionError("私有路径不得经过符号链接")
    if not root.is_dir():
        raise PermissionError("私有根目录须由负责人预先建立为 700")
    info = root.stat()
    if info.st_uid != 0 or stat.S_IMODE(info.st_mode) not in (0o700, 0o711):
        raise PermissionError("私有根目录拥有者/权限不符")
    # 外部 sudo/Docker/宿主机控制还须独立证明；不能仅凭这项本地检查发布隔离结论。
    lookup = importlib.import_module("pwd").getpwuid

    for uid in (boundary.runner_uid, boundary.scorer_uid, *boundary.engineer_uids):
        lookup(uid)
    return root.resolve()


def private_path(root: Path, name: str) -> Path:
    path = root / name
    if any(
        p.is_symlink() for p in (path, *path.parents) if p.is_relative_to(root)
    ) or not path.resolve().is_relative_to(root.resolve()):
        raise PermissionError("私有 artifact 逃出登记根目录")
    return path


class AccessEvent(StrictModel):
    batch_id: Text
    snapshot_sha256: Digest
    holdout_report_keys: list[Digest] = Field(min_length=1)
    kind: EventKind
    actor: Literal["preparer", "broker", "scorer"]
    artifact_sha256: Digest | None
    run_binding_sha256: Digest | None
    failure_code: (
        Literal["preparation_failed", "candidate_failed", "scoring_failed", "evaluation_invalid"]
        | None
    )

    @model_validator(mode="after")
    def stage_fields(self) -> AccessEvent:
        if self.holdout_report_keys != sorted(set(self.holdout_report_keys)):
            raise ValueError("消费范围须为排序且去重的稳定报告身份")
        expected = (
            "preparer"
            if self.kind in ("preparation_access", "inputs_sealed")
            else "scorer"
            if self.kind == "scoring_access"
            else "broker"
        )
        if self.actor != expected:
            raise ValueError("独立准备、候选消费、评分事件必须分账")
        if (self.kind == "failed") != (self.failure_code is not None):
            raise ValueError("失败原因必须明确且不携带正文/错误详情")
        if (
            self.kind in ("candidate_consumed", "outputs_sealed", "scoring_access")
            and self.run_binding_sha256 is None
        ):
            raise ValueError("正式访问必须绑定冻结候选矩阵/程序/私有输入与 guard")
        if self.kind in ("inputs_sealed", "outputs_sealed") and self.artifact_sha256 is None:
            raise ValueError("封存事件必须有 artifact hash")
        return self


class AccessLedger:
    """不保存题目/标签/正文；只保存哈希链与事件，SQLite FULL 提交即访问准入点。"""

    def __init__(self, path: Path) -> None:
        self.path = path

    def create(self, purpose: Literal["pilot", "formal"]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.close(descriptor)
        with self._connect() as conn:
            conn.executescript("""
                CREATE TABLE metadata (purpose TEXT NOT NULL);
                CREATE TABLE events (sequence INTEGER PRIMARY KEY, payload TEXT NOT NULL,
                                     previous_sha256 TEXT NOT NULL, event_sha256 TEXT NOT NULL);
                CREATE TRIGGER no_event_update BEFORE UPDATE ON events BEGIN
                    SELECT RAISE(ABORT, 'append_only'); END;
                CREATE TRIGGER no_event_delete BEFORE DELETE ON events BEGIN
                    SELECT RAISE(ABORT, 'append_only'); END;
                CREATE TRIGGER no_metadata_update BEFORE UPDATE ON metadata BEGIN
                    SELECT RAISE(ABORT, 'immutable_purpose'); END;
                CREATE TRIGGER no_metadata_delete BEFORE DELETE ON metadata BEGIN
                    SELECT RAISE(ABORT, 'immutable_purpose'); END;
            """)
            conn.execute("INSERT INTO metadata VALUES (?)", (purpose,))

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        if not self.path.is_file() or self.path.is_symlink():
            raise ValueError("消费账本不存在或为链接；不自动创建/重置")
        conn = sqlite3.connect(self.path.resolve().as_uri() + "?mode=rw", uri=True, timeout=20)
        conn.execute("PRAGMA synchronous=FULL")
        try:
            with conn:
                yield conn
        finally:
            conn.close()  # sqlite3 的 with 只提交/回滚，不关闭；Windows 会持续锁住账本。

    @staticmethod
    def _verified(conn: sqlite3.Connection) -> list[AccessEvent]:
        previous = "0" * 64
        events: list[AccessEvent] = []
        metadata = conn.execute("SELECT purpose FROM metadata").fetchall()
        if len(metadata) != 1 or metadata[0][0] not in ("pilot", "formal"):
            raise ValueError("账本身份损坏")
        for sequence, payload, prior, digest in conn.execute(
            "SELECT * FROM events ORDER BY sequence"
        ):
            value = read_json(payload.encode())
            if (
                sequence != len(events) + 1
                or prior != previous
                or digest
                != canonical_sha256(
                    {
                        "sequence": sequence,
                        "purpose": metadata[0][0],
                        "previous": prior,
                        "event": value,
                    }
                )
            ):
                raise ValueError("消费哈希链损坏，不能恢复为未见")
            event = AccessEvent.model_validate(value)
            AccessLedger._check_transition(events, event)
            events.append(event)
            previous = digest
        return events

    @staticmethod
    def _check_transition(events: list[AccessEvent], event: AccessEvent) -> None:
        prior = [item for item in events if item.batch_id == event.batch_id]
        if prior and any(item.snapshot_sha256 != event.snapshot_sha256 for item in prior):
            raise ValueError("同批次不能换输入快照或重试配置")
        if prior and any(item.holdout_report_keys != event.holdout_report_keys for item in prior):
            raise ValueError("同批次不能换报告范围")
        if event.kind == "candidate_consumed" and any(
            item.kind == "candidate_consumed"
            and set(item.holdout_report_keys) & set(event.holdout_report_keys)
            for item in events
        ):
            raise ValueError("报告已经消费，换 batch ID/配置/快照也不能恢复未见")
        if prior and prior[-1].kind == "failed":
            raise ValueError("失败批次保持消费/失效状态，禁止恢复或重试")
        kinds = [item.kind for item in prior]
        predecessor = {
            "preparation_access": None,
            "inputs_sealed": "preparation_access",
            "candidate_consumed": "inputs_sealed",
            "outputs_sealed": "candidate_consumed",
            "scoring_access": "outputs_sealed",
        }
        if event.kind == "failed":
            if not prior:
                raise ValueError("不存在的批次不能改状态")
        elif event.kind in kinds or (kinds[-1] if kinds else None) != predecessor[event.kind]:
            raise ValueError("访问顺序不符或同批次已访问；不能重置消费")
        bindings = {item.run_binding_sha256 for item in prior if item.run_binding_sha256}
        if (
            event.run_binding_sha256 is not None
            and bindings
            and event.run_binding_sha256 not in bindings
        ):
            raise ValueError("候选/输出/评分不属于同一次冻结运行")

    def append(self, event: AccessEvent) -> str:
        event = AccessEvent.model_validate(event.model_dump(mode="json"))
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            events = self._verified(conn)
            self._check_transition(events, event)
            head = conn.execute(
                "SELECT event_sha256 FROM events ORDER BY sequence DESC LIMIT 1"
            ).fetchone()
            previous = head[0] if head else "0" * 64
            sequence = len(events) + 1
            purpose = conn.execute("SELECT purpose FROM metadata").fetchone()[0]
            value = event.model_dump(mode="json")
            digest = canonical_sha256(
                {"sequence": sequence, "purpose": purpose, "previous": previous, "event": value}
            )
            conn.execute(
                "INSERT INTO events VALUES (?,?,?,?)",
                (sequence, json.dumps(value, ensure_ascii=False, sort_keys=True), previous, digest),
            )
            conn.commit()  # 在调用方读输入/交付权限之前完成；失败就没有准入。
        return digest

    def receipt(self, expected_head: str | None = None) -> dict:
        with self._connect() as conn:
            conn.execute("BEGIN")
            events = self._verified(conn)
            head = conn.execute(
                "SELECT event_sha256 FROM events ORDER BY sequence DESC LIMIT 1"
            ).fetchone()
            digest = head[0] if head else "0" * 64
            history = {row[0] for row in conn.execute("SELECT event_sha256 FROM events")}
            history.add("0" * 64)
            if expected_head is not None and expected_head not in history:
                raise ValueError("账本头与外部封存收据不符，禁止删尾/回滚")
            purpose = conn.execute("SELECT purpose FROM metadata").fetchone()[0]
        return {
            "schema_version": "p3-access-receipt-v1",
            "purpose": purpose,
            "events": len(events),
            "preparatory_accesses": sum(e.kind == "preparation_access" for e in events),
            "candidate_consumptions": sum(e.kind == "candidate_consumed" for e in events),
            "scoring_accesses": sum(e.kind == "scoring_access" for e in events),
            "failed_batches": len({e.batch_id for e in events if e.kind == "failed"}),
            "head_sha256": digest,
            "formal_acceptance": False,
        }

    def sealed_output_sha256(self, batch_id: str) -> str:
        with self._connect() as conn:
            conn.execute("BEGIN")
            events = self._verified(conn)
        found = [e for e in events if e.batch_id == batch_id and e.kind == "outputs_sealed"]
        if len(found) != 1 or found[0].artifact_sha256 is None:
            raise ValueError("评分前须有同批次唯一的输出封存事件")
        return found[0].artifact_sha256
