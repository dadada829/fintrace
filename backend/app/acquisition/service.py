"""Read-only discovery tools, with durable P6 receipts and no business DB access."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from app.acquisition.cninfo import CninfoDiscovery
from app.acquisition.contracts import DiscoveryResult, digest
from app.acquisition.http import SourceHTTP
from app.acquisition.source_store import SourceStore, SourceUnknownError
from app.acquisition.tools import GetReportMetadataInput, SearchReportsInput, build_tool_registry
from app.mcp.report_types import validate_call_identity
from app.mcp.types import GetToolReceiptInput, ToolOutput, ToolUsage


class AcquisitionToolService:
    def __init__(self, store: SourceStore, http: SourceHTTP) -> None:
        self.store, self.http = store, http
        self.registry = build_tool_registry(store.manifest.policy)

    def output(
        self, tool: str, call_id: str, fingerprint: str, result: dict[str, Any], *, ok: bool = True
    ) -> dict[str, Any]:
        return ToolOutput(
            ok=ok,
            tool=tool,
            request_fingerprint=fingerprint,
            result=result,
            usage=ToolUsage(tokens=0, tool_calls=1),
            receipt={
                "call_id": call_id,
                "request_fingerprint": fingerprint,
                "deployment_id": self.store.manifest.deployment_id,
                "source_policy_sha256": self.http.policy.sha256,
            },
        ).model_dump(mode="json")

    async def execute(
        self, tool: str, arguments: dict[str, Any], *, call_id: str, fingerprint: str
    ) -> dict[str, Any]:
        validate_call_identity(call_id, fingerprint)
        parsed = self.registry.get(tool).validate_input(arguments)
        if isinstance(parsed, GetToolReceiptInput):
            original = self.store.call(parsed.request_fingerprint)
            if original is not None and original["call_id"] != parsed.call_id:
                raise ValueError("原调用 ID 与回执身份不一致")
            body: dict[str, Any] = {
                "found": original is not None and original["state"] == "completed",
                "request_fingerprint": parsed.request_fingerprint,
            }
            if original is not None and original["state"] == "completed":
                saved = json.loads(original["output"])
                body.update(
                    original_result=saved["result"],
                    receipt=saved["receipt"],
                    usage=saved["usage"],
                    is_error=not saved["ok"],
                )
            elif original is not None:
                body["pending_unknown"] = True
            return self.output(tool, call_id, fingerprint, body)
        args = parsed.model_dump(mode="json")
        prior = self.store.begin_call(fingerprint, call_id, tool, args)
        if prior is not None:
            return prior
        try:
            self.store.require_enabled()
            if isinstance(parsed, SearchReportsInput):
                body = await self.search(parsed)
            elif isinstance(parsed, GetReportMetadataInput):
                body = self.metadata(parsed)
            else:
                raise ValueError("未登记的获取业务工具")
            output = self.output(tool, call_id, fingerprint, body)
            if len(json.dumps(output, ensure_ascii=False).encode()) > 900_000:
                raise ValueError("发现或元数据结果超过 MCP 传输容量，证据仍保留于来源账目")
        except ValueError as exc:
            # Known domain/limit rejection is a durable failure. Interrupted HTTP
            # and SourceUnknownError intentionally have no final MCP receipt.
            output = self.output(
                tool, call_id, fingerprint, {"status": "failed", "reason": str(exc)}, ok=False
            )
        self.store.complete_call(fingerprint, output)
        return output

    async def search(self, request: SearchReportsInput) -> dict[str, Any]:
        if request.source_policy_sha256 != self.http.policy.sha256:
            raise ValueError("获取任务来源策略与服务部署不一致")
        self.store.register_task(request.acquisition_id, request.model_dump(mode="json"))
        source = CninfoDiscovery(
            self.http.policy,
            self.store.root / "metadata",
            self.http.client,
            requester=self.http,
            task_id=request.acquisition_id,
        )
        issuer = await source.resolve(request.intent)
        if (issuer.org_id, issuer.source_record_sha256) != (
            request.issuer.org_id,
            request.issuer.source_record_sha256,
        ):
            raise ValueError("官方主体记录与任务冻结目录不一致，需重新确认主体")
        result = await source.search(request.intent, request.issuer)
        return {
            "issuer": issuer.model_dump(mode="json"),
            "discovery": result.model_dump(mode="json"),
            "evidence_refs": source.evidence_refs,
            "source_usage": self.store.usage(request.acquisition_id),
        }

    def metadata(self, request: GetReportMetadataInput) -> dict[str, Any]:
        original = self.store.call(request.discovery_fingerprint)
        if original is None or original["state"] != "completed":
            raise SourceUnknownError("尚无完整发现回执可供回查")
        saved = json.loads(original["output"])
        if original["tool"] != "search_reports" or not saved["ok"]:
            raise ValueError("原调用不是成功的官方发现")
        result = DiscoveryResult.model_validate(saved["result"]["discovery"])
        matches = {
            c.source_record_sha256: c
            for c in result.candidates
            if c.candidate_id == request.candidate_id
            and c.source_record_sha256 == request.source_record_sha256
        }
        if len(matches) != 1:
            raise ValueError("公告身份不属于原发现结果")
        candidate = next(iter(matches.values()))
        raw = (self.store.root / "metadata" / candidate.evidence_ref).read_bytes()
        if hashlib.sha256(raw).hexdigest() != candidate.evidence_ref:
            raise ValueError("原始官方元数据证据摘要不一致")
        rows = [
            row
            for row in json.loads(raw)["announcements"]
            if digest(row) == request.source_record_sha256
        ]
        if len(rows) != 1:
            raise ValueError("原始官方证据无法唯一定位公告记录")
        return {
            "candidate": candidate.model_dump(mode="json"),
            "source_record": rows[0],
            "evidence_ref": candidate.evidence_ref,
            "additional_http_requests": 0,
        }
