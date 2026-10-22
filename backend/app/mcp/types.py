"""P6 工具风险注册表与本地政策（ADR-0057 D3）。

工具风险由**本地政策**决定，不由模型或第三方工具的 `readOnlyHint` /
`destructiveHint` 自行降低。首版只登记冻结的 8 个假业务工具 + 1 个回执查询
工具；未知工具、未知风险、无可核实上界一律拒绝。
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Literal, cast

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic import ValidationError as PydanticValidationError

from app.db.models.governance import RiskLevel
from app.errors import ValidationError
from app.runs.canonical import canonical_json

POLICY_VERSION_PREFIX = "p6-gateway-v1"
MAX_TOOL_INPUT_BYTES = 65_536
MAX_RECEIPT_QUERIES = 5
_HEX64 = r"^[0-9a-f]{64}$"


class FrozenInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class QueryFactsInput(FrozenInput):
    subject: str = Field(min_length=1, max_length=200)
    period: str = Field(min_length=1, max_length=64)
    metric: str | None = Field(default=None, max_length=100)


class GetTableCellsInput(FrozenInput):
    doc_id: str = Field(min_length=1, max_length=200)
    table_id: str = Field(min_length=1, max_length=200)
    cells: list[str] = Field(min_length=1, max_length=200)


class FetchSecXbrlInput(FrozenInput):
    cik: str = Field(min_length=1, max_length=20)
    concept: str = Field(min_length=1, max_length=100)
    period: str = Field(min_length=1, max_length=32)


class FetchPeerFilingInput(FrozenInput):
    peer: str = Field(min_length=1, max_length=100)
    form: str = Field(min_length=1, max_length=32)
    period: str = Field(min_length=1, max_length=32)


class ExportReportInput(FrozenInput):
    report_id: str = Field(min_length=1, max_length=200)
    report_sha256: str = Field(pattern=_HEX64)
    target: str = Field(pattern=r"^(exports/|managed://)[A-Za-z0-9._/\-]{1,400}$")
    format: Literal["pdf", "html", "json"] = "pdf"
    recipients: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def _check_managed_target(self) -> ExportReportInput:
        # 正则只做字符集限制；路径穿越/重定向必须走同一审计函数。
        assert_safe_target(self.target)
        return self


class ImportDocumentInput(FrozenInput):
    document_ref: str = Field(min_length=1, max_length=300)
    title: str = Field(min_length=1, max_length=300)
    content_sha256: str = Field(pattern=_HEX64)


class DeleteDocumentInput(FrozenInput):
    document_id: str = Field(min_length=1, max_length=200)
    confirm_name: str = Field(min_length=1, max_length=200)


class PurgeRunDataInput(FrozenInput):
    target_run_id: str = Field(pattern=r"^[0-9a-fA-F-]{36}$")
    confirm_run_id: str = Field(pattern=r"^[0-9a-fA-F-]{36}$")


class GetToolReceiptInput(FrozenInput):
    request_fingerprint: str = Field(pattern=_HEX64)
    call_id: str = Field(pattern=r"^[0-9a-fA-F-]{36}$")


class ToolUsage(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    tokens: int = Field(ge=0)
    tool_calls: int = Field(ge=1, le=1)


class ToolOutput(BaseModel):
    """MCP 结构化结果的外层契约；`result` 由各工具自己的 schema 约束。"""

    model_config = ConfigDict(extra="forbid", strict=True)

    ok: bool
    tool: str
    request_fingerprint: str = Field(pattern=_HEX64)
    result: dict[str, Any]
    usage: ToolUsage
    receipt: dict[str, Any]


EffectMode = Literal["read", "write", "delete"]


@dataclass(frozen=True)
class ToolSpec:
    name: str
    version: int
    risk: RiskLevel
    capability_family: str
    description: str
    input_model: type[BaseModel]
    output_model: type[BaseModel]
    effect_mode: EffectMode
    resource_kind: str | None = None
    destructive: bool = False
    timeout_s: float = 15.0

    @property
    def input_schema(self) -> dict[str, Any]:
        return self.input_model.model_json_schema()

    @property
    def output_schema(self) -> dict[str, Any]:
        return self.output_model.model_json_schema()

    @property
    def schema_sha256(self) -> str:
        material = canonical_json(
            {
                "name": self.name,
                "version": self.version,
                "input": self.input_schema,
                "output": self.output_schema,
            }
        )
        return hashlib.sha256(material.encode("utf-8")).hexdigest()

    @property
    def descriptor(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "risk": str(self.risk),
            "capability_family": self.capability_family,
            "effect_mode": self.effect_mode,
            "resource_kind": self.resource_kind,
            "destructive": self.destructive,
            "schema_sha256": self.schema_sha256,
        }

    def validate_input(self, payload: Any) -> BaseModel:
        if not isinstance(payload, dict):
            raise ValidationError(f"工具 {self.name} 的输入必须是对象")
        encoded = canonical_json(payload).encode("utf-8")
        if len(encoded) > MAX_TOOL_INPUT_BYTES:
            raise ValidationError(f"工具 {self.name} 的输入超过字节上限")
        try:
            return self.input_model.model_validate(payload)
        except PydanticValidationError as exc:
            raise ValidationError(
                f"工具 {self.name} 的输入不符合 schema",
                details={"errors": exc.errors(include_input=False, include_url=False)[:20]},
            ) from None

    def validate_output(self, payload: Any) -> BaseModel:
        try:
            return self.output_model.model_validate(payload)
        except PydanticValidationError as exc:
            raise ValidationError(
                f"工具 {self.name} 的结果不符合 schema",
                details={"errors": exc.errors(include_input=False, include_url=False)[:20]},
            ) from None


class ToolRegistry:
    """服务端冻结的工具定义；名称、schema 与风险政策共同构成版本指纹。"""

    def __init__(
        self, tools: list[ToolSpec], *, policy_prefix: str = POLICY_VERSION_PREFIX
    ) -> None:
        self._tools: dict[str, ToolSpec] = {}
        for tool in tools:
            if tool.name in self._tools:
                raise ValidationError(f"工具重复注册：{tool.name}")
            if not tool.name or len(tool.name) > 100:
                raise ValidationError("工具名不能为空且不得超过 100 字符")
            self._tools[tool.name] = tool
        if not self._tools:
            raise ValidationError("工具注册表不能为空")
        self._policy_prefix = policy_prefix
        digest = hashlib.sha256(canonical_json(self.descriptors()).encode("utf-8")).hexdigest()
        self._fingerprint = digest
        self._policy_version = f"{policy_prefix}#{digest[:16]}"

    @property
    def policy_version(self) -> str:
        return self._policy_version

    @property
    def fingerprint(self) -> str:
        return self._fingerprint

    def get(self, name: str) -> ToolSpec:
        tool = self._tools.get(name)
        if tool is None:
            raise ValidationError(
                "工具未注册或风险未知，默认拒绝",
                details={"tool": name},
            )
        return tool

    def exists(self, name: str) -> bool:
        return name in self._tools

    def descriptors(self) -> dict[str, dict[str, Any]]:
        return {name: tool.descriptor for name, tool in sorted(self._tools.items())}

    def tools(self) -> list[ToolSpec]:
        return [self._tools[name] for name in sorted(self._tools)]

    def compared_with(self, advertised: list[dict[str, Any]]) -> list[str]:
        """比对 MCP `tools/list`；返回差异说明，非空即停用受影响能力。"""
        problems: list[str] = []
        remote = {str(item.get("name")): item for item in advertised if isinstance(item, dict)}
        local = set(self._tools)
        for name in sorted(local - set(remote)):
            problems.append(f"远端缺少工具：{name}")
        for name in sorted(set(remote) - local):
            problems.append(f"远端出现未登记工具：{name}")
        for name in sorted(local & set(remote)):
            remote_schema = remote[name].get("inputSchema")
            if not isinstance(remote_schema, dict):
                problems.append(f"远端工具缺少 inputSchema：{name}")
                continue
            local_schema = self._tools[name].input_schema
            if _normalize_schema(remote_schema) != _normalize_schema(local_schema):
                problems.append(f"远端工具 schema 与冻结定义不一致：{name}")
        return problems


def _normalize_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """schema 摘要比对只看结构，不依赖 JSON 键顺序。"""
    try:
        normalized = json.loads(json.dumps(schema, sort_keys=True))
    except (TypeError, ValueError):
        return {}
    return normalized if isinstance(normalized, dict) else {}


def build_default_registry(*, policy_prefix: str = POLICY_VERSION_PREFIX) -> ToolRegistry:
    """冻结 `p6-gateway-v1`：每风险级至少两个工具，另含回执查询。"""
    tools = [
        ToolSpec(
            name="query_facts",
            version=1,
            risk=RiskLevel.L0,
            capability_family="facts.read",
            description="查询已有文档范围内的事实（假本地只读）",
            input_model=QueryFactsInput,
            output_model=ToolOutput,
            effect_mode="read",
        ),
        ToolSpec(
            name="get_table_cells",
            version=1,
            risk=RiskLevel.L0,
            capability_family="tables.read",
            description="读取指定表格单元格（假本地只读）",
            input_model=GetTableCellsInput,
            output_model=ToolOutput,
            effect_mode="read",
        ),
        ToolSpec(
            name="fetch_sec_xbrl",
            version=1,
            risk=RiskLevel.L1,
            capability_family="sec.fetch",
            description="读取 SEC XBRL（假外部只读）",
            input_model=FetchSecXbrlInput,
            output_model=ToolOutput,
            effect_mode="read",
        ),
        ToolSpec(
            name="fetch_peer_filing",
            version=1,
            risk=RiskLevel.L1,
            capability_family="filing.fetch",
            description="读取同业申报（假外部只读）",
            input_model=FetchPeerFilingInput,
            output_model=ToolOutput,
            effect_mode="read",
        ),
        ToolSpec(
            name="export_report",
            version=1,
            risk=RiskLevel.L2,
            capability_family="report.export",
            description="把已发布报告导出到受管目标（受控假外发）",
            input_model=ExportReportInput,
            output_model=ToolOutput,
            effect_mode="write",
            resource_kind="report",
        ),
        ToolSpec(
            name="import_document",
            version=1,
            risk=RiskLevel.L2,
            capability_family="document.import",
            description="导入文档并占用存储（受控假导入）",
            input_model=ImportDocumentInput,
            output_model=ToolOutput,
            effect_mode="write",
            resource_kind="document",
        ),
        ToolSpec(
            name="delete_document",
            version=1,
            risk=RiskLevel.L3,
            capability_family="document.delete",
            description="删除文档（受控假删除；需破坏性授权）",
            input_model=DeleteDocumentInput,
            output_model=ToolOutput,
            effect_mode="delete",
            resource_kind="document",
            destructive=True,
        ),
        ToolSpec(
            name="purge_run_data",
            version=1,
            risk=RiskLevel.L3,
            capability_family="run.purge",
            description="清理运行数据（受控假清理；需破坏性授权）",
            input_model=PurgeRunDataInput,
            output_model=ToolOutput,
            effect_mode="delete",
            resource_kind="run_data",
            destructive=True,
        ),
        ToolSpec(
            name="get_tool_receipt",
            version=1,
            risk=RiskLevel.L0,
            capability_family="receipt.lookup",
            description="按原请求指纹查询假服务回执（对账专用，不发送业务动作）",
            input_model=GetToolReceiptInput,
            output_model=ToolOutput,
            effect_mode="read",
        ),
    ]
    return ToolRegistry(tools, policy_prefix=policy_prefix)


def effect_key_for(
    *,
    principal_id: str,
    tool: ToolSpec,
    args: BaseModel,
    authority_run_id: str,
    deployment_id: str | None = None,
) -> str | None:
    """同一实际效果的稳定键；只读工具不占未决效果。"""
    if tool.effect_mode == "read":
        return None
    if tool.capability_family == "reports.local-export":
        from app.mcp.report_types import ReportExportIntent, effect_key

        if deployment_id is None or not isinstance(args, ReportExportIntent):
            raise ValidationError("真实报告效果缺少部署/类型绑定")
        return effect_key(deployment_id, principal_id, args)
    if tool.name == "export_report":
        export_args = cast(ExportReportInput, args)
        scope: dict[str, Any] = {
            "report_id": export_args.report_id,
            "report_sha256": export_args.report_sha256,
            "target": export_args.target,
            "format": export_args.format,
            "recipients": sorted(export_args.recipients),
        }
    elif tool.name == "import_document":
        import_args = cast(ImportDocumentInput, args)
        scope = {
            "document_ref": import_args.document_ref,
            "content_sha256": import_args.content_sha256,
        }
    elif tool.name == "delete_document":
        delete_args = cast(DeleteDocumentInput, args)
        scope = {"document_id": delete_args.document_id}
    elif tool.name == "purge_run_data":
        purge_args = cast(PurgeRunDataInput, args)
        scope = {"target_run_id": purge_args.target_run_id.lower()}
    else:  # pragma: no cover - 新增写工具必须显式定义效果键
        raise ValidationError(f"写工具 {tool.name} 未定义效果键")
    # 效果键故意**不包含** authority/run/请求 ID：同一主体、能力族和规范化
    # 资源/目标的未决效果必须跨 run 唯一，否则新建子 run 或独立请求就能绕过
    # 旧动作的 unknown 占位。authority_run_id 参数保留给未来适配器做审计关联，
    # 不参与唯一键。
    del authority_run_id
    material = canonical_json(
        {
            "principal_id": principal_id,
            "capability_family": tool.capability_family,
            "scope": scope,
        }
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def resource_for(
    *, tool: ToolSpec, args: BaseModel
) -> tuple[str, str, str | None, str | None] | None:
    """返回 (kind, id, content_sha256, target_name)；只读工具返回 None。"""
    if tool.effect_mode == "read":
        return None
    if tool.name == "export_report":
        export_args = cast(ExportReportInput, args)
        return ("report", export_args.report_id, export_args.report_sha256, export_args.target)
    if tool.name == "import_document":
        import_args = cast(ImportDocumentInput, args)
        return ("document", import_args.document_ref, import_args.content_sha256, import_args.title)
    if tool.name == "delete_document":
        delete_args = cast(DeleteDocumentInput, args)
        return ("document", delete_args.document_id, None, delete_args.document_id)
    if tool.name == "purge_run_data":
        purge_args = cast(PurgeRunDataInput, args)
        return (
            "run_data",
            purge_args.target_run_id.lower(),
            None,
            purge_args.target_run_id.lower(),
        )
    raise ValidationError(f"工具 {tool.name} 未定义资源绑定")


def impact_summary(*, tool: ToolSpec, args: BaseModel) -> str:
    if tool.capability_family == "reports.local-export":
        from app.mcp.report_types import ReportExportIntent

        report = cast(ReportExportIntent, args)
        return (
            f"导出已发布报告 {report.report_id} 到 {report.target}（json）；"
            f"内容签核 {report.signoff_id} 版本 {report.signoff_version}；"
            f"字节摘要 {report.bytes_sha256}"
        )
    if tool.name == "export_report":
        export_args = cast(ExportReportInput, args)
        return (
            f"导出报告 {export_args.report_id} 到 {export_args.target}"
            f"（{export_args.format}），收件范围 {len(export_args.recipients)} 个"
        )
    if tool.name == "import_document":
        import_args = cast(ImportDocumentInput, args)
        return f"导入文档 {import_args.document_ref} 并占用存储"
    if tool.name == "delete_document":
        delete_args = cast(DeleteDocumentInput, args)
        return f"删除文档 {delete_args.document_id}（不可随清理删除审计/锚点）"
    if tool.name == "purge_run_data":
        purge_args = cast(PurgeRunDataInput, args)
        return f"清理运行 {purge_args.target_run_id} 的业务数据（保留审计/锚点）"
    return tool.description


def target_confirmation(*, tool: ToolSpec, args: BaseModel) -> str | None:
    """L3 明确目标确认串；批准 API 必须与页面/动作目标一致。"""
    if tool.name == "delete_document":
        return cast(DeleteDocumentInput, args).document_id
    if tool.name == "purge_run_data":
        return cast(PurgeRunDataInput, args).target_run_id.lower()
    return None


def assert_safe_target(target: str) -> None:
    """受管目标/符号链接边界的静态检查；拒绝任意绝对路径与重定向写法。"""
    if target.startswith("managed://"):
        tail = target[len("managed://") :]
    elif target.startswith("exports/"):
        tail = target[len("exports/") :]
    else:
        raise ValidationError("导出目标必须是受管目录或预登记目标")
    if not tail or ".." in tail.split("/") or "\\" in target or "\x00" in target:
        raise ValidationError("导出目标包含越界路径")


__all__ = [
    "POLICY_VERSION_PREFIX",
    "DeleteDocumentInput",
    "ExportReportInput",
    "FetchPeerFilingInput",
    "FetchSecXbrlInput",
    "GetTableCellsInput",
    "GetToolReceiptInput",
    "ImportDocumentInput",
    "PurgeRunDataInput",
    "QueryFactsInput",
    "RiskLevel",
    "ToolOutput",
    "ToolRegistry",
    "ToolSpec",
    "ToolUsage",
    "assert_safe_target",
    "build_default_registry",
    "effect_key_for",
    "impact_summary",
    "resource_for",
    "target_confirmation",
]
