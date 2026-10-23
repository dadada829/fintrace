"""回放已核验来源，构造仅含合格 R11 披露的离线开发后继输入。"""
# ruff: noqa: E402

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import socket
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p5_development_data import json_bytes, write_new

from app.diligence.analysis import (
    analyze_diligence,
    render_diligence,
    verify_diligence,
)
from app.diligence.contracts import (
    AnalysisScope,
    DecimalPolicy,
    FactsSnapshot,
    GapReason,
    InputGap,
    NarrativeSource,
    SnapshotArtifact,
    SourceEnvironment,
)
from app.diligence.inputs import (
    BusinessPolicy,
    DiligenceInputs,
    Disclosure,
    ReviewReceipt,
)
from app.diligence.narrative import NUMBER
from app.diligence.protocol import ResourcePolicy
from app.grounding.text import verify_text_numbers
from app.runs.isolation import EnvironmentBinding

spec = importlib.util.spec_from_file_location("r11_registered_sources", OUT / "register.py")
registration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(registration)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def checked_source(record, case):
    source = NarrativeSource.model_validate(record["source"])
    context = record["context_blocks"]
    original = case["report_scope"]["blocks"]
    if (
        record["case_id"] != case["case_id"]
        or record["source_sha256"] != case["source_sha256"]
        or record["period"] != case["period"]
        or source.file_sha256 != case["source_sha256"]
        or str(source.doc_id) != record["store"]["doc_id"]
        or record["transaction_read_only"] is not True
        or record["context_sha256"] != sha(json_bytes(context))
        or len(context) != len(original)
    ):
        raise ValueError("来源、实际文档、完整报告或期间绑定不符")
    for actual, expected in zip(context, original, strict=True):
        if (actual["order_index"], actual["text"] or "", actual["source_anchor"]) != (
            expected["block_ordinal"],
            expected["text"],
            expected["source_anchor"],
        ):
            raise ValueError("完整报告的上下文被改写")
        if "table_grid" in expected:
            table = actual.get("original_layout_table")
            if (
                not table
                or table["grid"] != expected["table_grid"]
                or table["grid_sha256"] != expected["table_grid_sha256"]
            ):
                raise ValueError("完整原件报告的排版表丢失")
    blocks = [b for b in context if b["block_id"] in tuple(map(str, source.block_ids))]
    if len(blocks) != 1:
        raise ValueError("引用没有绑定唯一真实段落")
    block = blocks[0]
    start = record["quote_start_in_chunk"]
    if (
        block["order_index"] != case["going_concern"]["block_ordinal"]
        or block["source_anchor"] != source.source_anchor
        or block["text"][source.start : source.end] != source.raw_text
        or sha(record["chunk_text"].encode()) != record["chunk_sha256"]
        or record["chunk_text"][start : start + len(source.raw_text)] != source.raw_text
        or block["text"] not in record["chunk_text"]
        or (source.start and block["text"][source.start - 1] != " ")
    ):
        raise ValueError("引用不是实际段落及切片中的同一原句")
    return source


def eligible_source(record, case):
    source = checked_source(record, case)
    # 仅准入真实原段落中的完整直接结论句；不删数字、不拼接、不推导成因。
    if not registration.PATTERN.fullmatch(source.raw_text) or NUMBER.search(source.raw_text):
        raise ValueError("本批完整结论句不合格；附注引用等数字不按日期或页码放行")
    return source


def make_inputs(record, source, environment, receipt_sha, parser_version):
    scope = AnalysisScope.model_validate(
        {
            "entity_id": record["entity_id"],
            "scope": "consolidated",
            "currency": record["currency"],
            "periods": [record["period"]],
            "documents": [
                {
                    "doc_id": str(source.doc_id),
                    "file_sha256": source.file_sha256,
                    "version": 1,
                    "source_kind": "html_filing",
                    "original_bytes": record["original_bytes"],
                    "parser_version": parser_version,
                }
            ],
        }
    )
    decimal = DecimalPolicy(
        precision=28,
        rounding="ROUND_HALF_EVEN",
        version="p5-decimal-v1-p2-default-context",
    )
    snapshot = FactsSnapshot(
        analysis=scope,
        environment=environment,
        decimal_policy=decimal,
        facts=(),
        gaps=(
            InputGap(
                reason=GapReason.MISSING_INPUT,
                detail="本批仅接入已核验审计意见，未生产或准入财务指标；其他规则保留未评估",
            ),
        ),
    )
    target = SnapshotArtifact(snapshot_sha256=snapshot.sha256, snapshot=snapshot)
    payload = {
        "entity_id": scope.entity_id,
        "period": scope.periods[0],
        "rule_code": "R11",
        "source": source,
        "classification": "going_concern",
        "material": None,
    }
    receipt = ReviewReceipt(
        source_sha256=source.raw_sha256,
        proposition_sha256=Disclosure.model_construct(**payload).proposition_sha256,
        actor="user",
        mode="human_verified",
        version="p5-positive-audits-supplemental-round001-v1",
        reason=(
            "既有 P1～P6 本人整体答复“一致 需要单独提醒”，本案仅绑定同一完整审计报告内"
            f"的直接持续经营结论句；原记录 {receipt_sha}"
        ),
    )
    disclosure = Disclosure(**payload, receipt=receipt)
    policy = json.loads((ROOT / "docs/evaluation/p5/business-policy-v1.json").read_bytes())
    policy.update(
        revenue_metric=None,
        information_cutoff="2026-10-23",
        qualification_hashes=[receipt.sha256],
        threshold_basis=(
            "本批只核验既有本人确认的 R11 审计师持续经营结论；"
            "财务指标、比较阈值和同业均未准入，原政策门保持开放"
        ),
    )
    resources = json.loads((ROOT / "docs/evaluation/p5/aapl-2025-resources.json").read_bytes())
    resources.update(
        profile="p5-r11-public-disclosure-only-v1",
        max_facts=1,
        max_original_bytes=record["original_bytes"],
        max_text_bytes=len(source.raw_text.encode()),
        basis=[
            "单份已摄取开发原件，准入引用 UTF-8 长度实测；零表格事实，"
            "max_facts=1 仅为契约最小资源额度",
            "快照和报告各 1MiB、状态/动作/修复/时间上界沿用现有开发工程配置，非生产承诺",
        ],
    )
    base = DiligenceInputs(
        target=target,
        policy=BusinessPolicy.model_validate(policy),
        resources=ResourcePolicy.model_validate(resources),
    )
    after = DiligenceInputs.model_validate(
        base.model_dump(mode="json") | {"disclosures": [disclosure.model_dump(mode="json")]}
    )
    verify_text_numbers(source, after)
    return base, after


def build():
    cases = registration.reviewed_cases()
    implementation = json.loads((OUT / "input-manifest.json").read_bytes())
    hashes = implementation["production_implementation"]
    if sha(json_bytes(hashes)) != implementation["production_implementation_sha256"]:
        raise ValueError("生产实现清单摘要不符")
    for name, digest in hashes.items():
        path = (ROOT / name).resolve()
        if (
            not path.is_relative_to((ROOT / "backend").resolve())
            or sha(path.read_bytes()) != digest
        ):
            raise ValueError("生产摄取或迁移实现变化，不能复用本批来源资格")
    parser_version = (
        "p5-r11-existing-ingest-" + implementation["production_implementation_sha256"][:16]
    )
    records = json.loads((OUT / "sources.json").read_bytes())
    if [r["case_id"] for r in records] != [c["case_id"] for c in cases[:5]]:
        raise ValueError("回读来源不等于冻结的五份 HTML 审计报告")
    binding = EnvironmentBinding.model_validate_json((OUT / "reader-binding.json").read_bytes())
    environment = SourceEnvironment(
        binding_sha256=binding.fingerprint,
        schema_sha256=binding.schema_sha256,
        migration_revisions=tuple(binding.migration_revisions),
        validation_version="p5-r11-real-readonly-source-binding-v1",
    )
    review_sha = sha((registration.reviewed.OUT / "review.json").read_bytes())
    files, results = {}, []
    for record, case in zip(records, cases[:5], strict=True):
        source = checked_source(record, case)
        if not registration.PATTERN.fullmatch(source.raw_text):
            if case["display_id"] != "P5" or not NUMBER.search(source.raw_text):
                raise ValueError("未登记的新来源缺口，禁止静默跳过")
            results.append(
                {
                    "display_id": "P5",
                    "case_id": case["case_id"],
                    "status": "blocked",
                    "reason": (
                        "完整直接陈述含 Note 1 引用；现有 TextNumber 不支持附注编号，"
                        "未截取含编号句的局部从句绕过分类"
                    ),
                    "numbers": [
                        {"start": m.start(), "end": m.end(), "raw": m.group()}
                        for m in NUMBER.finditer(source.raw_text)
                    ],
                }
            )
            continue
        source = eligible_source(record, case)
        base, after = make_inputs(record, source, environment, review_sha, parser_version)
        before_report = analyze_diligence(base)
        report = analyze_diligence(after)
        verify_diligence(report, after)
        rendered = render_diligence(report)
        changes = []
        for previous, current in zip(before_report.rules, report.rules, strict=True):
            if (previous.code, previous.period) != (current.code, current.period):
                raise ValueError("比较分母发生变化")
            if current.code == "R11":
                if str(previous.outcome) != "unassessed" or str(current.outcome) != "triggered":
                    raise ValueError("R11 未从未评估转为触发")
                changes.append(current.code)
            elif (
                previous.outcome,
                previous.reason,
                previous.inputs,
                previous.measures,
            ) != (current.outcome, current.reason, current.inputs, current.measures):
                raise ValueError("无关规则发生变化")
        if len(report.rules) != 12 or changes != ["R11"] or rendered.unbound_occurrences:
            raise ValueError("规则分母或数字锚定不符")
        folder = case["source_id"]
        for name, raw in {
            "before-inputs.json": json_bytes(base.model_dump(mode="json")),
            "inputs.json": json_bytes(after.model_dump(mode="json")),
            "before-report.json": json_bytes(before_report.model_dump(mode="json")),
            "report.json": json_bytes(report.model_dump(mode="json")),
            "report.md": rendered.markdown.encode(),
        }.items():
            files[folder + "/" + name] = raw
        results.append(
            {
                "display_id": case["display_id"],
                "case_id": case["case_id"],
                "source_id": folder,
                "status": "admitted",
                "before_input_sha256": base.sha256,
                "input_sha256": after.sha256,
                "snapshot_sha256": after.target.snapshot_sha256,
                "report_sha256": report.sha256,
                "receipt_sha256": after.disclosures[0].receipt.sha256,
                "r11_before": "unassessed",
                "r11_after": "triggered",
                "rules": len(report.rules),
                "triggered": sum(str(r.outcome) == "triggered" for r in report.rules),
                "unassessed": sum(str(r.outcome) == "unassessed" for r in report.rules),
                "unbound_occurrences": rendered.unbound_occurrences,
            }
        )
    results.append(
        {
            "display_id": "P6",
            "case_id": cases[5]["case_id"],
            "status": "blocked",
            "reason": "意见嵌入图片；助手视觉转录未升级为合格运行原文，也未伪造段落或切片",
        }
    )
    summary = {
        "schema_version": "p5-r11-positive-admission-v1",
        "independently_reviewed_cases": 6,
        "registered_html_sources": 5,
        "admitted_cases": sum(r["status"] == "admitted" for r in results),
        "blocked_cases": sum(r["status"] == "blocked" for r in results),
        "rule_results": sum(r.get("rules", 0) for r in results),
        "triggered": sum(r.get("triggered", 0) for r in results),
        "unassessed": sum(r.get("unassessed", 0) for r in results),
        "unbound_occurrences": sum(r.get("unbound_occurrences", 0) for r in results),
        "new_independent_labels": 0,
        "model_send_attempts": 0,
        "unseen_content_reads": 0,
        "financial_facts_admitted": 0,
        "whole_paragraph_numeric_qualification": False,
        "m4_m5_completed": False,
        "results": results,
    }
    files["summary.json"] = json_bytes(summary)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with patch.object(socket.socket, "connect", side_effect=AssertionError("离线准入禁止 TCP")):
        files = build()
    for name, raw in files.items():
        if args.check:
            if (OUT / name).read_bytes() != raw:
                raise ValueError("后继输入或报告不能逐字回放：" + name)
        else:
            write_new(OUT / name, raw)
    sys.stdout.write(
        json.dumps({k: v for k, v in json.loads(files["summary.json"]).items() if k != "results"})
        + "\n"
    )


if __name__ == "__main__":
    main()
