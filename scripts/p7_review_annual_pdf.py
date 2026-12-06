"""Prepare an audited A-share source review in the existing deployment YAML."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import pymupdf
import yaml
from pydantic import BaseModel, ConfigDict, Field, HttpUrl
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from app.answer.a_share import admit_reports
from app.config.loader import load_config_file
from app.config.models import AShareProfile, AShareReport, ConfigFile
from app.conversations.materials import current_sources, load_selected
from app.db.models.ingest import Document
from app.db.models.jobs import IngestJob


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_version: int = Field(ge=1, strict=True)
    exchange_namespace: Literal["cn-sse", "cn-szse", "cn-bse"]
    ticker: str = Field(pattern=r"^[0-9]{6}$")
    fiscal_year: int = Field(ge=1990, le=2099, strict=True)
    issuer_name: str = Field(min_length=1, max_length=256)
    official_report_ref: HttpUrl
    nonfinancial_industry_ref: str = Field(min_length=1)
    review_ref: str = Field(min_length=1)


def checked_official_pdf(path: Path, review: Review) -> bytes:
    original = path.read_bytes()
    if review.official_report_ref.scheme != "https" or review.official_report_ref.username:
        raise ValueError("原件依据须使用无凭据的 HTTPS URL")
    if hashlib.sha256(original).hexdigest() != review.sha256:
        raise ValueError("复核 PDF 与申报的原件摘要不一致")
    with pymupdf.open(stream=original, filetype="pdf") as pdf:
        cover = re.sub(r"\s+", "", pdf[0].get_text())
        fields = (review.issuer_name, review.ticker, f"{review.fiscal_year}年年度报告")
        if any(re.sub(r"\s+", "", value) not in cover for value in fields):
            raise ValueError("PDF 封面中的发行人、代码或年度与审核记录不符")
    return original


async def bind_review(
    db: AsyncSession,
    review: Review,
    original: bytes,
    existing: AShareProfile | None,
) -> tuple[AShareReport, AShareProfile]:
    document = await db.scalar(select(Document).where(Document.file_hash == review.sha256))
    if document is None or document.version != review.source_version:
        raise ValueError("没有找到同摘要、同版本的已摄取原件")
    retained = await db.scalar(
        select(IngestJob.source_data)
        .where(IngestJob.doc_id == document.doc_id, IngestJob.status == "succeeded")
        .order_by(IngestJob.created_at.desc())
        .limit(1)
    )
    if retained != original:
        raise ValueError("入库保留的原件字节与复核 PDF 不同")
    (identity,) = await current_sources(db, {document.doc_id})
    (selected,) = await load_selected(db, frozenset({identity}))
    if selected.entity_id is None or not any(
        period.fiscal_year == review.fiscal_year for period in selected.annual_periods
    ):
        raise ValueError("发行主体或年度事实尚未就绪")
    report = AShareReport(
        doc_id=document.doc_id,
        entity_id=selected.entity_id,
        sha256=review.sha256,
        source_version=review.source_version,
        parser_version=identity.parser_version,
        locator_version=identity.locator_version,
        exchange_namespace=review.exchange_namespace,
        ticker=review.ticker,
        fiscal_year=review.fiscal_year,
        issuer_name=review.issuer_name,
        official_report_ref=str(review.official_report_ref),
        nonfinancial_industry_ref=review.nonfinancial_industry_ref,
    )
    if existing is None:
        profile = AShareProfile(
            policy_version="p7-reviewed-a-share-annual-v1",
            reports=(report,),
            metric_codes=frozenset({"total_revenue"}),
            annual_yoy_same_report_enabled=True,
        )
    else:
        same_doc = tuple(entry for entry in existing.reports if entry.doc_id == report.doc_id)
        if same_doc and same_doc != (report,):
            raise ValueError("配置已登记该文档的不同审核记录，请由部署维护者先核查差异")
        profile = (
            existing
            if same_doc
            else existing.model_copy(
                update={"reports": (*existing.reports, report)},
            )
        )
    await admit_reports(db, profile, (selected,))
    return report, profile


async def prepare(args: argparse.Namespace, database_url: str) -> None:
    existing = load_config_file(args.config)
    config = yaml.safe_load(args.config.read_bytes()) or {}
    review = Review.model_validate_json(args.request.read_bytes())
    original = checked_official_pdf(args.official_pdf, review)
    engine = create_async_engine(database_url, hide_parameters=True)
    try:
        async with async_sessionmaker(engine)() as db, db.begin():
            await db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
            report, profile = await bind_review(
                db,
                review,
                original,
                existing.answer_synthesis.a_share_profile,
            )
            database = await db.scalar(text("SELECT current_database()"))
    finally:
        await engine.dispose()

    config.setdefault("answer_synthesis", {})["a_share_profile"] = profile.model_dump(mode="json")
    ConfigFile.model_validate(config)
    rendered = yaml.safe_dump(config, allow_unicode=True, sort_keys=False).encode()
    # Outputs must be new files. Install the reviewed YAML with the normal deployment process.
    with args.output.open("xb") as config_file, args.receipt.open("x", encoding="utf-8") as receipt:
        json.dump(
            {
                "schema_version": "p7-annual-source-review-v1",
                "reviewer": args.reviewer,
                "reviewed_at": datetime.now(UTC).isoformat(),
                "review_ref": review.review_ref,
                "database": database,
                "config_sha256": hashlib.sha256(rendered).hexdigest(),
                "approved_report": report.model_dump(mode="json"),
            },
            receipt,
            ensure_ascii=False,
            indent=2,
        )
        receipt.write("\n")
        config_file.write(rendered)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("config", "request", "official-pdf", "output", "receipt"):
        parser.add_argument(f"--{option}", required=True, type=Path)
    parser.add_argument("--reviewer", required=True, help="部署审核人员账号或团队标识")
    args = parser.parse_args()
    database_url = os.environ.get("FINTRACE_DATABASE_URL", "")
    deployment = os.environ.get("FINTRACE_ENV")
    if deployment not in {"local", "dev", "development", "test"} or not database_url.startswith(
        "postgresql+asyncpg://"
    ):
        parser.error("请显式指定本地或隔离部署 FINTRACE_ENV 和 FINTRACE_DATABASE_URL")
    if not args.reviewer.strip() or args.output.exists() or args.receipt.exists():
        parser.error("审核人员不能为空，输出和回执必须指定新文件")
    asyncio.run(prepare(args, database_url))


if __name__ == "__main__":
    main()
