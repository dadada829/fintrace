"""受控本地SEC参考输入：原件和官方响应均按摘要绑定，作业内不联网。"""

from __future__ import annotations

import gzip
import hashlib
import json
import re
from dataclasses import asdict
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, NamedTuple

from app.facts.models import PeriodType, Scope
from app.facts.source_snapshot import snapshot_digest
from app.facts.validation import OfficialObservation
from app.facts.xbrl import parse_companyfacts

VERSION = "sec-official-reference-v1"
_BASE = {"version", "manifest_sha256", "source_file_sha256", "state"}
_AVAILABLE = _BASE | {"entity_key", "accession", "source_url", "response_sha256", "observations"}
_ENTRY = {
    "source_file_sha256",
    "cik",
    "accession",
    "form",
    "report_date",
    "filed_at",
    "response_file",
    "response_sha256",
}
_LIMIT = 20 * 1024 * 1024


class OfficialFilingVersion(NamedTuple):
    cik: str
    accession: str
    form: str
    report_date: str
    filed_at: str


def _digest(value: Any) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError("官方参考摘要无效")
    return value


def _metadata(entry: dict[str, Any]) -> None:
    _digest(entry["source_file_sha256"])
    _digest(entry["response_sha256"])
    cik = entry["cik"]
    if not isinstance(cik, str) or re.fullmatch(r"[1-9][0-9]{0,9}", cik) is None:
        raise ValueError("官方参考CIK无效")
    if (
        not isinstance(entry["accession"], str)
        or re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}", entry["accession"]) is None
    ):
        raise ValueError("官方参考accession无效")
    if not entry["accession"].startswith(f"{int(cik):010d}-") or entry["form"] not in {
        "10-K",
        "10-K/A",
        "10-Q",
        "10-Q/A",
        "20-F",
        "20-F/A",
    }:
        raise ValueError("官方参考主体／报告类型不匹配")
    if date.fromisoformat(entry["report_date"]) > date.fromisoformat(entry["filed_at"]):
        raise ValueError("官方参考披露日早于报告期末")


class OfficialReferenceManifest:
    """清单只由部署配置提供；HTTP用户不能指定它或任意观察值。"""

    def __init__(self, data: bytes, digest: str, directory: Path) -> None:
        if hashlib.sha256(data).hexdigest() != _digest(digest):
            raise ValueError("官方参考清单摘要变化")
        payload = json.loads(data)
        if (
            not isinstance(payload, dict)
            or set(payload) != {"version", "entries"}
            or payload["version"] != VERSION
        ):
            raise ValueError("官方参考清单版本／字段无效")
        entries = payload["entries"]
        if not isinstance(entries, list) or len(entries) > 128:
            raise ValueError("官方参考清单规模无效")
        self.digest = digest
        self.directory = directory.resolve()
        self._entries: dict[str, dict[str, Any]] = {}
        for entry in entries:
            if not isinstance(entry, dict) or set(entry) != _ENTRY:
                raise ValueError("官方参考条目字段无效")
            _metadata(entry)
            name = entry["response_file"]
            if not isinstance(name, str) or Path(name).name != name or "/" in name or "\\" in name:
                raise ValueError("官方参考响应必须位于清单目录")
            key = entry["source_file_sha256"]
            if key in self._entries:
                raise ValueError("同一原件不能绑定多个官方版本")
            self._entries[key] = dict(entry)

    def filing_version(self, source_sha256: str) -> OfficialFilingVersion | None:
        """Return the filing identity attested by the configured, digest-bound manifest."""
        entry = self._entries.get(source_sha256)
        if entry is None:
            return None
        return OfficialFilingVersion(
            entry["cik"], entry["accession"], entry["form"], entry["report_date"], entry["filed_at"]
        )

    def freeze(self, source_file_sha256: str) -> dict[str, Any]:
        result: dict[str, Any] = {
            "version": VERSION,
            "manifest_sha256": self.digest,
            "source_file_sha256": _digest(source_file_sha256),
            "state": "no_data",
        }
        entry = self._entries.get(source_file_sha256)
        if entry is None:
            return result
        path = (self.directory / entry["response_file"]).resolve()
        if path.parent != self.directory:
            raise ValueError("官方参考响应路径越界")
        if path.name.endswith(".gz"):
            with gzip.open(path, "rb") as stream:
                body = stream.read(_LIMIT + 1)
        else:
            with path.open("rb") as stream:
                body = stream.read(_LIMIT + 1)
        if len(body) > _LIMIT or hashlib.sha256(body).hexdigest() != entry["response_sha256"]:
            raise ValueError("官方参考响应超限或摘要变化")
        payload = json.loads(body, parse_float=Decimal)
        if str(int(payload["cik"])) != entry["cik"]:
            raise ValueError("官方响应主体与清单不同")
        records = [
            row
            for taxonomy in payload["facts"].values()
            for concept in taxonomy.values()
            for rows in concept.get("units", {}).values()
            for row in rows
            if row.get("accn") == entry["accession"]
        ]
        if not records or any(
            row.get("form") != entry["form"] or row.get("filed") != entry["filed_at"]
            for row in records
        ):
            raise ValueError("官方响应缺少所绑定申报版本／日期")
        observations = parse_companyfacts(payload, accession=entry["accession"])
        if len(observations) > 20000:
            raise ValueError("官方参考观察值超限")
        encoded = json.loads(json.dumps([asdict(o) for o in observations], default=str))
        result.update(
            state="available",
            entity_key=entry["cik"],
            accession=entry["accession"],
            source_url=f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(entry['cik']):010d}.json",
            response_sha256=entry["response_sha256"],
            observations=encoded,
        )
        return result


def restore_official_reference(
    payload: Any, *, source_file_sha256: str, entity_key: str, namespace: str
) -> tuple[list[OfficialObservation], str | None, dict[str, Any] | None]:
    if payload is None:
        return [], None, None
    if not isinstance(payload, dict) or payload.get("version") != VERSION:
        raise ValueError("冻结官方输入版本无效")
    _digest(payload.get("manifest_sha256"))
    if payload.get("source_file_sha256") != source_file_sha256:
        raise ValueError("冻结官方输入与原件不同")
    if payload.get("state") == "no_data" and set(payload) == _BASE:
        return [], None, {**payload, "reference_sha256": snapshot_digest(payload)}
    if set(payload) != _AVAILABLE or payload.get("state") != "available":
        raise ValueError("冻结官方输入字段无效")
    if namespace != "sec-cik" or payload["entity_key"] != entity_key:
        raise ValueError("冻结官方输入与确认主体不同")
    _digest(payload["response_sha256"])
    expected_url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(entity_key):010d}.json"
    if (
        payload["source_url"] != expected_url
        or not isinstance(payload["observations"], list)
        or len(payload["observations"]) > 20000
    ):
        raise ValueError("冻结官方来源入口／规模无效")
    observations = []
    for row in payload["observations"]:
        fields = dict(row)
        if set(fields) != set(OfficialObservation.__dataclass_fields__):
            raise ValueError("冻结官方观察字段无效")
        fields["value"] = Decimal(fields["value"])
        fields["rounding_quantum"] = (
            Decimal(fields["rounding_quantum"]) if fields["rounding_quantum"] is not None else None
        )
        for key in ("period_end", "period_start", "filed_at"):
            fields[key] = date.fromisoformat(fields[key]) if fields[key] is not None else None
        fields["scope"] = Scope(fields["scope"])
        fields["period_type"] = PeriodType(fields["period_type"])
        observation = OfficialObservation(**fields)
        if (
            observation.entity_key != entity_key
            or observation.accession != payload["accession"]
            or observation.source_url != expected_url
            or not observation.value.is_finite()
            or observation.scale <= 0
        ):
            raise ValueError("冻结官方观察主体／版本／数值无效")
        observations.append(observation)
    summary = {k: v for k, v in payload.items() if k != "observations"}
    summary.update(reference_sha256=snapshot_digest(payload), observations=len(observations))
    return observations, payload["accession"], summary
