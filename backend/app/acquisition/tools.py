"""The two discovery tools; receipt lookup belongs to the existing P6 protocol."""

from typing import Literal

from pydantic import Field

from app.acquisition.contracts import AcquisitionIntent, IssuerRecord, SourcePolicy
from app.db.models.governance import RiskLevel
from app.mcp.types import FrozenInput, GetToolReceiptInput, ToolOutput, ToolRegistry, ToolSpec


class SearchReportsInput(FrozenInput):
    acquisition_id: str = Field(pattern=r"^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$")
    intent: AcquisitionIntent
    issuer: IssuerRecord
    source_policy_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class GetReportMetadataInput(FrozenInput):
    source_id: Literal["cninfo"] = "cninfo"
    discovery_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    candidate_id: str = Field(min_length=1, max_length=100)
    source_record_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


def build_tool_registry(policy: SourcePolicy) -> ToolRegistry:
    return ToolRegistry(
        [
            ToolSpec(
                name="search_reports",
                version=1,
                risk=RiskLevel.L1,
                capability_family="reports.discovery",
                description="按冻结主体与时点检索官方年度报告",
                input_model=SearchReportsInput,
                output_model=ToolOutput,
                effect_mode="read",
                timeout_s=policy.timeout_s * policy.max_http_requests,
            ),
            ToolSpec(
                name="get_report_metadata",
                version=1,
                risk=RiskLevel.L1,
                capability_family="reports.metadata",
                description="取得已发现公告的完整元数据证据",
                input_model=GetReportMetadataInput,
                output_model=ToolOutput,
                effect_mode="read",
                timeout_s=policy.timeout_s,
            ),
            ToolSpec(
                name="get_tool_receipt",
                version=1,
                risk=RiskLevel.L0,
                capability_family="receipt.lookup",
                description="按原调用身份回读获取回执，供 P6 对账",
                input_model=GetToolReceiptInput,
                output_model=ToolOutput,
                effect_mode="read",
                timeout_s=policy.timeout_s,
            ),
        ],
        policy_prefix=f"acquisition-v1:{policy.sha256}",
    )
