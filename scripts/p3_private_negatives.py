"""负责人侧私有负例实库前提探针：对 21 条 Holdout 负例核验语料前提。

工程侧只提供本锁定工具；gold 与语料都在 VM 负责人环境内。stdout 与收据只含
计数、哈希与判定，不含问句、答案或正文。公开侧对应物：scripts/p3_public_negatives.py
（"对 42 条公开请求草案核验实库前提；不代签独立语义复核"——本脚本同纪律）。

判定三态（保守，不把"未召回"当作"不存在"）：
- verified：机器可判且前提成立；
- needs_owner_confirmation：机器证据不足以下结论，附已收集语料证据转负责人确认；
- failed：机器可判且前提不成立（负例构建与语料矛盾，须回标注侧修订）。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

import psycopg
from psycopg.rows import dict_row

from scripts.p3_gold_contract import GoldManifest, NegativeControl, canonical_sha256, content_sha256
from scripts.p3_private_ingest import (
    database_url,
    load_documents,
    load_inventory,
    load_workspace,
    snapshot,
    sync_dsn,
)
from scripts.p3_split_gold import write_new

#: 私有负例固定分母（七类各 3）。
EXPECTED_CONTROLS = 21
#: 期间/日期字面量的多语言形态（与公开侧一致）。
DATE_LITERAL_FORMS = ("{y}年{m}月{d}日", "January {d}, {y}", "Jan {d}, {y}")
#: 单位词表（问句里出现即视为"请求了某单位"）。
UNIT_TOKENS = ("元", "千元", "万元", "亿元", "美元", "人民币", "港元", "USD", "RMB", "HKD", "%")
YEAR_RE = re.compile(r"(?<!\d)(19\d{2}|20\d{2})(?!\d)")
EXACT_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


class PrivateNegativeError(ValueError):
    """固定安全错误码；CLI 只回显码，不回显凭证或私有内容。"""

    def __init__(self, code: str):
        if code not in {
            "private_negative_fixed_denominator_changed",
            "private_negative_scope_invalid",
            "private_negative_document_unresolved",
            "private_negative_source_scope_drift",
            "private_negative_gold_invalid",
            "private_negative_duplicate_control",
            "private_negative_access_artifact_drift",
            "private_negative_semantic_review_invalid",
            "private_negative_semantic_review_control_drift",
            "corpus_changed_during_negative_validation",
            "private_output_exists_never_overwrite",
        }:
            raise ValueError("invalid_private_negative_error_code")
        self.code = code
        super().__init__(code)


def load_gold(path: Path) -> GoldManifest:
    try:
        return GoldManifest.model_validate_json(path.read_bytes())
    except ValueError as exc:
        raise PrivateNegativeError("private_negative_gold_invalid") from exc


def load_workspace_controls(workspace: Path) -> list[NegativeControl]:
    """从负责人工作区的逐条负例文件读 control 子对象（gold 未组装时用）。"""
    controls: list[NegativeControl] = []
    for path in sorted(workspace.glob("owner-negative-*.json")):
        item = json.loads(path.read_bytes())
        try:
            controls.append(NegativeControl.model_validate(item["control"]))
        except (KeyError, ValueError) as exc:
            raise PrivateNegativeError("private_negative_gold_invalid") from exc
    if len({c.control_id for c in controls}) != len(controls):
        raise PrivateNegativeError("private_negative_duplicate_control")
    return controls


def load_semantic_review(path: Path | None) -> dict[str, dict[str, Any]]:
    """负责人结论按 control_sha256 绑定；工程侧不代签。"""
    if path is None:
        return {}
    data = json.loads(path.read_bytes())
    if data.get("schema_version") != "p3-private-negative-semantic-review-v1":
        raise PrivateNegativeError("private_negative_semantic_review_invalid")
    controls = data.get("controls")
    if not isinstance(controls, dict) or not controls:
        raise PrivateNegativeError("private_negative_semantic_review_invalid")
    reviewed: dict[str, dict[str, Any]] = {}
    for control_id, record in controls.items():
        if (
            not isinstance(record, dict)
            or record.get("conclusion") != "premise_confirmed"
            or not isinstance(record.get("control_sha256"), str)
            or not isinstance(record.get("basis"), str)
        ):
            raise PrivateNegativeError("private_negative_semantic_review_invalid")
        reviewed[control_id] = record
    return reviewed


def _year_mentions(texts: list[str], year: str) -> int:
    pattern = re.compile(rf"(?<!\d){year}(?!\d)")
    return sum(bool(pattern.search(text)) for text in texts)


def _date_mentions(texts: list[str], target: str) -> int:
    y, m, d = (int(part) for part in target.split("-"))
    literals = [target] + [form.format(y=y, m=m, d=d) for form in DATE_LITERAL_FORMS]
    return sum(any(literal in text for literal in literals) for text in texts)


def predicate(
    control: NegativeControl,
    rows: list[dict[str, Any]],
    texts: list[str],
    labels: set[str],
) -> tuple[str, dict[str, Any]]:
    """按类别做保守语料判定；证据细节随收据落盘供负责人复核。"""
    category = control.category
    query = control.query
    if category == "missing_fact":
        dates = EXACT_DATE_RE.findall(query)
        if len(dates) != 1:
            return "needs_owner_confirmation", {"exact_dates_in_query": len(dates)}
        target = dates[0]
        matched = [r for r in rows if str(r["period_end"]) == target]
        mentions = _date_mentions(texts, target)
        ok = not matched and mentions == 0
        return ("verified" if ok else "failed"), {
            "requested_date": target,
            "exact_fact_matches": len(matched),
            "source_date_mentions": mentions,
        }
    if category == "unknown_metric":
        normalized = {label.casefold() for label in labels}
        matched = sum(1 for label in normalized if label and label in query.casefold())
        ok = matched == 0
        return ("verified" if ok else "needs_owner_confirmation"), {
            "dictionary_labels": len(normalized),
            "query_label_matches": matched,
        }
    if category == "unknown_unit":
        corpus_units = sorted({str(r["unit"]) for r in rows if r["unit"] is not None})
        requested = [token for token in UNIT_TOKENS if token in query]
        outside = [token for token in requested if token not in corpus_units]
        ok = bool(requested) and bool(outside)
        return ("verified" if ok else "needs_owner_confirmation"), {
            "requested_unit_tokens": len(requested),
            "tokens_outside_corpus_units": len(outside),
            "corpus_unit_count": len(corpus_units),
        }
    if category == "no_evidence":
        years = sorted(set(YEAR_RE.findall(query)))
        if not years:
            return "needs_owner_confirmation", {"years_in_query": 0}
        mentions = {year: _year_mentions(texts, year) for year in years}
        ok = all(count == 0 for count in mentions.values())
        return ("verified" if ok else "needs_owner_confirmation"), {
            "years_in_query": years,
            "all_source_year_mentions": mentions,
            "absence_basis": "all_stored_blocks_and_cells_in_allowed_document",
        }
    if category == "ambiguous":
        groups: dict[tuple[Any, ...], set[str]] = {}
        for row in rows:
            key = (row["metric_code"], row["scope"], row["unit"], row["period_type"])
            groups.setdefault(key, set()).add(str(row["period_end"]))
        multi = {k: len(v) for k, v in groups.items() if len(v) > 1}
        return "needs_owner_confirmation", {
            "identity_groups_with_multiple_periods": len(multi),
            "reason": "negative_control_without_identity_fields_requires_owner_confirmation",
        }
    if category == "zero_denominator":
        zeros = [r for r in rows if r["value_num"] is not None and float(r["value_num"]) == 0.0]
        return "needs_owner_confirmation", {
            "zero_valued_facts": len(zeros),
            "reason": "zero_denominator_may_arise_in_computation_not_stored_fact",
        }
    if category == "incomparable_period":
        period_types = sorted({str(r["period_type"]) for r in rows if r["period_type"] is not None})
        return "needs_owner_confirmation", {
            "corpus_period_types": period_types,
            "reason": "period_incomparability_requires_metric_identity_from_owner",
        }
    return "needs_owner_confirmation", {"unsupported_category": category}


def validate(
    output: Path,
    gold_path: Path | None,
    workspace: Path | None,
    private_root: Path,
    inventory_path: Path,
    access_path: Path | None,
    semantic_review_path: Path | None,
) -> dict[str, Any]:
    if gold_path is not None and workspace is not None:
        raise PrivateNegativeError("private_negative_scope_invalid")
    if gold_path is None and workspace is None:
        raise PrivateNegativeError("private_negative_scope_invalid")
    gold_bytes = gold_path.read_bytes() if gold_path is not None else None
    if access_path is not None:
        if gold_bytes is None:
            raise PrivateNegativeError("private_negative_access_artifact_drift")
        access = json.loads(access_path.read_bytes())
        if access.get("artifact_sha256") != content_sha256(gold_bytes):
            raise PrivateNegativeError("private_negative_access_artifact_drift")
    extra: dict[str, Path] = {}
    if gold_path is not None:
        gold = load_gold(gold_path)
        documents = load_documents(gold_path, None, private_root)[0]
        controls = gold.negative_controls
    else:
        documents, extra = load_workspace(workspace / "workspace.json", private_root)
        controls = load_workspace_controls(workspace)
    if len(controls) != EXPECTED_CONTROLS:
        raise PrivateNegativeError("private_negative_fixed_denominator_changed")
    doc_by_id = {d.document_id: d for d in documents}
    for control in controls:
        if control.split != "holdout" or len(control.document_ids) != 1:
            raise PrivateNegativeError("private_negative_scope_invalid")
        for document_id in control.document_ids:
            if document_id not in doc_by_id:
                raise PrivateNegativeError("private_negative_document_unresolved")
    if gold_path is not None:
        # gold 自描述文档范围；附件选段哈希不在 incoming 清单里，库内 file_hash
        # 解析（逐 control 的 source_scope_drift）才是 operative 校验。
        allowed_hashes = {d.source_sha256 for d in documents}
    else:
        inventory = load_inventory(inventory_path)
        allowed_hashes = set(inventory) | set(extra)
    if not {d.source_sha256 for d in documents} <= allowed_hashes:
        raise PrivateNegativeError("private_negative_source_scope_drift")
    reviewed = load_semantic_review(semantic_review_path)
    unknown_reviews = set(reviewed) - {c.control_id for c in controls}
    if unknown_reviews:
        raise PrivateNegativeError("private_negative_semantic_review_control_drift")
    dsn = database_url()
    before = snapshot(dsn)
    records: list[dict[str, Any]] = []
    with psycopg.connect(sync_dsn(dsn), row_factory=dict_row, connect_timeout=10) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        identity = conn.execute(
            "SELECT current_database(), current_setting('transaction_read_only')"
        ).fetchone()
        if identity is None or identity["current_setting"] != "on":
            raise PrivateNegativeError("private_negative_scope_invalid")
        labels: set[str] = set()
        for row in conn.execute("SELECT code,name_cn,name_en,aliases FROM metric_dict").fetchall():
            labels.update({row["code"], row["name_cn"], row["name_en"]})
            labels.update(row["aliases"] or [])
        for control in controls:
            document_id = control.document_ids[0]
            expected_hash = doc_by_id[document_id].source_sha256
            doc = conn.execute(
                "SELECT doc_id::text AS doc_id, file_hash FROM documents WHERE file_hash=%s",
                (expected_hash,),
            ).fetchone()
            if doc is None or doc["file_hash"] != expected_hash:
                raise PrivateNegativeError("private_negative_source_scope_drift")
            rows = conn.execute(
                "SELECT f.* FROM facts f JOIN table_cells c ON c.cell_id=f.source_cell_id "
                "JOIN tables t USING(table_id) WHERE t.doc_id=%s",
                (doc["doc_id"],),
            ).fetchall()
            texts = [
                r["text"]
                for r in conn.execute(
                    "SELECT text FROM blocks WHERE doc_id=%s AND text IS NOT NULL UNION ALL "
                    "SELECT c.raw_text FROM table_cells c JOIN tables t USING(table_id) "
                    "WHERE t.doc_id=%s AND c.raw_text IS NOT NULL",
                    (doc["doc_id"], doc["doc_id"]),
                ).fetchall()
            ]
            verdict, details = predicate(control, rows, texts, labels)
            control_sha256 = canonical_sha256(control.model_dump(mode="json"))
            semantic = reviewed.get(control.control_id)
            if semantic is not None:
                if semantic["control_sha256"] != control_sha256:
                    raise PrivateNegativeError("private_negative_semantic_review_control_drift")
                if verdict == "failed":
                    raise PrivateNegativeError("private_negative_semantic_review_control_drift")
                verdict = "verified"
                details["semantic_basis"] = semantic["basis"]
            records.append(
                {
                    "control_id": control.control_id,
                    "category": control.category,
                    "split": control.split,
                    "control_sha256": control_sha256,
                    "corpus_sha256": before["corpus_sha256"],
                    "source_sha256": expected_hash,
                    "allowed_doc_ids": [doc["doc_id"]],
                    "all_source_records_scanned": len(texts),
                    "all_document_facts_scanned": len(rows),
                    "metric_dictionary_size": len(labels),
                    "verdict": verdict,
                    "predicate": details,
                    "independent_review_complete": semantic is not None,
                    "engineering_read": False,
                    "formal_acceptance": False,
                }
            )
            records[-1]["receipt_sha256"] = canonical_sha256(records[-1])
    after = snapshot(dsn)
    if before["corpus_sha256"] != after["corpus_sha256"]:
        raise PrivateNegativeError("corpus_changed_during_negative_validation")
    write_new(output / "predicate-receipts.json", records)
    verified = [r for r in records if r["verdict"] == "verified"]
    result = {
        "status": "private_negative_premises_checked",
        "controls": len(records),
        "verified": len(verified),
        "verified_by_category": dict(Counter(r["category"] for r in verified)),
        "needs_owner_confirmation": [
            r["control_id"] for r in records if r["verdict"] == "needs_owner_confirmation"
        ],
        "failed": [r["control_id"] for r in records if r["verdict"] == "failed"],
        "independent_review_complete": sum(r["independent_review_complete"] for r in records),
        "corpus_sha256": after["corpus_sha256"],
        "gold_sha256": content_sha256(gold_bytes) if gold_bytes is not None else None,
        "engineering_read": False,
        "formal_acceptance": False,
    }
    write_new(output / "validation.json", result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path)
    parser.add_argument("--workspace", type=Path, help="负责人工作区目录（gold 未组装时用）")
    parser.add_argument("--private-root", type=Path, default=Path("/holdout"))
    parser.add_argument("--inventory", type=Path)
    parser.add_argument("--access", type=Path)
    parser.add_argument("--semantic-review", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.output.exists():
            raise PrivateNegativeError("private_output_exists_never_overwrite")
        if args.gold is None and args.workspace is None:
            raise PrivateNegativeError("private_negative_scope_invalid")
        if args.gold is not None and args.workspace is not None:
            raise PrivateNegativeError("private_negative_scope_invalid")
        if args.workspace is not None and args.inventory is None:
            raise PrivateNegativeError("private_negative_scope_invalid")
        args.output.mkdir(parents=True)
        result = validate(
            args.output,
            args.gold,
            args.workspace,
            args.private_root,
            args.inventory,
            args.access,
            args.semantic_review,
        )
    except Exception as exc:  # noqa: BLE001 — 不回显数据库凭证或私有内容。
        print(
            json.dumps(
                {
                    "status": "private_negative_validation_failed",
                    "error_type": type(exc).__name__,
                    "error_code": exc.code
                    if isinstance(exc, PrivateNegativeError)
                    else "unclassified",
                    "engineering_read": False,
                    "formal_acceptance": False,
                }
            )
        )
        return 1
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
