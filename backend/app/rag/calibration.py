"""冻结校准产物加载及适用身份；应用各自持有注册表，不改进程默认表。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.manager import ConfigManager
from app.config.settings import resolve_backend_path
from app.errors import ConfigError
from app.rag.evaluation import CalibrationRegistry, ScoreCalibration

SHA256 = r"^[0-9a-f]{64}$"
COVERAGE_POLICY = "selected-quote-coverage-v1"
COMPOSITE_COVERAGE_POLICY = "composite-disclosure-coverage-v17"


class _ModelCalibrationBinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pipeline_sha256: str = Field(pattern=SHA256)
    corpus_sha256: str = Field(pattern=SHA256)
    parser_version: str = Field(min_length=1)
    embedding_model: str = Field(min_length=1)
    embedding_dim: int = Field(gt=0)
    embedding_provider: str = Field(min_length=1)
    rerank_provider: str = Field(min_length=1)
    coverage_policy: Literal[
        "selected-quote-coverage-v1",
        "composite-disclosure-coverage-v1",
        "composite-disclosure-coverage-v2",
        "composite-disclosure-coverage-v3",
        "composite-disclosure-coverage-v4",
        "composite-disclosure-coverage-v5",
        "composite-disclosure-coverage-v6",
        "composite-disclosure-coverage-v7",
        "composite-disclosure-coverage-v8",
        "composite-disclosure-coverage-v9",
        "composite-disclosure-coverage-v10",
        "composite-disclosure-coverage-v11",
        "composite-disclosure-coverage-v12",
        "composite-disclosure-coverage-v13",
        "composite-disclosure-coverage-v14",
        "composite-disclosure-coverage-v15",
        "composite-disclosure-coverage-v16",
        "composite-disclosure-coverage-v17",
    ]
    coverage_model: str = Field(min_length=1)
    coverage_provider: str = Field(min_length=1)
    rrf_k: int = Field(gt=0)
    rrf_top_n: int = Field(gt=0)
    rerank_top_n: int = Field(gt=0)
    deliver_top_n: int = Field(gt=0)


class CalibrationBinding(_ModelCalibrationBinding):
    intent: Literal["text_evidence"]
    route: Literal["text_retrieval"]
    retrieval_policy: Literal["a-share-hybrid-rewrite-v1"] | None = None


class TableRerankBinding(_ModelCalibrationBinding):
    intent: Literal["fact_query"]
    route: Literal["table_fallback"]


class CalibrationMetrics(BaseModel):
    model_config = ConfigDict(extra="forbid")

    positive: int = Field(ge=0)
    negative: int = Field(ge=0)
    scored_positive: int = Field(ge=0)
    scored_negative: int = Field(ge=0)
    true_positive: int = Field(ge=0)
    false_positive: int = Field(ge=0)
    failed: int = Field(ge=0)
    unlabeled: int = Field(ge=0)

    def qualified(self, minimum: int, *, validate: bool) -> bool:
        return (
            0 <= self.true_positive <= self.scored_positive <= self.positive
            and 0 <= self.false_positive <= self.scored_negative <= self.negative
            and min(self.scored_positive, self.scored_negative) >= minimum
            and self.failed == self.unlabeled == 0
            and self.false_positive * 20 <= self.negative
            and (not validate or self.true_positive * 5 >= self.positive * 4)
        )


class TableLexicalBinding(BaseModel):
    """A model-free score is qualified only for direct table values."""

    model_config = ConfigDict(extra="forbid")

    pipeline_sha256: str = Field(pattern=SHA256)
    corpus_sha256: str = Field(pattern=SHA256)
    parser_version: str = Field(min_length=1)
    intent: Literal["fact_query"]
    route: Literal["table_fallback"]
    retrieval_policy: (
        Literal[
            "a-share-table-lexical-v1",
            "a-share-table-lexical-rewrite-v1",
            "a-share-table-lexical-native-v2",
            "a-share-table-lexical-rewrite-native-v2",
            "a-share-table-lexical-native-v3",
            "a-share-table-lexical-rewrite-native-v3",
        ]
        | None
    ) = None
    rrf_k: int = Field(gt=0)
    rrf_top_n: int = Field(gt=0)
    rerank_top_n: int = Field(gt=0)
    deliver_top_n: int = Field(gt=0)


class CalibrationEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    scoring_path: Literal["rerank", "lexical"]
    model: str | None = Field(min_length=1)
    threshold: float
    config_ref: CalibrationBinding | TableRerankBinding | TableLexicalBinding
    trained_on: str = Field(min_length=1)
    train_sha256: str = Field(pattern=SHA256)
    validation_sha256: str = Field(pattern=SHA256)
    train: CalibrationMetrics
    validation: CalibrationMetrics

    @model_validator(mode="after")
    def check_qualification(self) -> CalibrationEntry:
        if self.scoring_path == "lexical":
            if self.model is not None or not isinstance(self.config_ref, TableLexicalBinding):
                raise ValueError("词法校准仅适用于无模型的表格回退")
        elif self.model is None or not isinstance(self.config_ref, _ModelCalibrationBinding):
            raise ValueError("重排校准须绑定实际模型及其文本检索或表格回退路径")
        # 与 protocol-adopted-v2 的单路门一致；失败/未标注不从分母中删除。
        if not self.train.qualified(20, validate=False) or not self.validation.qualified(
            10, validate=True
        ):
            raise ValueError("校准未通过 train/dev 样本数、误报率或召回率门槛")
        return self


class CalibrationArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["score-calibration-artifact-v2"]
    gate_ref: Literal["p3-calibration-gates-v2"]
    entries: list[CalibrationEntry] = Field(min_length=1)


def load_calibrations(path: str | None, expected_sha256: str | None) -> CalibrationRegistry:
    registry = CalibrationRegistry()
    if path is None:
        return registry
    try:
        raw = resolve_backend_path(path).read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        if actual != expected_sha256:
            raise ValueError("校准文件摘要不匹配")
        artifact = CalibrationArtifact.model_validate_json(raw)
    except (OSError, ValueError) as exc:
        raise ConfigError(f"评分校准加载失败：{exc}") from exc
    for entry in artifact.entries:
        registry.register(
            ScoreCalibration(
                scoring_path=entry.scoring_path,
                model=entry.model,
                config_ref=entry.config_ref.model_dump(exclude_none=True),
                trained_on=f"{entry.trained_on}@{actual}",
                min_relevant_score=entry.threshold,
            )
        )
    return registry


def pipeline_digest() -> str:
    """只绑定会改变检索、回查及充分性判断的实现，不绑定无关的产品页面。"""
    app = Path(__file__).parents[1]
    paths = [
        *sorted((app / "rag").glob("*.py")),
        app / "api/routers/retrieve.py",
        app / "api/routers/upload_product.py",
        *sorted((app / "answer").glob("*.py")),
        app / "conversations/materials.py",
        app / "api/product_budget.py",
        app / "api/product_quotes.py",
        app / "api/schemas/retrieve.py",
        app / "facts/committer.py",
        app / "facts/official_reference.py",
        app / "facts/metric_dict.py",
        app / "facts/validation.py",
        app / "facts/xbrl.py",
        app / "ingest/esef.py",
        app / "ingest/html_authority.py",
        app / "ingest/normalize.py",
        app / "ingest/parser.py",
        app / "ingest/pdf_context.py",
        app / "ingest/statements.py",
        app / "embed/client.py",
        app / "embed/store.py",
        app / "rerank/client.py",
    ]
    digest = hashlib.sha256()
    for path in paths:
        digest.update(path.relative_to(app).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def runtime_config(manager: ConfigManager) -> dict[str, object]:
    return {
        "pipeline_sha256": pipeline_digest(),
        "embedding_model": manager.embedding_model,
        "embedding_dim": manager.file.embedding.dim,
        "embedding_provider": manager.embedding_base_url.rstrip("/"),
        "rerank_provider": manager.rerank_base_url.rstrip("/"),
        "coverage_model": manager.llm_model,
        "coverage_provider": manager.llm_base_url.rstrip("/"),
    }


async def _chunk_corpus_digest(session: AsyncSession) -> bytes:
    # Test schemas and deployments still on the preceding migration can compute
    # exactly the same projection on demand. Never mix another schema's chunks.
    available = await session.scalar(
        text("""
        SELECT to_regclass('chunks') = to_regclass('public.chunks') AND EXISTS (
            SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'fts' AND c.relname = 'chunk_corpus_hash_v1'
                AND has_schema_privilege(n.oid, 'USAGE')
                AND has_table_privilege(c.oid, 'SELECT')
        )
    """)
    )
    if available:
        compact = await session.scalar(
            text("""
            SELECT CASE WHEN count(*) = count(h.row_hash) THEN
                sha256(coalesce(string_agg(h.row_hash, ''::bytea ORDER BY h.chunk_id), ''::bytea))
            END
            FROM public.chunks c
            LEFT JOIN fts.chunk_corpus_hash_v1 h ON h.chunk_id = c.chunk_id
        """)
        )
        if compact is not None:
            return bytes(compact)
    full = await session.scalar(
        text("""
            SELECT sha256(coalesce(string_agg(
                sha256(convert_to(ROW(
                    chunk_id, doc_id, table_id, chunk_type, row_idx, min_block_order,
                    max_block_order, has_header_path, text, content_tsv::text
                )::text, 'UTF8')), ''::bytea ORDER BY chunk_id
            ), ''::bytea)) FROM chunks
        """)
    )
    return bytes(full)


async def corpus_digest(session: AsyncSession) -> str:
    """绑定当前持久检索快照；不把历史解析器追认为当前源码的产物。

    切片包括实际正文、定位、词项；向量版本使用正常 upsert 会更新的生成时间。
    披露方向核验依赖同报告的主体绑定和有效事实，事实变化也使旧校准失效。
    """
    digest = hashlib.sha256()
    digest.update(b"chunks-sha256-v1\0")
    digest.update(await _chunk_corpus_digest(session))
    queries = (
        "SELECT doc_id, file_hash, version, source_kind, extractor FROM documents ORDER BY doc_id",
        "SELECT chunk_id, model, created_at FROM chunk_embeddings ORDER BY chunk_id",
        "SELECT doc_id, identity, manifest, status FROM index_jobs ORDER BY doc_id, identity",
        "SELECT job_id, doc_id, entity_id, source_file_sha256 FROM fact_production_jobs "
        "WHERE status = 'succeeded' ORDER BY job_id",
        "SELECT fact_id, source_cell_id, entity_id, metric_code, scope, period_type, "
        "period_start, period_end, period_precision, value_num, unit, scale, currency, "
        "xbrl_agreement FROM facts WHERE superseded_by IS NULL "
        "AND metric_code IN ('total_revenue', 'cfo_operating') ORDER BY fact_id",
    )
    for query in queries:
        rows = (await session.execute(text(query))).all()
        digest.update(
            json.dumps(
                [tuple(row) for row in rows],
                sort_keys=True,
                ensure_ascii=False,
                default=str,
                separators=(",", ":"),
            ).encode()
        )
    return digest.hexdigest()
