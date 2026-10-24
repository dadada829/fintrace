"""版本化供应商用量与可执行上界；缺失不能推断为零，配置不含密钥。"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.runs.canonical import canonical_json


class UsageError(ValueError):
    """真实用量无法按已冻结协议确认。"""


def receipt_json(value: Any) -> str:
    """回执允许向量/分数的有限 float；不套用禁止 float 的动作参数身份协议。"""

    def check_nul(item: Any) -> None:
        if isinstance(item, str) and "\x00" in item:
            raise UsageError("模型回执包含 PostgreSQL JSONB 不支持的 NUL")
        if isinstance(item, dict):
            for key, child in item.items():
                check_nul(key)
                check_nul(child)
        elif isinstance(item, list):
            for child in item:
                check_nul(child)

    check_nul(value)
    try:
        result = json.dumps(
            value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")
        )
        result.encode("utf-8")  # JSONB/asyncpg 不能存储孤立 UTF-16 surrogate。
        return result
    except (ValueError, TypeError, UnicodeError) as exc:
        raise UsageError("模型回执不是有限 JSON 值") from exc


def _count(value: Any, name: str) -> int:
    if type(value) is not int or value < 0:
        raise UsageError(f"{name} 必须是非负整数，且不能缺失")
    return value


@dataclass(frozen=True)
class ProviderUsage:
    amount: Decimal
    detail: dict[str, Any]


class ProviderProfile(BaseModel):
    """服务端批准的能力声明；上界是供应商硬限制的总额，不是字符估算。"""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal["provider-capabilities-v1", "provider-capabilities-v2"] = (
        "provider-capabilities-v1"
    )
    provider: str = Field(min_length=1)
    base_url: str = Field(min_length=1)
    kind: Literal["embedding", "rerank", "lookup", "attribution"]
    model: str = Field(min_length=1)
    usage_schema: Literal["embedding-usage-v1", "rerank-meta-v1", "completion-usage-v1"]
    # 一个输入（embedding 文本 / rerank query-document 对）的已验证总 token 硬上界。
    tokens_per_input: int = Field(ge=0, le=100_000_000)
    max_inputs: int = Field(default=100, ge=1, le=100)
    min_inputs: int = Field(default=1, ge=1, le=100, exclude_if=lambda value: value == 1)
    max_input_bytes: int = Field(default=131072, ge=1, le=1_000_000)
    max_query_bytes: int | None = Field(
        default=None, ge=1, le=1_000_000, exclude_if=lambda value: value is None
    )
    fixed_parameters_json: str | None = Field(default=None, exclude_if=lambda value: value is None)
    max_attempts: int = Field(default=1, ge=1, le=10)
    max_response_bytes: int = Field(default=1048576, ge=256, le=4194304)
    reasoning_in_completion: bool = True
    request_id_header: Literal["X-Trace-Id"] | None = None
    lookup_max_queries: int = Field(default=1, ge=1, le=10)
    verified: bool = False
    test_only: bool = False
    evidence_url: str = Field(min_length=1)
    evidence_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def _validate_endpoint(self) -> ProviderProfile:
        parsed = urlsplit(self.base_url)
        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or self.base_url.endswith("/")
        ):
            raise ValueError("base_url 必须是无鉴权、查询参数和尾斜杠的 HTTP(S) 地址")
        local = parsed.hostname in ("127.0.0.1", "localhost", "::1")
        if self.test_only and not local:
            raise ValueError("测试能力只能指向 loopback")
        if parsed.scheme != "https" and not (self.test_only and local):
            raise ValueError("真实供应商必须使用 HTTPS")
        if self.min_inputs > self.max_inputs:
            raise ValueError("最小输入条数不能超过最大输入条数")
        if self.schema_version == "provider-capabilities-v1":
            if (
                self.min_inputs != 1
                or self.max_query_bytes is not None
                or self.fixed_parameters_json is not None
            ):
                raise ValueError("v1 能力不能声明 v2 请求约束")
            if self.verified and not self.test_only and self.kind in ("embedding", "rerank"):
                raise ValueError("真实 embedding/rerank 必须使用完整请求校验的 v2 能力")
        else:
            expected_schema = {
                "embedding": "embedding-usage-v1",
                "rerank": "rerank-meta-v1",
            }.get(self.kind)
            if expected_schema is None or self.usage_schema != expected_schema:
                raise ValueError("v2 仅支持与用量协议匹配的 embedding/rerank")
            if self.kind == "rerank" and self.max_query_bytes is None:
                raise ValueError("v2 rerank 必须独立限制 query 字节数")
            if self.kind == "embedding" and self.max_query_bytes is not None:
                raise ValueError("embedding 不接受 query 限制")
            try:
                parameters = json.loads(self.fixed_parameters_json or "")
                if canonical_json(parameters) != self.fixed_parameters_json:
                    raise ValueError("固定参数必须是规范化 JSON")
            except (TypeError, ValueError, UnicodeError) as exc:
                raise ValueError("v2 固定参数必须是规范化 JSON") from exc
            if self.kind == "embedding":
                valid = parameters == {"encoding_format": "float"}
            else:
                valid = (
                    isinstance(parameters, dict)
                    and set(parameters) == {"return_documents", "top_n"}
                    and parameters["return_documents"] is False
                    and type(parameters["top_n"]) is int
                    and 1 <= parameters["top_n"] <= self.max_inputs
                )
            if not valid:
                raise ValueError("v2 固定参数不符合当前客户端的请求契约")
        return self

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(canonical_json(self.model_dump(mode="json")).encode()).hexdigest()

    @property
    def endpoint(self) -> str:
        return (
            self.base_url
            + {
                "embedding": "/embeddings",
                "rerank": "/rerank",
                "lookup": "/receipts",
                "attribution": "/chat/completions",
            }[self.kind]
        )

    def bound(self, url: str, body: Mapping[str, Any]) -> Decimal:
        if not self.verified:
            raise UsageError("供应商能力尚未验证，禁止发送")
        if url != self.endpoint or body.get("model") != self.model:
            raise UsageError("端点或模型与冻结能力不一致")
        if self.schema_version == "provider-capabilities-v2":
            dynamic_keys = (
                {"model", "documents", "query"} if self.kind == "rerank" else {"model", "input"}
            )
            parameters = {key: value for key, value in body.items() if key not in dynamic_keys}
            try:
                frozen_parameters = canonical_json(parameters)
            except (TypeError, ValueError, UnicodeError) as exc:
                raise UsageError("请求参数不能规范化") from exc
            if set(body) != dynamic_keys | set(json.loads(self.fixed_parameters_json or "{}")):
                raise UsageError("请求字段与冻结能力不一致")
            if frozen_parameters != self.fixed_parameters_json:
                raise UsageError("请求参数与冻结能力不一致")
        if self.kind == "attribution":
            if self.usage_schema != "completion-usage-v1" or self.max_inputs != 1:
                raise UsageError("归因必须使用单请求总计费上界与 completion 用量协议")
            if set(body) != {"model", "messages", "max_tokens", "temperature", "stream"}:
                raise UsageError("归因请求出现未批准字段")
            messages = body.get("messages")
            if (
                not isinstance(messages, list)
                or len(messages) != 2
                or any(
                    not isinstance(m, dict)
                    or set(m) != {"role", "content"}
                    or not isinstance(m["content"], str)
                    for m in messages
                )
                or [m["role"] for m in messages] != ["system", "user"]
                or len(receipt_json(messages).encode()) > self.max_input_bytes
                or type(body.get("max_tokens")) is not int
                or not 1 <= body["max_tokens"] <= self.tokens_per_input
                or body["stream"] is not False
                or body["temperature"] != 0
            ):
                raise UsageError("归因输入/输出上限或消息结构不符合冻结能力")
            # tokens_per_input is the VERIFIED TOTAL billable bound, including reasoning.
            # max_tokens and byte count never substitute for that supplier guarantee.
            return Decimal(self.tokens_per_input)
        inputs = body.get("documents" if self.kind == "rerank" else "input")
        if self.schema_version == "provider-capabilities-v2" and not isinstance(inputs, list):
            raise UsageError("v2 输入必须为有序列表")
        if isinstance(inputs, str):
            inputs = [inputs]
        if not isinstance(inputs, list) or not self.min_inputs <= len(inputs) <= self.max_inputs:
            raise UsageError("输入条数不在已验证上界内")

        def check_text(value: Any, limit: int) -> bool:
            try:
                return (
                    isinstance(value, str) and bool(value) and len(value.encode("utf-8")) <= limit
                )
            except UnicodeError:
                return False

        if not all(check_text(value, self.max_input_bytes) for value in inputs):
            raise UsageError("输入为空或超过已冻结限制；不截短文本")
        if self.kind == "rerank" and not check_text(
            body.get("query"), self.max_query_bytes or self.max_input_bytes
        ):
            raise UsageError("query 为空或超过已冻结限制；不截短文本")
        # 字节限制只用于拒绝未验证输入，不把字节数当作 token 估算。
        return Decimal(self.tokens_per_input * len(inputs))

    def usage(self, payload: Mapping[str, Any]) -> ProviderUsage:
        """按明确的协议解析，不能在不同候选字段中试到一个数字就接受。"""
        if self.kind == "attribution" and payload.get("model") != self.model:
            raise UsageError("归因实际型号与冻结能力不一致，费用仍待确认")
        raw = payload.get("usage")
        reasoning: int | None = None
        if self.usage_schema == "rerank-meta-v1":
            meta = payload.get("meta")
            raw = meta.get("tokens") if isinstance(meta, Mapping) else None
            if not isinstance(raw, Mapping):
                raise UsageError("rerank 回执缺 meta.tokens")
            prompt = _count(raw.get("input_tokens"), "input_tokens")
            completion = _count(raw.get("output_tokens"), "output_tokens")
            if raw.get("image_tokens", 0) != 0:
                raise UsageError("文本检索计量协议不支持图片 token")
        else:
            if not isinstance(raw, Mapping):
                raise UsageError("回执缺 usage")
            prompt = _count(raw.get("prompt_tokens"), "prompt_tokens")
            if self.usage_schema == "embedding-usage-v1":
                completion = _count(raw.get("completion_tokens", 0), "completion_tokens")
                if completion:
                    raise UsageError("embedding 协议不允许生成 token")
            else:
                completion = _count(raw.get("completion_tokens"), "completion_tokens")
                details = raw.get("completion_tokens_details")
                reason = (
                    details.get("reasoning_tokens")
                    if isinstance(details, Mapping)
                    else raw.get("reasoning_tokens")
                )
                if reason is not None:
                    reasoning = _count(reason, "reasoning_tokens")
                if (
                    self.reasoning_in_completion
                    and reasoning is not None
                    and reasoning > completion
                ):
                    raise UsageError("reasoning_tokens 超过包含它的 completion_tokens")
                if not self.reasoning_in_completion and reasoning is None:
                    raise UsageError("独立 reasoning 用量缺失")
        amount = prompt + completion
        if not self.reasoning_in_completion and reasoning is not None:
            amount += reasoning
        if "total_tokens" in raw and _count(raw["total_tokens"], "total_tokens") != amount:
            raise UsageError("total_tokens 与字段包含关系不一致")
        return ProviderUsage(
            Decimal(amount),
            {
                "provider": self.provider,
                "model": self.model,
                "actual_model": payload.get("model"),
                "usage_schema_version": self.usage_schema,
                "prompt_tokens": prompt,
                "completion_tokens": completion,
                "reasoning_tokens": reasoning,
                "reasoning_in_completion": self.reasoning_in_completion,
                "profile_sha256": self.fingerprint,
                "stage": self.kind,
                "provider_usage": dict(raw),
            },
        )
