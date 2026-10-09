"""仅补齐四份预登记公开来源，保留家族分配及已审批题目；不读取 Holdout。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

import pymupdf

from scripts.p2_original_html import OriginalDOM, text_of
from scripts.p3_gold_contract import GoldManifest, canonical_sha256, content_sha256
from scripts.p3_protocol_contract import ProtocolGates
from scripts.p3_split_contract import (
    DocumentPlan,
    RosterDocument,
    SplitArtifact,
    SplitRoster,
    audit_registry,
    make_document_plan,
    register_gold,
)
from scripts.p3_split_gold import materialize

UPSTREAM_HASH = "f6f633b08bb91e420860adc5e6482779c1741b06d1c9171a5058ee6fe8f58436"
PLAN_FILE_HASH = "2d198319baae25da5f573348537200aa8358100ac2cd8303b26f27b5e4e765e0"
PUBLIC_IDS = {"nvda-2024", "orcl-2024", "ashare-601398-2023", "ashare-601012-2023"}
LONGI_URL = "https://static.longi.com/601012_2024_04_30_2023_13dd4a776c.pdf"
LONGI_METADATA = "https://www.longi.com/jp/news/2023-longi-annual-report/"
NAMES = {
    "nvda-2024": "NVIDIA CORP",
    "orcl-2024": "Oracle Corporation",
    "ashare-601398-2023": "中国工商银行股份有限公司",
    "ashare-601012-2023": "隆基绿能科技股份有限公司",
}
SEC_FIELDS = (
    "DocumentType",
    "DocumentFiscalYearFocus",
    "DocumentPeriodEndDate",
    "EntityCentralIndexKey",
    "EntityRegistrantName",
)


def encoded(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def compact(text: str) -> str:
    return re.sub(r"\s+", "", text)


def sec_fields(raw: bytes) -> dict[str, str]:
    dom = OriginalDOM(raw)
    result = {}
    for field in SEC_FIELDS:
        values = {text_of(n) for n in dom.root.iter() if n.get("name", "").split(":")[-1] == field}
        if len(values) != 1:
            raise ValueError("SEC 原文申报身份字段缺失或不唯一")
        result[field] = values.pop()
    return result


def verify_sec(fields: dict[str, str], doc: RosterDocument, period_end: str) -> None:
    if (
        fields["DocumentType"] != "10-K"
        or int(fields["DocumentFiscalYearFocus"]) != doc.report_year
    ):
        raise ValueError("SEC 文档类型或财年与预登记不符")
    if str(int(fields["EntityCentralIndexKey"])) != str(int(doc.entity_key)):
        raise ValueError("SEC 主体与预登记不符")
    date = " ".join(fields["DocumentPeriodEndDate"].split())
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        date = datetime.strptime(date, "%B %d, %Y").date().isoformat()
    if date != period_end:
        raise ValueError("SEC 精确报告日与预登记不符")
    if (
        compact(fields["EntityRegistrantName"]).casefold()
        != compact(NAMES[doc.document_id]).casefold()
    ):
        raise ValueError("SEC 注册名称与预登记主体不符")


def verify_pdf(cover: str, pages: int, doc: RosterDocument) -> None:
    text = compact(cover)
    if (
        pages < 40
        or "年度报告摘要" in text
        or NAMES[doc.document_id] not in text
        or re.search(rf"(?<!\d){re.escape(doc.entity_key)}(?!\d)", text) is None
        or re.search(rf"{doc.report_year}年(?:年)?度报告", text) is None
    ):
        raise ValueError("PDF 主体/年度/完整年报身份不能由原封面确认")


def select_inputs(root: Path) -> tuple[dict[str, Any], DocumentPlan]:
    base = root / "docs/evaluation/p3/holdout-qualification-v1"
    raw = (base / "source-roster-owner-declarations.json").read_bytes()
    plan_bytes = (base / "document-split-v2.json").read_bytes()
    if content_sha256(raw) != UPSTREAM_HASH or content_sha256(plan_bytes) != PLAN_FILE_HASH:
        raise ValueError("公开来源补齐前的冻结元数据漂移")
    source = json.loads(raw)
    plan = DocumentPlan.model_validate_json(plan_bytes)
    pending = {d.document_id for d in plan.roster.documents if d.source_sha256 is None}
    if pending != PUBLIC_IDS:
        raise ValueError("仅允许四份已预登记公开来源")
    candidates = {d["candidate_id"]: d for d in source["new_candidates"]}
    for key in PUBLIC_IDS:
        doc = next(d for d in plan.roster.documents if d.document_id == key)
        if (
            candidates[key]["entity_key"] != doc.entity_key
            or candidates[key]["report_year"] != doc.report_year
        ):
            raise ValueError("公开候选主体/年度与冻结文档计划不符")
        if (
            plan.index()[key].split not in ("train", "dev")
            or candidates[key]["proposed_split"] == "holdout"
        ):
            raise PermissionError("公开补齐工具禁止访问 Holdout")
        if candidates[key]["source_sha256"] is not None:
            raise ValueError("不能覆盖已冻结来源摘要")
    return source, plan


def public_path(root: Path, cache: Path, name: str) -> Path:
    path = cache / name
    if any(
        p.is_symlink() for p in (path, *path.parents) if p.is_relative_to(root)
    ) or not path.resolve().is_relative_to(root.resolve()):
        raise PermissionError("公开源缓存路径不能逃出工程根或经过链接")
    return path


def build(root: Path, cache: Path, output: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError("不覆盖已冻结的来源补齐包")
    source, old = select_inputs(root)
    candidates = {d["candidate_id"]: d for d in source["new_candidates"]}
    documents = {d.document_id: d for d in old.roster.documents}
    transport = json.loads(public_path(root, cache, "download.json").read_bytes())
    transport_index = {item["id"]: item for item in transport}
    records = []
    proof: dict[str, Any]
    for key in sorted(PUBLIC_IDS):
        candidate, doc = candidates[key], documents[key]
        url = LONGI_URL if key == "ashare-601012-2023" else candidate["source_url"]
        fetched = transport_index[key]
        if (
            fetched["status"] != 200
            or fetched["requested_url"] != url
            or fetched["resolved_url"] != url
        ):
            raise ValueError("公开来源不是预登记官方原件或实际请求未成功")
        extension = ".htm" if doc.source_kind == "html_filing" else ".pdf"
        path = public_path(root, cache, key + extension)
        raw = path.read_bytes()
        if len(raw) != fetched["bytes"]:
            raise ValueError("公开缓存与实际请求字节数不符")
        if doc.source_kind == "html_filing":
            fields = sec_fields(raw)
            verify_sec(fields, doc, candidate["report_date"])
            proof = {"origin": "independent_original_dom_dei", "fields": fields}
        else:
            if not raw.startswith(b"%PDF-"):
                raise ValueError("官方 PDF 响应不是 PDF 原件")
            with pymupdf.open(stream=raw, filetype="pdf") as pdf:
                cover = cast(str, pdf[0].get_text())
                verify_pdf(cover, len(pdf), doc)
                proof = {
                    "origin": "independent_native_pdf_cover",
                    "page": 1,
                    "native_cover_text": cover,
                    "pages": len(pdf),
                }
        digest = content_sha256(raw)
        candidate.update(
            {
                "source_url": url,
                "source_sha256": digest,
                "exposure": "seen",
                "exposure_reason": "engineering_public_source_identity_read_2026-10-09",
                "metadata_status": "verified_official_artifact_identity",
            }
        )
        if key == "ashare-601012-2023":
            candidate.update({"metadata_url": LONGI_METADATA, "error_type": None})
        records.append(
            {
                "document_id": key,
                "source_sha256": digest,
                "bytes": len(raw),
                "source_url": url,
                "path": path.relative_to(root).as_posix(),
                "split": old.index()[key].split,
                "proof": proof,
                "owner_license_review": candidate["license_review"],
            }
        )
    source_bytes = encoded(source)
    updates = {record["document_id"]: record for record in records}
    roster_value = old.roster.model_dump(mode="json")
    roster_value["upstream_roster_sha256"] = content_sha256(source_bytes)
    for doc in roster_value["documents"]:
        if doc["document_id"] in updates:
            doc.update(
                {"source_sha256": updates[doc["document_id"]]["source_sha256"], "exposure": "seen"}
            )
    roster = SplitRoster.model_validate(roster_value)
    plan = make_document_plan(roster, old.seed)
    if plan.groups != old.groups:
        raise ValueError("补来源不能重分已预登记家族")
    for doc in old.roster.documents:
        if doc.document_id not in PUBLIC_IDS and doc != next(
            d for d in plan.roster.documents if d.document_id == doc.document_id
        ):
            raise ValueError("已有来源或私有资格不能被补齐工具改写")
    public_gold_bytes = (
        root / "docs/evaluation/p3/public-train-dev-160-draft-v1/gold.json"
    ).read_bytes()
    gold = GoldManifest.model_validate_json(public_gold_bytes)
    rows = register_gold(plan, gold, content_sha256(public_gold_bytes))
    artifact = materialize(
        plan,
        [root / "docs/evaluation/p3/public-train-dev-160-draft-v1/gold.json"],
        [root / "docs/evaluation/p3/public-train-dev-160-draft-v1/gold.access.json"],
    )
    protocol_bytes = (root / "docs/evaluation/p3/lexical-ab-gates-v1.json").read_bytes()
    protocol = ProtocolGates.model_validate_json(protocol_bytes)
    artifact.update(
        {
            "protocol_sha256": content_sha256(protocol_bytes),
            "protocol_ready": not protocol.readiness(),
        }
    )
    artifact["incomplete"].append("live_private_isolation_not_verified")
    if not artifact["protocol_ready"]:
        artifact["incomplete"].append("protocol_adoption_pending")
    artifact.pop("split_sha256")
    artifact["split_sha256"] = canonical_sha256(artifact)
    SplitArtifact.model_validate(artifact)
    files = {
        "source-roster-snapshot-v2.json": source_bytes,
        "split-roster-v3.json": encoded(roster.model_dump(mode="json")),
        "document-split-v3.json": encoded(plan.model_dump(mode="json")),
        "split-v3.json": encoded(artifact),
        "source-records.json": encoded({"records": records, "transport": transport}),
    }
    audit = audit_registry(plan, rows)
    summary = {
        "schema_version": "p3-public-source-completion-v1",
        "status": "sources_completed",
        "public_sources_completed": 4,
        "total_sources_hashed": sum(d.source_sha256 is not None for d in plan.roster.documents),
        "total_registered_documents": len(plan.roster.documents),
        "previous_document_plan_sha256": old.fingerprint,
        "document_plan_sha256": plan.fingerprint,
        "family_assignments_unchanged": True,
        "existing_26_source_records_unchanged": True,
        "public_gold_sha256": content_sha256(public_gold_bytes),
        "registered_public_questions": len(gold.cases),
        "qualified_holdout_documents_declared": audit["qualified_holdout_documents_declared"],
        "registry_audit": audit,
        "files": {n: content_sha256(b) for n, b in files.items()},
        "holdout_body_read": False,
        "formal_acceptance": False,
        "task4_formal_ready": False,
    }
    output.mkdir(parents=True, exist_ok=False)
    for name, data in {**files, "completion-manifest.json": encoded(summary)}.items():
        (output / name).write_bytes(data)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    result = build(ROOT, args.cache_dir.resolve(), args.output_dir)
    print(
        json.dumps(
            {k: v for k, v in result.items() if k not in ("files", "registry_audit")},
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
