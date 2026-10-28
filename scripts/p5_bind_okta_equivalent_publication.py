"""以完整内容等价证据绑定官方申报日；不声称不同PDF字节相同。"""

from __future__ import annotations

import gzip
import hashlib
import json
import sys
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.datasets import DatasetManifest
from app.diligence.inputs import DiligenceInputs

BASE = ROOT / "docs/review/2026-10-29-p5-r10-okta-pdf-equivalence-evidence"
PRIOR = ROOT / "docs/review/2026-10-29-p5-r10-crwd-profile-admission-evidence"


def validate_comparison(summary, pages):
    count = summary["pages"]
    if count < 1 or [p["pdf_page"] for p in pages] != list(range(1, count + 1)):
        raise ValueError("比较未覆盖完整连续页")
    if not all(
        p["same_dimensions"]
        and p["whitespace_only_text_equal"]
        and p["pixels_equal_144dpi"]
        and p["pixel_sha256_original"] == p["pixel_sha256_sec"]
        for p in pages
    ):
        raise ValueError("存在文字、尺寸或像素差异，不得转移日期")


def build():
    high = json.loads((BASE / "high-resolution-summary.json").read_bytes())
    pages = json.loads((BASE / "comparison-144dpi.json").read_bytes())
    validate_comparison(high, pages)
    acquisition = json.loads((BASE / "acquisition.json").read_bytes())
    body = ROOT / acquisition["local_path"]
    if hashlib.sha256(body.read_bytes()).hexdigest() != high["official_ars_sha256"]:
        raise ValueError("已比较的官方ARS字节变化")
    metadata_dir = ROOT / "docs/review/2026-10-27-p5-r10-control-events-evidence"
    archive = (metadata_dir / "okta-submissions.json.gz").read_bytes()
    metadata_manifest = json.loads((metadata_dir / "evidence-manifest.json").read_bytes())
    if hashlib.sha256(archive).hexdigest() != metadata_manifest["okta-submissions.json.gz"]:
        raise ValueError("官方申报元数据摘要不符")
    recent = json.loads(gzip.decompress(archive))["filings"]["recent"]
    row = recent["accessionNumber"].index("0001660134-26-000039")
    if recent["form"][row] != "ARS" or recent["primaryDocument"][row] != "oktainc-2026ars.pdf":
        raise ValueError("官方日期未对应本次ARS")
    date = recent["filingDate"][row]
    proof = {
        "kind": "official_filed_pdf_complete_content_equivalent_representation",
        "primary_sha256": high["primary_sha256"],
        "official_ars_sha256": high["official_ars_sha256"],
        "official_url": acquisition["url"],
        "accession": "0001660134-26-000039",
        "published_on": date,
        "metadata_archive_sha256": hashlib.sha256(archive).hexdigest(),
        "comparison_sha256": hashlib.sha256(
            (BASE / "comparison-144dpi.json").read_bytes()
        ).hexdigest(),
        "pages": len(pages),
        "all_whitespace_only_text_equal": True,
        "all_pixels_equal_144dpi": True,
        "same_binary": False,
        "basis": (
            "ADR-0065允许有明确依据的跨格式日期传递；这里绑定内容公开日，"
            "不声称原9MB文件已被SEC逐字归档。"
        ),
    }
    raw = json.dumps(proof, ensure_ascii=False, sort_keys=True)
    digest = hashlib.sha256(raw.encode()).hexdigest()
    data = json.loads((PRIOR / "inputs.json").read_bytes())
    case = next(
        p for p in data["peers"] if p["profile"]["evidence_bundle"]["issuer_key"] == "1660134"
    )
    bundle = case["profile"]["evidence_bundle"]
    source = next(
        s for s in bundle["sources"] if s["requirement"]["key"] == bundle["primary_source_key"]
    )
    if source["requirement"]["file_sha256"] != high["primary_sha256"]:
        raise ValueError("待绑定原件不是已比较PDF")
    source.update(published_on=date, publication_evidence_sha256=digest)
    value = DiligenceInputs.model_validate(data)
    evidence = json.loads((PRIOR / "evidence-content.json").read_bytes())
    evidence[digest] = raw
    ledger_dir = ROOT / "docs/review/2026-10-29-p5-r10-primary-publication-evidence"
    ledger = json.loads((ledger_dir / "dataset-with-publication-pages.json").read_bytes())
    parent = next(d for d in ledger["documents"] if d["file_sha256"] == high["primary_sha256"])
    ledger["documents"].append(
        {
            "doc_id": str(uuid5(NAMESPACE_URL, "p5-ars-comparison:" + acquisition["sha256"])),
            "file_sha256": acquisition["sha256"],
            "family": parent["family"],
            "split": "dev",
            "roles": ["annotation"],
            "content_exposed": True,
            "public_source_url": acquisition["url"],
            "license_basis": "发行人SEC归档ARS，作为完整等价与公开日依据。",
            "dependency_keys": parent["dependency_keys"],
            "derived_from": [parent["doc_id"]],
        }
    )
    manifest = DatasetManifest.model_validate(ledger)
    exclusions = json.loads((ledger_dir / "exposure-exclusions.json").read_bytes())
    exclusions.update(
        parent_exclusions_sha256=hashlib.sha256(
            (ledger_dir / "exposure-exclusions.json").read_bytes()
        ).hexdigest(),
        local_document_count=len(manifest.documents),
        new_original_files=1,
        boundary="新增Okta官方ARS；191页文字与已曝光原PDF一致，复用该内容的保守曝光边界，不打开旁及主体正文。",
    )
    summary = {
        "input_sha256": value.sha256,
        "known_primary_dates": 4,
        "runtime_profile_gaps": len(value.profile_gaps()),
        "crwd_human_review_preserved": value.target_profile.receipt is not None,
        "okta_human_review_created": False,
        "registered": False,
        "dataset_documents": len(manifest.documents),
        "dataset_families": len({d.family for d in manifest.documents}),
        "new_gold": 0,
        "model_calls": 0,
        "database_writes": 0,
    }
    outputs = {
        "publication-proof.json": proof,
        "inputs.json": value.model_dump(mode="json"),
        "evidence-content.json": evidence,
        "dataset-with-official-ars.json": manifest.model_dump(mode="json"),
        "exposure-exclusions.json": exclusions,
        "binding-summary.json": summary,
    }
    for name, content in outputs.items():
        text = json.dumps(content, ensure_ascii=False, indent=2) + "\n"
        path = BASE / name
        if path.exists() and path.read_text(encoding="utf-8") != text:
            raise ValueError("不能覆盖等价绑定结果")
        path.write_text(text, encoding="utf-8")
    print(json.dumps(summary))


if __name__ == "__main__":
    build()
