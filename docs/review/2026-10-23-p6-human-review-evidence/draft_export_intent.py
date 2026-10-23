"""只生成下一动作的可审阅草案；不授予权限、不提交意图、不写业务表。"""

import json
import sys
from pathlib import Path

ROOT = Path.cwd()
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))
from app.gating.repository import intent_digest
from app.mcp.report_types import ReportExportIntent, build_report_registry
from app.mcp.types import MAX_RECEIPT_QUERIES

private = json.loads((WORK / "private.json").read_text(encoding="utf-8"))
meta = private["metadata"]
decision = json.loads((WORK / "human-decision-proof.json").read_text(encoding="utf-8"))
assert decision["status"] == "passed" and decision["decision"]["decision"] == "approve"
assert decision["bytes_sha256"] == meta["bytes_sha256"]
intent = ReportExportIntent(
    source_run_id=meta["source_run_id"],
    artifact_id=meta["artifact_id"],
    report_sha256=meta["published_sha256"],
    bytes_sha256=meta["bytes_sha256"],
    signoff_id=decision["decision"]["decision_id"],
    signoff_version=1,
    target="exports/amzn-fy2025-internal-review-v1.json",
)
value = intent.model_dump(mode="json")
tool = build_report_registry(private["profile"]).get("export_report")
assert tool.validate_input(value) == intent
draft = {
    "schema": "p6-next-local-export-draft-v1",
    "status": "draft_not_submitted",
    "tool": "export_report",
    "risk": str(tool.risk),
    "input": value,
    "intent_sha256": intent_digest(tool="export_report", tool_input=value),
    "byte_size": meta["byte_size"],
    "recipients": [],
    "target_semantics": "owned SQLite logical target; no external delivery",
    "max_business_sends": 1,
    "max_receipt_queries": MAX_RECEIPT_QUERIES,
    "model_calls": 0,
    "production_enabled": False,
    "action_approval_id": None,
    "action_approval_expires_at": None,
    "requires_before_submission": [
        "重新读取有效签核、主体/报告授权并确定请求者及动作批准者",
        "实际部署身份、独立锚定和受管存储运行约束单列确认",
        "提交后由有权人员对该目标和版本单独作 L2 动作审批",
    ],
}
with (WORK / "next-export-draft.json").open("x", encoding="utf-8") as file:
    json.dump(draft, file, ensure_ascii=False, indent=2)
    file.write("\n")
print(
    json.dumps(
        {
            "status": draft["status"],
            "target": intent.target,
            "risk": draft["risk"],
            "byte_size": meta["byte_size"],
        }
    )
)
