"""核对 ADR-0034 原稿发现、修订契约、代码引用与保护文件；不执行 P4 运行验收。"""

from __future__ import annotations

import ast
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = Path(__file__).resolve().parent
ADR = ROOT / "docs/adr/0034-p4-orchestration-kernel.md"
REPORT = ROOT / "docs/review/2026-10-12-p4-orchestration-adr-review.md"


def read(path: str) -> str:
    return (ROOT / path).read_text("utf-8")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def columns(body: str, name: str) -> set[str]:
    heading = re.search(rf"^(?:#### |\*\*)`{name}`.*$", body, re.M)
    if heading is None:
        return set()
    tail = body[heading.end() :]
    next_heading = re.search(r"^(?:#### |\*\*`)", tail, re.M)
    table = tail[: next_heading.start()] if next_heading else tail
    return {
        field
        for row in table.splitlines()
        if row.startswith("| ")
        for field in re.findall(r"`([^`]+)`", row.split("|", 2)[1])
    }


def class_fields(path: str, name: str) -> set[str]:
    tree = ast.parse(read(path))
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == name)
    return {
        node.target.id
        for node in cls.body
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
    }


def main() -> None:
    baseline = json.loads((EVIDENCE / "baseline.json").read_text("utf-8"))
    original = (EVIDENCE / "original-0034.md").read_text("utf-8")
    current = ADR.read_text("utf-8")
    runs, steps = columns(current, "runs"), columns(current, "run_steps")
    schema = "backend/app/api/schemas/retrieve.py"
    bundle_fields = class_fields(schema, "EvidenceBundleModel")
    manifest_fields = class_fields(schema, "RetrieveManifest")
    request_fields = class_fields(schema, "RetrieveRequest")
    source_facts = {
        "sse_formatter_exists": (ROOT / "backend/app/observability/sse.py").is_file(),
        "documents_imports_sse": "from app.observability.sse import"
        in read("backend/app/api/routers/documents.py"),
        "manifest_parser_version": "parser_version" in manifest_fields,
        "request_allowed_doc_ids": "allowed_doc_ids" in request_fields,
        "bundle_usage_fields": sorted(bundle_fields & {"usage", "prompt_tokens", "total_tokens"}),
        "embedding_missing_usage_falls_to_zero": 'int(usage.get("prompt_tokens") or 0)'
        in read("backend/app/embed/client.py"),
        "rerank_returns_items": "return items" in read("backend/app/rerank/client.py"),
        "roadmap_windows": "领取后、外调前、外调成功后/本地提交前、提交后" in read("ROADMAP.md"),
    }
    source_needles = {
        "backend/app/api/schemas/retrieve.py": (
            "class RetrieveManifest",
            "parser_version:",
            "allowed_doc_ids:",
            "class EvidenceBundleModel",
        ),
        "backend/app/embed/client.py": ("prompt_tokens: int", 'usage.get("prompt_tokens")'),
        "backend/app/rerank/client.py": ("async def rerank", "return items"),
        "backend/app/observability/sse.py": ("def format_sse", "redact_value(data)"),
        "backend/app/api/routers/documents.py": ("from app.observability.sse import",),
        "ROADMAP.md": ("领取后、外调前、外调成功后/本地提交前、提交后",),
    }
    source_excerpts = {
        path: [
            {"line": number, "text": line}
            for number, line in enumerate(read(path).splitlines(), 1)
            if any(needle in line for needle in needles)
        ]
        for path, needles in source_needles.items()
    }
    # 原稿条件取自真实字段/原句；修订检查只证明文档约束已补齐，不模拟内核运行。
    checks = [
        (
            "F-01",
            "动作参数与重试身份",
            "canonical_args" not in columns(original, "run_steps")
            and "canonical_args_sha256, attempt)" in original,
            {"canonical_args", "canonicalization_version", "receipt"} <= steps
            and "uq_run_steps_action (run_id, logical_step_id, operation, canonical_args_sha256)"
            in current
            and "重试不新建步骤行" in current
            and "重试会改序号" not in current,
            ["canonical_args_sha256", "canonical_args_sha256, attempt)", "重试会改序号"],
        ),
        (
            "F-02",
            "unknown、重试与取消收敛",
            "`unknown` **不**阻断" in original,
            "遇到 unknown 必须阻断后续步骤" in current
            and "cancel_requested_at" in runs
            and "不先把 run 置终态再复活" in current
            and "不能靠取消释放其预算" in current,
            ["`unknown` **不**阻断", "`failed` 可", "`canceled` 只由外部"],
        ),
        (
            "F-03",
            "lease 首领/终态/原子 fencing",
            "WHERE run_id=? AND lease_expires_at < now()" in original,
            "lease_expires_at IS NULL OR lease_expires_at <= clock_timestamp()" in current
            and "AND status IN ('pending', 'running')" in current
            and "SELECT runs ... FOR UPDATE" in current
            and "不允许到期后续租复活" in current
            and "外调期间用独立异步任务/连接续租" in current,
            ["WHERE run_id=? AND lease_expires_at < now()", "fencing_token` 不匹配即拒绝"],
        ),
        (
            "F-04",
            "预算上限、预留身份与重复结算",
            "budget_limits" not in columns(original, "runs")
            and "步骤身份或工具调用回执 id" in original,
            {"budget_limits", "execution_config"} <= runs
            and "(run_id, ref, dimension, op)" in current
            and "outstanding = R - S - L" in current
            and "available   = budget_limits - spent - reserved" in current
            and "不能截断实际用量" in current
            and "CHECK 排除 NaN/Infinity" in current,
            ["`budget_snapshot`", "步骤身份或工具调用回执 id", "原子 `reserve`"],
        ),
        (
            "F-05",
            "token op 适用性与包含关系",
            "`detail` 三类之和须等于 `amount`" in original,
            "amount = prompt_tokens + completion_tokens" in current
            and "不要求编造实际三类拆分" in current
            and "缺失字段用 null" in current
            and "usage_schema_version" in current,
            ["`detail` 三类之和须等于 `amount`", "`dimension=tokens` 时必填"],
        ),
        (
            "F-06",
            "四窗口分母与外部结果不确定性",
            "W2 | 外调进行中" in original and source_facts["roadmap_windows"],
            all(
                label in current
                for label in ("W1 领取后", "W2 外调前", "W3 外调成功后", "W4 提交后")
            )
            and "dispatch_intent" in current
            and "无法确认结果/用量的变体应停在 unknown" in current
            and "独立持久假供应商" in current
            and "排除 run/trace 身份、时间、attempt" in current,
            ["W1 |", "W2 | 外调进行中", "W3 |"],
        ),
        (
            "F-07",
            "SSE 既有工具、超时与事件检验",
            "app/api/sse.py" in original
            and source_facts["documents_imports_sse"]
            and "request_timeout_skip_paths" not in original,
            "app/observability/sse.py" in current
            and "http.request_timeout_skip_paths" in current
            and "不能用事件总数等于状态迁移数代替验证" in current
            and "event_seq = max(event_id) = count(*)" in current,
            ["app/api/sse.py", "run_events` 计数差", "没有状态的事件"],
        ),
        (
            "F-08",
            "P4-A/B 与提议/采纳边界",
            "ADR-0026 已定方向" in original and "`resume`" in original,
            "状态：**已采纳（2026-10-12 拍板）**" in current
            and "OQ2（2026-10-12 原稿已登记）" in current
            and "OQ6（2026-10-12 原稿已登记）" in current
            and "ADR-0026 仅允许" in current
            and "未要求必须采用" in current
            and "POST /runs/{id}/resume` 留 P4-B" in current
            and "必须先修订 ROADMAP" in current,
            ["ADR-0026 已定方向", "GET /runs/{id}/events` / `resume`", "SSE 重放门必须同步移到"],
        ),
        (
            "F-09",
            "索引收益的无依据承诺",
            "该索引恒小、查询 O(1)" in original,
            "唯一约束已提供完整 B-tree 索引" in current
            and "EXPLAIN (ANALYZE, BUFFERS)" in current
            and "非终态行并非恒定只有一两条" in current,
            ["该索引恒小、查询 O(1)", "数百量级"],
        ),
        (
            "F-10",
            "检索契约与真实计量依赖",
            "无阻塞技术依赖" in original
            and not source_facts["bundle_usage_fields"]
            and source_facts["embedding_missing_usage_falls_to_zero"],
            "EvidenceBundleModel" in current
            and "契约存在不等于计量接入已完成" in current
            and "逐次真实发送前 reserve" in current
            and "真实有费检索接入保持未验收" in current
            and "manifest.parser_version" in current
            and "allowed_doc_ids" in current,
            ["无阻塞技术依赖", "请求带 `parser_version`"],
        ),
        (
            "F-11",
            "环境身份与语义禁令的生效期",
            "13 表指纹一致" in original and "D5-3 自动失效" in original,
            "不能代替数据库身份校验" in current
            and "不硬编码「13 表」" in current
            and "新的语义编排 ADR 采纳前禁令仍有效" in current
            and "共享模型配额、服务配置、缓存及硬件" in current,
            ["13 表指纹一致", "D5-3 自动失效", "唯一共享的运行时资源"],
        ),
    ]
    findings = []
    for code, title, reproduced, verified, needles in checks:
        excerpts = [
            {"line": number, "text": line}
            for number, line in enumerate(original.splitlines(), 1)
            if any(needle in line for needle in needles)
        ]
        findings.append(
            {
                "id": code,
                "title": title,
                "original_detected": reproduced,
                "document_contract_verified": verified,
                "original_excerpts": excerpts,
            }
        )

    broken, links = [], []
    markdown_errors = []
    for path in (ADR, REPORT, ROOT / "docs/review/README.md"):
        body = path.read_text("utf-8")
        if len(re.findall(r"^```", body, re.M)) % 2:
            markdown_errors.append(f"{path.name}: 围栏未闭合")
        if any(line.rstrip() != line for line in body.splitlines()):
            markdown_errors.append(f"{path.name}: 行尾空白")
        for match in re.finditer(r"\[[^\]]+\]\(([^)]+)\)", body):
            dest = match.group(1).strip("<>")
            if urlsplit(dest).scheme or dest.startswith("#"):
                continue
            target = path.parent / unquote(dest.split("#", 1)[0])
            links.append({"from": path.relative_to(ROOT).as_posix(), "to": dest})
            # 本次命令产物在检查之后落盘；允许其自身结果链接首次运行时尚未存在。
            if not target.exists() and target.resolve() != (EVIDENCE / "verification.json"):
                broken.append(links[-1])
    changed_protected = [
        name
        for name, digest in baseline["protected"].items()
        if not (ROOT / name).is_file() or sha(ROOT / name) != digest
    ]
    result = {
        "head": baseline["head"],
        "scope": "静态文档/源代码契约核对；未运行 P4 运行验收、数据库或模型调用",
        "findings": findings,
        "original_detected": sum(item["original_detected"] for item in findings),
        "document_contracts_verified": sum(item["document_contract_verified"] for item in findings),
        "source_facts": source_facts,
        "source_excerpts": source_excerpts,
        "original_sha256_preserved": sha(EVIDENCE / "original-0034.md")
        == baseline["original_sha256"],
        "protected_files": len(baseline["protected"]),
        "changed_protected": changed_protected,
        "local_links_checked": len(links),
        "broken_links": broken,
        "markdown_errors": markdown_errors,
        "adr_sha256": sha(ADR),
    }
    result["passed"] = (
        result["original_detected"] == len(checks)
        and result["document_contracts_verified"] == len(checks)
        and result["original_sha256_preserved"]
        and not changed_protected
        and not broken
        and not markdown_errors
    )
    (EVIDENCE / "verification.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    summary = {
        key: result[key]
        for key in (
            "original_detected",
            "document_contracts_verified",
            "protected_files",
            "changed_protected",
            "local_links_checked",
            "broken_links",
            "markdown_errors",
            "passed",
        )
    }
    sys.stdout.write(json.dumps(summary, ensure_ascii=False) + "\n")
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
