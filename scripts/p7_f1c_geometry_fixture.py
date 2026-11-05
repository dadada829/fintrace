"""F1c 合成几何夹具：非零/不对称 CropBox + 四种旋转 + 纯页级回退。

这不是真实 CRWD 链路覆盖，而是**独立的合成几何夹具**：

- 5 页 PDF：第 1～4 页分别为 /Rotate 0/90/180/270，MediaBox 300×200，
  PDF 原生 CropBox [15,25,285,170]（PyMuPDF [15,30,285,175]，上下不对称）；
  每页三行金额，坐标由 PyMuPDF 实际文字框取得。
- 第 5 页为披露段落，报告中以 `narrative` 引用（page=5、block 无 bbox），用于
  验证“只有页码、没有 bbox”的页级回退；不画伪区域。
- 报告仍由真实 `analyze_diligence` 生成、经真实 publication/verify/授权流程发布；
  只写随机隔离 schema，不修改正式业务数据。

运行：

    python scripts/p7_f1c_geometry_fixture.py --manifest <manifest.json>
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
import time
import uuid
from pathlib import Path

import httpx
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.loader import load_config_file
from app.config.settings import EnvSettings
from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.models.diligence import DiligencePublication
from app.db.models.ingest import Block, Document
from app.db.models.jobs import IngestJob, JobStage, JobStatus
from app.db.models.report_exports import ReportAuthority, ReportGrant
from app.diligence.analysis import analyze_diligence
from app.diligence.contracts import (
    AnalysisPeriod,
    AnalysisScope,
    CellSource,
    DocumentRef,
    FactsSnapshot,
    NarrativeSource,
    SnapshotArtifact,
    SnapshotFact,
)
from app.diligence.input_access import set_input_grant
from app.diligence.inputs import (
    BusinessPolicy,
    DiligenceInputs,
    Disclosure,
    ReviewReceipt,
)
from app.diligence.protocol import ResourcePolicy
from app.diligence.store import register_inputs
from app.gating.reports import set_report_grant
from app.gating.repository import ensure_chain
from app.ingest.models import BlockKind, Extractor, SourceKind
from app.runs.canonical import canonical_args_sha256

OUT = BACKEND / "var" / "f1c-geometry"
PDF_PATH = OUT / "geometry.pdf"
TEXTS = (
    ("net_sales", "3,953,624"),
    ("cost_of_revenue", "990,172"),
    ("gross_profit", "2,963,452"),
)
DISCLOSURE_TEXT = "Management concluded that disclosure controls were effective."


def _render_pdf() -> None:
    doc = pymupdf.open()
    for rotation in (0, 90, 180, 270):
        page = doc.new_page(width=300, height=200)
        for row, (_, text) in enumerate(TEXTS):
            page.insert_text((60, 70 + row * 35), text, fontsize=12)
        # PDF 原生 CropBox；上下不对称，用来暴露 cropbox[3] 误用。
        doc.xref_set_key(page.xref, "CropBox", "[15 25 285 170]")
        doc.xref_set_key(page.xref, "Rotate", str(rotation))
    page = doc.new_page(width=300, height=200)
    page.insert_text((40, 100), DISCLOSURE_TEXT, fontsize=10)
    doc.xref_set_key(page.xref, "CropBox", "[15 25 285 170]")
    doc.save(PDF_PATH)
    doc.close()


def build_pdf(*, rebuild: bool = False) -> list[dict[str, object]]:
    OUT.mkdir(parents=True, exist_ok=True)
    if rebuild or not PDF_PATH.exists():
        _render_pdf()
    reopened = pymupdf.open(PDF_PATH)
    try:
        pages: list[dict[str, object]] = []
        for index in range(5):
            page = reopened[index]
            boxes: dict[str, list[float] | None] = {}
            for _, text in TEXTS:
                rects = page.search_for(text)
                boxes[text] = [round(float(value), 4) for value in rects[0]] if rects else None
            pages.append(
                {
                    "page": index + 1,
                    "rotation": int(page.rotation),
                    "width": round(float(page.cropbox.width), 4),
                    "height": round(float(page.cropbox.height), 4),
                    "cropbox": [float(value) for value in page.cropbox],
                    "mediabox": [float(value) for value in page.mediabox],
                    "boxes": boxes,
                }
            )
        return pages
    finally:
        reopened.close()


def build_inputs(
    pages: list[dict[str, object]], raw: bytes
) -> tuple[DiligenceInputs, dict[str, object]]:
    sha = hashlib.sha256(raw).hexdigest()
    doc_id = uuid.uuid5(uuid.NAMESPACE_URL, "p7-f1c-geometry:doc")
    entity_id = uuid.uuid5(uuid.NAMESPACE_URL, "p7-f1c-geometry:entity")
    periods = tuple(
        AnalysisPeriod(kind="duration", start=f"{year}-01-01", end=f"{year}-12-31")
        for year in (2022, 2023, 2024, 2025)
    )
    facts: list[SnapshotFact] = []
    for index, page in enumerate(pages[:4]):
        boxes = page["boxes"]
        assert isinstance(boxes, dict)
        for code, text in TEXTS:
            box = boxes[text]
            if box is None:
                raise SystemExit(f"第 {page['page']} 页找不到 {text}")
            numeric = text.replace(",", "")
            facts.append(
                SnapshotFact(
                    fact_id=uuid.uuid5(uuid.NAMESPACE_URL, f"p7-f1c-geometry:{index}:{code}"),
                    entity_id=entity_id,
                    metric_code=code,
                    scope="consolidated",
                    period=periods[index],
                    unit="thousand",
                    scale=1000,
                    currency="USD",
                    value=numeric,
                    label=code,
                    extractor="rule",
                    confidence="0.9",
                    unit_source="inherited",
                    period_precision="exact",
                    xbrl_agreement="no_data",
                    source_authority="statement",
                    source_format="pdf_text",
                    source=CellSource(
                        kind="table_cell",
                        doc_id=doc_id,
                        file_sha256=sha,
                        table_id=uuid.uuid5(uuid.NAMESPACE_URL, "p7-f1c-geometry:table"),
                        table_ordinal=0,
                        cell_id=uuid.uuid5(
                            uuid.NAMESPACE_URL, f"p7-f1c-geometry:cell:{index}:{code}"
                        ),
                        chunk_id=uuid.uuid5(
                            uuid.NAMESPACE_URL, f"p7-f1c-geometry:chunk:{index}:{code}"
                        ),
                        row=index,
                        col=0,
                        page=int(page["page"]),
                        bbox=(str(box[0]), str(box[1]), str(box[2]), str(box[3])),
                        raw_text=text,
                        raw_sha256=hashlib.sha256(text.encode()).hexdigest(),
                        header_path=(f"Year Ended {periods[index].end}",),
                        cell_value=numeric,
                    ),
                )
            )

    block_id = uuid.uuid5(uuid.NAMESPACE_URL, "p7-f1c-geometry:disclosure-block")
    source = NarrativeSource(
        kind="narrative",
        doc_id=doc_id,
        file_sha256=sha,
        chunk_id=uuid.uuid5(uuid.NAMESPACE_URL, "p7-f1c-geometry:disclosure-chunk"),
        block_ids=(block_id,),
        start=0,
        end=len(DISCLOSURE_TEXT),
        raw_text=DISCLOSURE_TEXT,
        raw_sha256=hashlib.sha256(DISCLOSURE_TEXT.encode()).hexdigest(),
        page=5,
        source_anchor=None,
    )
    proposition = canonical_args_sha256(
        {
            "entity_id": str(entity_id),
            "period": periods[3].model_dump(mode="json"),
            "rule_code": "R11",
            "source": source.model_dump(mode="json"),
            "classification": "unmodified",
            "material": False,
        }
    )
    receipt = ReviewReceipt(
        source_sha256=source.raw_sha256,
        proposition_sha256=proposition,
        actor="p7-f1c-geometry-fixture",
        version="1",
        mode="human_verified",
        reason="隔离几何夹具的披露回归；不是正式业务签收",
    )
    disclosure = Disclosure(
        entity_id=entity_id,
        period=periods[3],
        rule_code="R11",
        source=source,
        classification="unmodified",
        material=False,
        receipt=receipt,
    )
    base = SnapshotArtifact.model_validate_json(
        (BACKEND / "tests/fixtures/p5/aapl-2025-snapshot-v1.json").read_bytes()
    ).snapshot
    analysis = AnalysisScope(
        entity_id=entity_id,
        scope="consolidated",
        currency="USD",
        periods=periods,
        documents=(
            DocumentRef(
                doc_id=doc_id,
                file_sha256=sha,
                version=1,
                source_kind="native_pdf",
                original_bytes=len(raw),
                parser_version="p7-f1c-geometry-v1",
            ),
        ),
    )
    snapshot = FactsSnapshot(
        analysis=analysis,
        environment=base.environment,
        decimal_policy=base.decimal_policy,
        facts=tuple(facts),
        gaps=(),
    )
    artifact = SnapshotArtifact(snapshot=snapshot, snapshot_sha256=snapshot.sha256)
    policy_data = json.loads(
        (ROOT / "docs/evaluation/p5/business-policy-v1.json").read_text(encoding="utf-8")
    )
    policy_data["qualification_hashes"] = [receipt.sha256]
    inputs = DiligenceInputs(
        target=artifact,
        disclosures=(disclosure,),
        policy=BusinessPolicy.model_validate(policy_data),
        resources=ResourcePolicy.model_validate_json(
            (ROOT / "docs/evaluation/p5/aapl-2025-resources.json").read_bytes()
        ),
    )
    # 先在内存中重放一次，确保夹具本身能生成报告，再写隔离库。
    report = analyze_diligence(inputs)
    if not any(c.source.kind == "narrative" for c in report.citations):
        raise SystemExit("夹具没有生成页级 narrative 引用")
    meta = {
        "doc_id": str(doc_id),
        "file_sha256": sha,
        "file_bytes": len(raw),
        "block_id": str(block_id),
        "pages": pages,
        "claims": len(report.claims),
        "citations": len(report.citations),
    }
    return inputs, meta


async def _engine(schema: str):
    return create_async_engine(
        EnvSettings().database_url,
        connect_args={"server_settings": {"search_path": f"{schema},public"}},
    )


async def _register(
    manifest: dict[str, object], inputs: DiligenceInputs, meta: dict[str, object]
) -> None:
    schema = str(manifest["schema"])
    engine = await _engine(schema)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(lambda conn: Base.metadata.create_all(conn, checkfirst=True))
        factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
        async with factory() as session:
            await register_inputs(session, inputs, prepared_by="p7-f1c-geometry-fixture")
            await set_input_grant(
                session,
                input_sha256=inputs.sha256,
                principal_id="fe-owner",
                budget_limits={"tokens": "0", "tool_calls": "0", "replans": "2"},
                granted_by="p7-f1c-geometry-fixture",
            )
            doc_id = uuid.UUID(str(meta["doc_id"]))
            if await session.get(Document, doc_id) is None:
                session.add(
                    Document(
                        doc_id=doc_id,
                        file_hash=str(meta["file_sha256"]),
                        filename="p7-f1c-geometry.pdf",
                        byte_size=int(meta["file_bytes"]),
                        source_kind=SourceKind.NATIVE_PDF,
                        page_count=5,
                        extractor=Extractor.PDF_LINES,
                    )
                )
            if (
                await session.scalar(
                    select(IngestJob.job_id).where(
                        IngestJob.doc_id == doc_id,
                        IngestJob.status == JobStatus.SUCCEEDED,
                        IngestJob.source_data.is_not(None),
                    )
                )
                is None
            ):
                session.add(
                    IngestJob(
                        job_id=uuid.uuid4(),
                        file_hash=str(meta["file_sha256"]),
                        doc_id=doc_id,
                        status=JobStatus.SUCCEEDED,
                        stage=JobStage.PARSE,
                        progress={},
                        filename="p7-f1c-geometry.pdf",
                        source_data=PDF_PATH.read_bytes(),
                        event_seq=0,
                    )
                )
            await session.flush()  # 先落 Document/IngestJob，满足 Block 的复合外键
            block_id = uuid.UUID(str(meta["block_id"]))
            if await session.get(Block, block_id) is None:
                session.add(
                    Block(
                        block_id=block_id,
                        doc_id=doc_id,
                        page_no=5,
                        block_type=BlockKind.PARA,
                        bbox=None,  # 关键：只有页码，没有 bbox，触发真实页级回退
                        order_index=0,
                        source_table_ordinal=None,
                        parent_block_id=None,
                        text=DISCLOSURE_TEXT,
                        source_anchor=None,
                    )
                )
            await session.commit()
    finally:
        await engine.dispose()


async def _grant_report(manifest: dict[str, object], run_id: str) -> None:
    schema = str(manifest["schema"])
    chain_id = load_config_file(BACKEND / "config.yaml").governance.audit_chain_id
    engine = await _engine(schema)
    try:
        factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
        async with factory() as session:
            await ensure_chain(session, chain_id)
            published = await session.scalar(
                select(DiligencePublication.run_id).where(
                    DiligencePublication.run_id == uuid.UUID(run_id)
                )
            )
            if published is None:
                raise SystemExit("几何 run 未发布，不能登记 read")
            report_key = await session.scalar(
                select(ReportAuthority.report_key).where(
                    ReportAuthority.source_run_id == uuid.UUID(run_id)
                )
            )
            if report_key is None:
                raise SystemExit("几何 run 缺少 report authority")
            if await session.get(ReportGrant, (report_key, "fe-owner")) is None:
                await set_report_grant(
                    session,
                    source_run_id=uuid.UUID(run_id),
                    principal_id="fe-owner",
                    rights=["read"],
                    expected_version=0,
                    reason="P7 F1c 合成几何夹具：本人报告阅读",
                    chain_id=chain_id,
                )
            await session.commit()
    finally:
        await engine.dispose()


def _create_run(
    manifest: dict[str, object], base_url: str, input_sha: str, timeout_s: float
) -> str:
    token = manifest["principals"]["fe-owner"]["token"]  # type: ignore[index]
    with httpx.Client(base_url=base_url, timeout=30.0) as client:
        response = client.post(
            "/api/v1/p7/runs",
            json={
                "kind": "due_diligence",
                "diligence": {
                    "input_sha256": input_sha,
                    "create_request_id": str(uuid.uuid4()),
                },
                "budget_limits": {"tokens": "0", "tool_calls": "0", "replans": "2"},
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        if response.status_code != 202:
            raise SystemExit(f"几何 run 创建失败：{response.status_code} {response.text[:500]}")
        run_id = response.json()["data"]["run_id"]
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            response = client.get(
                f"/api/v1/p7/runs/{run_id}",
                headers={"Authorization": f"Bearer {token}"},
            )
            response.raise_for_status()
            status = response.json()["data"]["status"]
            if status in {"succeeded", "failed", "canceled"}:
                if status != "succeeded":
                    raise SystemExit(f"几何 run 终态为 {status}")
                return run_id
            time.sleep(1.0)
    raise SystemExit("几何 run 未在期限内到终态")


def _citation_index(manifest: dict[str, object], base_url: str, run_id: str) -> dict[str, object]:
    token = manifest["principals"]["fe-owner"]["token"]  # type: ignore[index]
    response = httpx.get(
        f"{base_url}/api/v1/p7/runs/{run_id}/report",
        headers={"Authorization": f"Bearer {token}"},
        timeout=30.0,
    )
    response.raise_for_status()
    citations = response.json()["data"]["payload"]["report"]["citations"]
    mapping: dict[str, object] = {
        "table": {},
        "page_fallback": None,
        "count": len(citations),
    }
    for index, citation in enumerate(citations, start=1):
        source = citation["source"]
        key = f"page:{source.get('page')}:{source.get('raw_text')}"
        if source["kind"] == "narrative" and not citation.get("claim_ids"):
            mapping["page_fallback"] = index
            mapping["page_fallback_page"] = source.get("page")
        else:
            mapping["table"][key] = index  # type: ignore[index]
    return mapping


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--rebuild", action="store_true", help="重新生成合成 PDF（默认复用）")
    args = parser.parse_args()
    manifest_path = Path(args.manifest)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    pages = build_pdf(rebuild=args.rebuild)
    raw = PDF_PATH.read_bytes()
    inputs, meta = build_inputs(pages, raw)
    asyncio.run(_register(manifest, inputs, meta))
    run_id = _create_run(manifest, args.base_url, inputs.sha256, args.timeout)
    asyncio.run(_grant_report(manifest, run_id))
    mapping = _citation_index(manifest, args.base_url, run_id)

    geometry = {
        "run_id": run_id,
        "input_sha256": inputs.sha256,
        "doc_id": meta["doc_id"],
        "file_sha256": meta["file_sha256"],
        "file_path": str(PDF_PATH.relative_to(ROOT)).replace("\\", "/"),
        "pages": pages,
        "citations": mapping,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    (OUT / "manifest.json").write_text(
        json.dumps(geometry, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    manifest.setdefault("runs", {}).setdefault("fe-owner", []).append(run_id)
    manifest.setdefault("run_inputs", {})[run_id] = "geometry"
    manifest["geometry_run_id"] = run_id
    manifest["geometry_input_sha256"] = inputs.sha256
    manifest["geometry_citations"] = mapping
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"geometry run={run_id} input={inputs.sha256}")
    print(f"geometry manifest={OUT / 'manifest.json'}")


if __name__ == "__main__":
    main()
