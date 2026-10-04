"""P2 文档消费登记：历史基线不可重置，解析前原子登记，失败也不退还保留集。"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from scripts.p2_gold_contract import (
    Digest,
    GoldDocument,
    GoldManifest,
    StrictModel,
    Text,
    timestamp,
)

ROOT = Path(__file__).resolve().parents[1]
BASELINE = "docs/evaluation/p2-consumption-baseline-v1.json"
LEDGER = "docs/evaluation/p2-consumption-v1.json"
# 首次消费证明封存后固定；修改这项等同修订评测契约，须经过代码审查。
BASELINE_SHA256 = "a75f97579fb2c0e8f1e304af8efa70dd15c13b1e080700faba0f4a53d3c05205"
Mode = Literal["acceptance", "regression"]


def canonical(value: dict) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode()


def sha(value: dict) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def entity_key(market: str, value: str) -> str:
    if market == "SEC":
        if not value.isdigit():
            raise ValueError("消费身份 CIK 非数字")
        return str(int(value))
    value = re.sub(r"^(?:sh|sz|bj)", "", value.lower())
    if not re.fullmatch(r"\d{6}", value):
        raise ValueError("消费身份证券代码须为六位数字")
    return value


class Report(StrictModel):
    document_id: Text
    market: Literal["SEC", "A_SHARE"]
    entity_key: Text
    report_year: int = Field(ge=1990, le=2100)
    report_type: Literal["annual"]
    sha256: Digest

    @model_validator(mode="after")
    def normalized(self) -> Report:
        if self.entity_key != entity_key(self.market, self.entity_key):
            raise ValueError("消费身份须使用规范化主体")
        return self

    @property
    def identity(self) -> tuple[str, str, int, str]:
        # 文件名、格式、document_id、字节变化都不能把同一报告洗成未见。
        return self.market, self.entity_key, self.report_year, self.report_type

    @classmethod
    def from_document(cls, doc: GoldDocument) -> Report:
        return cls(
            document_id=doc.document_id,
            market=doc.market,
            entity_key=entity_key(doc.market, doc.entity_key),
            report_year=doc.report_year,
            report_type=doc.report_type,
            sha256=doc.artifact.sha256,
        )


class HistoricalReport(StrictModel):
    report: Report
    first_consumed_at: str | None
    evidence: Text

    @model_validator(mode="after")
    def dated(self) -> HistoricalReport:
        if self.first_consumed_at is not None:
            timestamp(self.first_consumed_at)
        return self


class Baseline(StrictModel):
    schema_version: Literal["p2-consumption-baseline-v1"]
    reports: list[HistoricalReport] = Field(min_length=1)


class Claim(StrictModel):
    run_id: Text
    started_at: Text
    mode: Mode
    manifest_sha256: Digest
    manifest_content_sha256: Digest
    production_sha256: Digest
    evaluator_sha256: Digest
    approval_sha256: Digest | None
    documents: list[Report] = Field(min_length=1)
    holdout_ids: list[Text]
    fresh_holdout_ids: list[Text]

    @model_validator(mode="after")
    def membership(self) -> Claim:
        timestamp(self.started_at)
        members = {d.document_id for d in self.documents}
        if (
            len(members) != len(self.documents)
            or len({d.identity for d in self.documents}) != len(self.documents)
            or len({d.sha256 for d in self.documents}) != len(self.documents)
        ):
            raise ValueError("消费登记重复文档")
        for ids in (self.holdout_ids, self.fresh_holdout_ids):
            if len(ids) != len(set(ids)) or not set(ids) <= members:
                raise ValueError("消费登记集合非法")
        if not set(self.fresh_holdout_ids) <= set(self.holdout_ids):
            raise ValueError("未见文档不是保留集成员")
        return self


class Event(StrictModel):
    previous_sha256: Digest
    claim: Claim
    sha256: Digest


class Ledger(StrictModel):
    schema_version: Literal["p2-consumption-v1"]
    baseline_sha256: Digest
    events: list[Event]

    @model_validator(mode="after")
    def chain(self) -> Ledger:
        previous = self.baseline_sha256
        runs = set()
        for event in self.events:
            if event.previous_sha256 != previous or event.sha256 != sha(
                {"previous_sha256": previous, "claim": event.claim.model_dump()}
            ):
                raise ValueError("消费记录摘要链损坏")
            if event.claim.run_id in runs:
                raise ValueError("消费记录运行 ID 重复")
            runs.add(event.claim.run_id)
            previous = event.sha256
        return self


class ConsumptionRegistry:
    def __init__(self, root: Path = ROOT, *, baseline_sha256: str = BASELINE_SHA256) -> None:
        self.root = root
        self.baseline_sha256 = baseline_sha256

    def read(self) -> tuple[Baseline, Ledger]:
        try:
            raw = (self.root / BASELINE).read_bytes()
            if hashlib.sha256(raw).hexdigest() != self.baseline_sha256:
                raise ValueError("消费历史基线摘要变化，拒绝重置保留集")
            baseline = Baseline.model_validate_json(raw)
            ledger = Ledger.model_validate_json((self.root / LEDGER).read_bytes())
        except OSError as exc:
            raise ValueError("消费历史基线/登记缺失，禁止自动创建空历史") from exc
        if ledger.baseline_sha256 != self.baseline_sha256:
            raise ValueError("消费登记与历史基线不一致")
        # 提交过的消费历史只能追加；回退/删尾即使重新计算 hash 也不能通过。
        if (self.root / ".git").exists():
            tracked = subprocess.run(
                [shutil.which("git") or "git", "show", f"HEAD:{LEDGER}"],
                cwd=self.root,
                capture_output=True,
                check=False,
            )
            if tracked.returncode == 0:
                previous = Ledger.model_validate_json(tracked.stdout)
                if (
                    previous.baseline_sha256 != ledger.baseline_sha256
                    or ledger.events[: len(previous.events)] != previous.events
                ):
                    raise ValueError("已提交的消费历史被删除或改写")
        return baseline, ledger

    def inspect(self, manifest: GoldManifest) -> dict:
        baseline, ledger = self.read()
        consumed = [r.report for r in baseline.reports]
        consumed += [d for e in ledger.events for d in e.claim.documents]
        identities = {d.identity for d in consumed}
        hashes = {d.sha256 for d in consumed}
        holdouts = [d for d in manifest.documents if d.split == "holdout"]
        fresh: list[str] = []
        used: list[str] = []
        for doc in holdouts:
            report = Report.from_document(doc)
            (used if report.identity in identities or report.sha256 in hashes else fresh).append(
                doc.document_id
            )
        return {"declared": len(holdouts), "fresh": fresh, "consumed": used}

    def begin(
        self,
        manifest: GoldManifest,
        *,
        mode: Mode,
        manifest_sha256: str,
        production_sha256: str,
        evaluator_sha256: str,
        approval_sha256: str | None,
    ) -> Claim:
        lock_path = (self.root / LEDGER).with_suffix(".lock")
        try:
            lock = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError as exc:
            raise ValueError("消费登记正在占用或上次登记中断；禁止并发抢用保留集") from exc
        except OSError as exc:
            raise ValueError("消费登记不可写，禁止无记录解析") from exc
        try:
            with os.fdopen(lock, "w") as stream:
                stream.write(str(os.getpid()))
            _, ledger = self.read()
            state = self.inspect(manifest)
            if mode == "acceptance" and manifest.purpose == "core":
                reasons = freshness_reasons(state, len(manifest.documents))
                reasons += manifest.readiness(approved=approval_sha256 is not None)
                if {d.market for d in manifest.documents if d.split == "holdout"} != {
                    "SEC",
                    "A_SHARE",
                }:
                    reasons.append("未见保留报告须覆盖两个市场")
                if reasons:
                    raise ValueError("正式验收前置门未满足：" + "；".join(reasons))
            claim = Claim(
                run_id=uuid.uuid4().hex,
                started_at=datetime.now(UTC).isoformat(),
                mode=mode,
                manifest_sha256=manifest_sha256,
                manifest_content_sha256=sha(manifest.model_dump()),
                production_sha256=production_sha256,
                evaluator_sha256=evaluator_sha256,
                approval_sha256=approval_sha256,
                documents=[Report.from_document(d) for d in manifest.documents],
                holdout_ids=[d.document_id for d in manifest.documents if d.split == "holdout"],
                fresh_holdout_ids=state["fresh"],
            )
            previous = ledger.events[-1].sha256 if ledger.events else ledger.baseline_sha256
            event = Event(
                previous_sha256=previous,
                claim=claim,
                sha256=sha({"previous_sha256": previous, "claim": claim.model_dump()}),
            )
            updated = ledger.model_copy(update={"events": [*ledger.events, event]})
            # 消费记录独立于业务数据库事务，写盘成功后才允许调用解析器。
            with tempfile.NamedTemporaryFile(dir=lock_path.parent, delete=False) as stream:
                temp = Path(stream.name)
                stream.write(updated.model_dump_json(indent=2).encode() + b"\n")
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.replace(temp, self.root / LEDGER)
            finally:
                temp.unlink(missing_ok=True)
            return claim
        finally:
            lock_path.unlink()

    def verify(
        self, claim: Claim, manifest: GoldManifest, production_sha256: str, evaluator_sha256: str
    ) -> None:
        baseline, ledger = self.read()
        matching = [i for i, e in enumerate(ledger.events) if e.claim == claim]
        if len(matching) != 1:
            raise ValueError("消费证明未登记，禁止解析/宣称正式验收")
        prior = [r.report for r in baseline.reports]
        prior += [d for e in ledger.events[: matching[0]] for d in e.claim.documents]
        prior_ids, prior_hashes = {d.identity for d in prior}, {d.sha256 for d in prior}
        holdouts = [d for d in manifest.documents if d.split == "holdout"]
        fresh = [
            d.document_id
            for d in holdouts
            if Report.from_document(d).identity not in prior_ids
            and d.artifact.sha256 not in prior_hashes
        ]
        if (
            claim.manifest_content_sha256 != sha(manifest.model_dump())
            or claim.documents != [Report.from_document(d) for d in manifest.documents]
            or claim.production_sha256 != production_sha256
            or claim.evaluator_sha256 != evaluator_sha256
            or claim.holdout_ids != [d.document_id for d in holdouts]
            or claim.fresh_holdout_ids != fresh
        ):
            raise ValueError("消费证明与本次候选/评测器/金标准不一致")


def freshness_reasons(state: dict, total: int) -> list[str]:
    reasons = []
    if state["consumed"]:
        reasons.append("保留报告已消费，不能再次计为未见：" + "、".join(state["consumed"]))
    if len(state["fresh"]) * 5 < total:
        reasons.append(f"实际未见保留报告不足20%（{len(state['fresh'])}/{total}）")
    return reasons
