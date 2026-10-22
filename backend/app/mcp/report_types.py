"""真实本地报告能力的意图、传输和逐调用终态契约；不加载部署凭据。"""

from __future__ import annotations

import base64
import hashlib
import json
import unicodedata
import uuid
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.db.models.governance import RiskLevel
from app.errors import ValidationError
from app.mcp.types import (
    MAX_RECEIPT_QUERIES,
    FrozenInput,
    GetToolReceiptInput,
    ToolOutput,
    ToolRegistry,
    ToolSpec,
)
from app.runs.canonical import canonical_json

CAPABILITY = "reports.local-export"
CAPABILITY_VERSION = "local-report-json-v1"
WIRE_VERSION: Literal["p6-report-wire-v1"] = "p6-report-wire-v1"
SERIALIZATION_VERSION: Literal["report-json-canonical-v2"] = "report-json-canonical-v2"
MAX_INTENT_BYTES = 16_384
MAX_REPORT_BYTES = 1_048_576
MAX_WIRE_BYTES = 2_097_152
MAX_RECEIPT_BYTES = 16_384
HEX64 = r"^[0-9a-f]{64}$"
HEX32 = r"^[0-9a-f]{32}$"
UUID_PATTERN = r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
REPORT_KEY_PATTERN = UUID_PATTERN[:-1] + "/" + UUID_PATTERN[1:]
TARGET_PATTERN = r"^exports/[a-z0-9][a-z0-9_-]{0,119}\.json$"


def digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def manifest_digest(manifest: dict[str, Any]) -> str:
    return digest({**manifest, "call_timeout_s": str(manifest["call_timeout_s"])})


class ReportExportIntent(FrozenInput):
    source_run_id: str = Field(pattern=UUID_PATTERN)
    artifact_id: str = Field(pattern=UUID_PATTERN)
    report_sha256: str = Field(pattern=HEX64)
    bytes_sha256: str = Field(pattern=HEX64)
    serialization_version: Literal["report-json-canonical-v2"] = SERIALIZATION_VERSION
    signoff_id: str = Field(pattern=UUID_PATTERN)
    signoff_version: int = Field(ge=1)
    target: str = Field(pattern=TARGET_PATTERN)
    format: Literal["json"] = "json"
    recipients: list[str] = Field(default_factory=list, max_length=0)

    @property
    def report_id(self) -> str:
        return f"{self.source_run_id}/{self.artifact_id}"


def business_scope(intent: ReportExportIntent) -> dict[str, Any]:
    return intent.model_dump(mode="json", exclude={"signoff_id", "signoff_version"})


def effect_key(deployment_id: str, principal_id: str, intent: ReportExportIntent) -> str:
    return digest(
        {
            "deployment_id": deployment_id,
            "principal_id": principal_id,
            "capability": CAPABILITY_VERSION,
            "scope": business_scope(intent),
        }
    )


class ReportWire(FrozenInput):
    schema_version: Literal["p6-report-wire-v1"] = WIRE_VERSION
    deployment_id: str = Field(pattern=HEX32)
    storage_id: str = Field(pattern=HEX32)
    principal_id: str = Field(min_length=1, max_length=200)
    intent: ReportExportIntent
    effect_key: str = Field(pattern=HEX64)
    business_sha256: str = Field(pattern=HEX64)
    body_base64: str = Field(min_length=4, max_length=4 * ((MAX_REPORT_BYTES + 2) // 3))

    def checked_bytes(self) -> bytes:
        # 所有解码/规范化错误使用固定消息，禁止把正文放进异常文本。
        try:
            if unicodedata.normalize("NFC", self.principal_id) != self.principal_id:
                raise ValueError("noncanonical principal")
            data = base64.b64decode(self.body_base64, validate=True)
            if (
                len(data) > MAX_REPORT_BYTES
                or hashlib.sha256(data).hexdigest() != self.intent.bytes_sha256
            ):
                raise ValueError("byte identity mismatch")
            value = json.loads(data)
            if not isinstance(value, dict) or canonical_json(value).encode("utf-8") != data:
                raise ValueError("noncanonical report")
            if self.effect_key != effect_key(self.deployment_id, self.principal_id, self.intent):
                raise ValueError("effect identity mismatch")
            if self.business_sha256 != digest(business_scope(self.intent)):
                raise ValueError("business identity mismatch")
        except (ValueError, TypeError, UnicodeError):
            raise ValueError("报告传输字节或身份不一致") from None
        return data


def request_sha256(wire: ReportWire, call_id: str, fingerprint: str) -> str:
    return digest(
        {
            "tool": "export_report",
            "arguments": wire.model_dump(mode="json"),
            "call_id": call_id,
            "request_fingerprint": fingerprint,
        }
    )


class ReportReceiptQuery(GetToolReceiptInput):
    deployment_id: str = Field(pattern=HEX32)
    storage_id: str = Field(pattern=HEX32)


class ReportResult(FrozenInput):
    schema_version: Literal["p6-report-result-v1"]
    capability_version: Literal["local-report-json-v1"]
    deployment_id: str = Field(pattern=HEX32)
    storage_id: str = Field(pattern=HEX32)
    call_id: str = Field(pattern=UUID_PATTERN)
    request_fingerprint: str = Field(pattern=HEX64)
    request_sha256: str = Field(pattern=HEX64)
    principal_id: str = Field(min_length=1, max_length=200)
    report_key: str = Field(pattern=REPORT_KEY_PATTERN)
    effect_key: str = Field(pattern=HEX64)
    business_sha256: str = Field(pattern=HEX64)
    published_sha256: str = Field(pattern=HEX64)
    bytes_sha256: str = Field(pattern=HEX64)
    serialization_version: Literal["report-json-canonical-v2"]
    target: str = Field(pattern=TARGET_PATTERN)
    outcome: Literal["created", "reused", "rejected_not_executed"]
    final: Literal[True]
    reason: Literal["none", "quota_exhausted", "target_conflict", "effect_conflict"]
    artifact_ref: str | None = Field(pattern=HEX64)
    created_call_id: str | None = Field(pattern=UUID_PATTERN)
    exported_bytes: int = Field(ge=0, le=MAX_REPORT_BYTES)
    new_stored_bytes: int = Field(ge=0, le=MAX_REPORT_BYTES)

    @model_validator(mode="before")
    @classmethod
    def explicit_finality(cls, value: Any) -> Any:
        if isinstance(value, dict) and value.get("final") is not True:
            raise ValueError("终态必须显式包含严格布尔最终性")
        return value

    @model_validator(mode="after")
    def terminal_consistency(self) -> ReportResult:
        if unicodedata.normalize("NFC", self.principal_id) != self.principal_id:
            raise ValueError("终态主体身份未规范化")
        source_run_id, artifact_id = self.report_key.split("/")
        intent = ReportExportIntent(
            source_run_id=source_run_id,
            artifact_id=artifact_id,
            report_sha256=self.published_sha256,
            bytes_sha256=self.bytes_sha256,
            serialization_version=self.serialization_version,
            signoff_id=self.call_id,
            signoff_version=1,
            target=self.target,
        )
        if self.business_sha256 != digest(business_scope(intent)) or self.effect_key != effect_key(
            self.deployment_id, self.principal_id, intent
        ):
            raise ValueError("终态业务范围或效果身份不一致")
        if self.outcome == "rejected_not_executed":
            if (
                self.reason == "none"
                or self.artifact_ref is not None
                or self.created_call_id is not None
                or self.exported_bytes
                or self.new_stored_bytes
            ):
                raise ValueError("拒绝终态不能包含已导出效果")
        elif (
            self.reason != "none"
            or self.artifact_ref != self.effect_key
            or self.created_call_id is None
            or self.exported_bytes == 0
        ):
            raise ValueError("成功终态缺少一致的已存产物")
        elif self.outcome == "created" and (
            self.created_call_id != self.call_id or self.new_stored_bytes != self.exported_bytes
        ):
            raise ValueError("创建回执字节或调用身份不一致")
        elif self.outcome == "reused" and self.new_stored_bytes != 0:
            raise ValueError("复用不能新增业务存储字节")
        return self


def intent_preview(value: dict[str, Any]) -> dict[str, Any]:
    """预览只投影允许的意图元数据；后续传输字段不能自动进入展示。"""
    intent = ReportExportIntent.model_validate(value)
    return {
        "source_run_id": intent.source_run_id,
        "artifact_id": intent.artifact_id,
        "report_sha256": intent.report_sha256,
        "bytes_sha256": intent.bytes_sha256,
        "serialization_version": intent.serialization_version,
        "signoff_id": intent.signoff_id,
        "signoff_version": intent.signoff_version,
        "target": intent.target,
        "format": intent.format,
        "recipients": [],
    }


@dataclass(frozen=True)
class ReportToolSpec(ToolSpec):
    @property
    def input_schema(self) -> dict[str, Any]:
        return ReportWire.model_json_schema()

    @property
    def schema_sha256(self) -> str:
        return digest(
            {
                "name": self.name,
                "version": self.version,
                "intent": self.input_model.model_json_schema(),
                "wire": self.input_schema,
                "output": self.output_schema,
                "terminal": ReportResult.model_json_schema(),
                "assembly": WIRE_VERSION,
                "receipt_query_limit": MAX_RECEIPT_QUERIES,
                "bounds": [MAX_INTENT_BYTES, MAX_REPORT_BYTES, MAX_WIRE_BYTES, MAX_RECEIPT_BYTES],
            }
        )

    def validate_input(self, payload: Any) -> BaseModel:
        try:
            within_bound = (
                isinstance(payload, dict)
                and len(canonical_json(payload).encode()) <= MAX_INTENT_BYTES
            )
        except (TypeError, ValueError, UnicodeError):
            raise ValidationError("报告意图无法规范化") from None
        if not within_bound:
            raise ValidationError("报告意图超过元数据上限")
        return super().validate_input(payload)


def build_report_registry(manifest: dict[str, Any]) -> ToolRegistry:
    return ToolRegistry(
        [
            ReportToolSpec(
                name="export_report",
                version=2,
                risk=RiskLevel.L2,
                capability_family=CAPABILITY,
                description="导出已签核的不可变报告至本地受管存储",
                input_model=ReportExportIntent,
                output_model=ToolOutput,
                effect_mode="write",
                resource_kind="report",
            ),
            ToolSpec(
                name="get_tool_receipt",
                version=2,
                risk=RiskLevel.L0,
                capability_family="reports.receipt-query",
                description="查询本地导出逐调用终态",
                input_model=ReportReceiptQuery,
                output_model=ToolOutput,
                effect_mode="read",
            ),
        ],
        policy_prefix="p6-local-report-v1:" + manifest_digest(manifest)[:16],
    )


def validate_call_identity(call_id: str, fingerprint: str) -> None:
    if not isinstance(call_id, str) or not isinstance(fingerprint, str):
        raise ValueError("非法调用身份")
    try:
        canonical_call_id = str(uuid.UUID(call_id))
    except ValueError:
        raise ValueError("非法调用身份") from None
    if (
        canonical_call_id != call_id
        or len(fingerprint) != 64
        or any(c not in "0123456789abcdef" for c in fingerprint)
    ):
        raise ValueError("非法调用身份")
