"""公开 160+42 固定分母的真实检索工程预验收；不消费 Holdout、不签正式通过。"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import sys
import time
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

import psycopg
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api.routers.retrieve import RetrievalDeps, run_evidence_retrieval
from app.api.schemas.retrieve import RetrieveManifest, RetrieveRequest, bundle_to_model
from app.config.manager import ConfigManager
from app.embed.client import EmbeddingClient
from app.facts.metric_dict import by_code
from app.facts.models import PeriodType, Scope
from app.rag.lexical import LEXICAL_RULE_VERSION
from app.rag.query_analysis import match_query_metrics
from app.rag.source_eligibility import SOURCE_ELIGIBILITY_POLICY
from app.rerank.client import RerankClient
from scripts.p3_calc_adapter import adapt_calculation
from scripts.p3_evidence_match import (
    MatchCandidate,
    SourceCatalog,
    SourceReference,
    SourceUnit,
    covers,
)
from scripts.p3_gold_contract import (
    Case,
    FactTruth,
    FinancialIdentity,
    Locator,
    Source,
    canonical_sha256,
    content_sha256,
    load_gold,
    normalize_quote,
)
from scripts.p3_public_binding import contains_box, unique_subquote
from scripts.p3_public_corpus import inventory, runtime_dsn, snapshot, verified_bytes
from scripts.p3_public_negatives import PROPOSALS
from scripts.p3_split_gold import write_new


def percentile95(values: list[float]) -> float:
    if not values or any(not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("invalid_actual_latencies")
    return sorted(values)[math.ceil(len(values) * 0.95) - 1]


def candidate_code(recipe: dict[str, Any]) -> dict[str, Any]:
    """语料生产版本保持原始收据；检索候选单独绑定实际文件摘要。

    仅检索层及 retrieve 的 API 可以不同，其余 app 文件新增/改动/删除都拒绝。
    不通过伪造新 parser_version 消除原生产版本差异。
    """
    if canonical_sha256(recipe["code_files"]) != recipe["code_sha256"]:
        raise ValueError("production_code_receipt_hash_mismatch")
    current = {
        p.relative_to(ROOT).as_posix(): content_sha256(p.read_bytes())
        for p in sorted((ROOT / "backend/app").rglob("*.py"))
    }
    produced = {n: h for n, h in recipe["code_files"].items() if n.startswith("backend/app/")}
    changed = sorted(
        n for n in current.keys() | produced.keys() if current.get(n) != produced.get(n)
    )
    for name in changed:
        if not (
            name.startswith("backend/app/rag/")
            or name
            in {
                "backend/app/api/routers/retrieve.py",
                "backend/app/api/schemas/retrieve.py",
            }
        ):
            raise ValueError("ingestion_dependency_changed_since_production")
    if recipe["dependency_lock_sha256"] != content_sha256((ROOT / "backend/uv.lock").read_bytes()):
        raise ValueError("production_dependency_lock_changed")
    return {
        "code_sha256": canonical_sha256(current),
        "code_files": current,
        "changed_from_producer": changed,
    }


def public_target_metric(case: Case) -> str | None:
    """原始注释记录的是输入身份；派生指标以问句主指标为准，不把输入当目标。

    不消费期望路由或答案值，仍由生产词表确定目标。
    """
    codes = match_query_metrics(case.query)
    metric = by_code(codes[0]) if codes else None
    if metric is not None and metric.is_computed:
        return metric.code
    return case.financial_identities[0].metric_code if case.financial_identities else None


def locator_covers(actual: dict[str, Any], expected: Locator) -> bool:
    if expected.kind == "html_anchor":
        return bool(actual["source_anchor"] == expected.source_anchor)
    if expected.page is not None and (
        actual["page_no"] != expected.page or not contains_box(actual["bbox"], expected.bbox)
    ):
        return False
    if expected.kind == "table_cell":
        return (actual["table_ordinal"], actual["row_idx"], actual["col_idx"]) == (
            expected.table_ordinal,
            expected.row,
            expected.col,
        )
    return expected.page is not None


class ActualAdapter:
    def __init__(
        self,
        catalog: SourceCatalog,
        conn: Any,
        parser_version: str,
        unit_bindings: dict[str, Any] | None = None,
    ) -> None:
        self.catalog, self.parser_version = catalog, parser_version
        self.documents = {
            r["file_hash"]: r
            for r in conn.execute("SELECT doc_id::text,file_hash,version FROM documents").fetchall()
        }
        self.document_ids = {d.source_sha256: d.document_id for d in catalog.documents}
        self.rows = {
            str(r["fact_id"]): r
            for r in conn.execute(
                "SELECT f.*,e.cik,e.ticker,e.market,c.raw_text,c.bbox,c.page_no,c.header_path,"
                "d.file_hash,t.doc_id::text FROM facts f JOIN entities e USING(entity_id) "
                "JOIN table_cells c ON c.cell_id=f.source_cell_id JOIN tables t USING(table_id) "
                "JOIN documents d ON d.doc_id=t.doc_id"
            ).fetchall()
        }
        self.relocated: dict[str, dict[str, Any]] = {}
        index = {u.key: u for u in catalog.units}
        for key, binding in (unit_bindings or {}).get("matched", {}).items():
            if binding["mapping_kind"] != "exact_original_geometry_relocation":
                continue
            unit = index[key]
            frozen = binding["cell"]
            current = conn.execute(
                "SELECT c.cell_id::text,c.raw_text,c.bbox,c.page_no,c.row_idx,c.col_idx,"
                "t.ordinal,d.file_hash FROM table_cells c JOIN tables t USING(table_id) "
                "JOIN documents d ON d.doc_id=t.doc_id WHERE c.cell_id=%s",
                (frozen["cell_id"],),
            ).fetchone()
            keys = (
                "cell_id",
                "raw_text",
                "bbox",
                "page_no",
                "row_idx",
                "col_idx",
                "ordinal",
            )
            if current is None or any(current[k] != frozen[k] for k in keys):
                raise ValueError("verified_source_relocation_drift")
            if (
                current["file_hash"] != unit.source_sha256
                or current["page_no"] != unit.locator.page
                or current["bbox"] != unit.locator.bbox
                or normalize_quote(current["raw_text"]) != normalize_quote(unit.quote)
            ):
                raise ValueError("source_relocation_original_geometry_or_quote_mismatch")
            self.relocated[key] = current

    def location_matches(self, actual: dict[str, Any], unit: SourceUnit) -> bool:
        if locator_covers(actual, unit.locator):
            return True
        mapped = self.relocated.get(unit.key)
        return bool(
            mapped
            and (actual["page_no"], actual["bbox"]) == (mapped["page_no"], mapped["bbox"])
            and (actual["table_ordinal"], actual["row_idx"], actual["col_idx"])
            == (mapped["ordinal"], mapped["row_idx"], mapped["col_idx"])
        )

    def references(self, item: dict[str, Any]) -> list[SourceReference]:
        found = {}
        for fragment in item["source_fragments"]:
            doc = self.documents.get(fragment["document_hash"])
            if doc is None or (
                fragment["doc_id"],
                fragment["source_version"],
                fragment["parser_version"],
            ) != (
                doc["doc_id"],
                doc["version"],
                self.parser_version,
            ):
                continue
            quote = normalize_quote(fragment["quote"])
            if fragment["quote_normalized"] != quote or fragment["quote_hash"] != content_sha256(
                quote.encode("utf-8")
            ):
                continue
            for unit in self.catalog.units:
                if unit.source_sha256 != fragment["document_hash"]:
                    continue
                part = unique_subquote(fragment["quote"], unit.quote)
                if part is None or not any(
                    self.location_matches(loc, unit) for loc in fragment["locators"]
                ):
                    continue
                found[unit.key] = SourceReference(unit_key=unit.key, quote=part)
        return list(found.values())

    def fact(self, item: dict[str, Any]) -> FactTruth:
        row = self.rows[item["fact_id"]]
        identity = FinancialIdentity(
            document_id=self.document_ids[row["file_hash"]],
            entity_key=row["cik"] if row["market"] == "SEC" else row["ticker"],
            metric_code=row["metric_code"],
            scope=row["scope"],
            period_type=row["period_type"],
            period_start=str(row["period_start"]) if row["period_start"] is not None else None,
            period_end=str(row["period_end"]),
            unit=row["unit"],
            scale=row["scale"],
            currency=row["currency"],
            authority=row["source_authority"],
        )
        for key in (
            "metric_code",
            "scope",
            "period_type",
            "period_start",
            "period_end",
            "unit",
            "scale",
            "currency",
        ):
            if item[key] != getattr(identity, key):
                raise ValueError("returned_fact_identity_drift")
        if item["entity_id"] != str(row["entity_id"]) or Decimal(item["value"]) != row["value_num"]:
            raise ValueError("returned_fact_entity_or_value_drift")
        quote = row["raw_text"]
        # 来源描述从已经交付并核验的原格/表头重建；不使用题目答案或期望值。
        # header_path 含 ASSETS 等分类层级，不能直接拼成期间原文。
        units = {ref.unit_key for ref in self.references(item)}
        delivered = [u for u in self.catalog.units if u.key in units]
        primary = item["source_fragments"][0]
        original_sources = []
        for cell in delivered:
            if (
                cell.locator.kind != "table_cell"
                or cell.is_header
                or normalize_quote(cell.quote) != normalize_quote(row["raw_text"])
                or not any(self.location_matches(loc, cell) for loc in primary["locators"])
            ):
                continue
            # 原页字形上下文也必须已实际交付；通过冻结 cell/context 关系
            # 重建来源描述，不用事实元数据猜原文表头。
            contexts = [c for c in self.catalog.contexts if c.cell_key == cell.key]
            for relation in contexts:
                index = {u.key: u for u in delivered}
                if not all(
                    k in index for k in relation.row_label_keys + relation.period_header_keys
                ):
                    continue
                original_sources.append(
                    Source(
                        document_id=identity.document_id,
                        source_sha256=cell.source_sha256,
                        locator=cell.locator,
                        quote=cell.quote,
                        quote_sha256=cell.quote_sha256,
                        normalization_version="quote-norm-v1",
                        row_label=relation.row_label_joiner.join(
                            index[k].quote for k in relation.row_label_keys
                        ),
                        period_header=relation.period_header_joiner.join(
                            index[k].quote for k in relation.period_header_keys
                        ),
                    )
                )
            if contexts:
                continue  # 有冻结的组成关系时，不再把单个部件伪装成完整标签。
            same_table = [
                u
                for u in delivered
                if u.document_id == cell.document_id
                and u.locator.kind == "table_cell"
                and u.locator.table_ordinal == cell.locator.table_ordinal
            ]
            labels = [
                u
                for u in same_table
                if not u.is_header
                and u.locator.row is not None
                and cell.locator.row is not None
                and u.locator.row <= cell.locator.row < u.locator.row + u.row_span
                and u.locator.col is not None
                and cell.locator.col is not None
                and u.locator.col < cell.locator.col
            ]
            if labels:
                # 行标签取实际最左格，不把左侧另一期间的数字当作标签。
                left_col = min(u.locator.col for u in labels if u.locator.col is not None)
                labels = [u for u in labels if u.locator.col == left_col]
            headers = [
                u
                for u in same_table
                if u.is_header
                and u.locator.row is not None
                and cell.locator.row is not None
                and u.locator.row < cell.locator.row
                and u.locator.col is not None
                and cell.locator.col is not None
                and u.locator.col <= cell.locator.col < u.locator.col + u.col_span
            ]
            for label in labels:
                for header in headers:
                    original_sources.append(
                        Source(
                            document_id=identity.document_id,
                            source_sha256=cell.source_sha256,
                            locator=cell.locator,
                            quote=cell.quote,
                            quote_sha256=cell.quote_sha256,
                            normalization_version="quote-norm-v1",
                            row_label=label.quote,
                            period_header=header.quote,
                        )
                    )
        if not original_sources:
            # 只在实际交付原文无法恢复表头时回落元数据；空标签继续拒绝。
            # 不能在回读原件前因空 header_path 提前丢掉真实来源。
            original_sources.append(
                Source(
                    document_id=identity.document_id,
                    source_sha256=row["file_hash"],
                    locator=Locator(
                        kind="table_cell",
                        source_anchor=None,
                        page=row["page_no"],
                        bbox=row["bbox"],
                        table_ordinal=row["source_table_ordinal"],
                        row=row["source_row"],
                        col=row["source_col"],
                    ),
                    quote=quote,
                    quote_sha256=content_sha256(normalize_quote(quote).encode()),
                    normalization_version="quote-norm-v1",
                    row_label=row["label"],
                    period_header=" | ".join(row["header_path"] or []),
                )
            )
        return FactTruth(identity=identity, value=str(row["value_num"]), sources=original_sources)

    def candidate(
        self,
        item: dict[str, Any],
        *,
        delivered_items: list[dict[str, Any]] | None = None,
    ) -> MatchCandidate:
        refs = self.references(item)
        if not refs:
            raise ValueError("no_returned_original_quote_and_locator_match")
        calculation = None
        if item["source_type"] == "calc":
            ids = item.get("input_fact_ids", [])
            if not isinstance(ids, list) or any(not isinstance(k, str) for k in ids):
                raise ValueError("returned_calculation_input_ids_invalid")
            inputs = {}
            fragments = {canonical_sha256(f) for f in item["source_fragments"]}
            for fact_id in ids:
                found = [
                    f
                    for f in delivered_items or []
                    if f["source_type"] == "fact" and f["fact_id"] == fact_id
                ]
                if len(found) != 1 or found[0]["value_source_tier"] != "committed_fact":
                    raise ValueError("returned_calculation_input_not_uniquely_delivered")
                row = self.rows[fact_id]
                if row["period_precision"] != "exact" or row["superseded_by"] is not None:
                    raise ValueError("returned_calculation_input_not_eligible")
                if row["xbrl_agreement"] == "mismatch":
                    raise ValueError("returned_calculation_input_authority_mismatch")
                if not {canonical_sha256(f) for f in found[0]["source_fragments"]} <= fragments:
                    raise ValueError("returned_calculation_input_source_not_delivered")
                inputs[fact_id] = self.fact(found[0])
            calculation = adapt_calculation(item, inputs)
        return MatchCandidate(
            candidate_id=item["evidence_id"],
            catalog_sha256=self.catalog.fingerprint,
            parser_version=self.catalog.parser_version,
            locator_version="locator-v1",
            normalization_version="quote-norm-v1",
            space=item["source_type"],
            table_kind=item["table_kind"] if item["source_type"] == "table" else None,
            references=refs,
            fact=self.fact(item) if item["source_type"] == "fact" else None,
            calculation=calculation,
        )

    def score(self, case: Case, bundle: dict[str, Any]) -> dict[str, Any]:
        groups: set[str] = set()
        candidates = []
        identity_slots: set[str] = set()
        for item in bundle["items"]:
            if item["source_type"] == "fact":
                try:
                    fact = self.fact(item)
                    for slot in case.answer_slots or []:
                        if (
                            slot.fact
                            and fact.identity == slot.fact.identity
                            and Decimal(fact.value) == Decimal(slot.value)
                        ):
                            identity_slots.add(slot.slot_id)
                except (KeyError, ValueError, TypeError):
                    pass  # 下面独立候选适配仍保存具体失败原因。
            try:
                candidate = self.candidate(item, delivered_items=bundle["items"])
                adapted = True
                results = [
                    covers(candidate, g, case=case, catalog=self.catalog)
                    for g in case.evidence_groups
                ]
                hits = {r.group_id for r in results if r.hit}
                groups.update(hits)
                error = sorted({r.reason for r in results if r.reason})
            except (KeyError, ValueError, TypeError) as exc:
                adapted = False
                hits = set()
                error = [str(exc) if isinstance(exc, ValueError) else type(exc).__name__]
            candidates.append(
                {
                    "evidence_id": item["evidence_id"],
                    "source_type": item["source_type"],
                    "final_rank": item["final_rank"],
                    "adapted": adapted,
                    "matched_groups": sorted(hits),
                    "miss_reasons": error,
                }
            )
        return {
            "matched_groups": sorted(groups),
            "group_numerator": len(groups),
            "group_denominator": len(case.evidence_groups),
            "complete": len(groups) == len(case.evidence_groups),
            "fact_identity_value_slots": sorted(identity_slots),
            "fact_slot_denominator": sum(s.fact is not None for s in case.answer_slots or []),
            "candidates": candidates,
        }


async def run(output: Path, binding: Path) -> dict[str, Any]:
    sources, _ = inventory()
    before = await asyncio.to_thread(snapshot, runtime_dsn("reader"), sources=sources)
    bound_corpus = json.loads((binding / "corpus.json").read_bytes())
    if before["corpus_sha256"] != bound_corpus["corpus_sha256"]:
        raise ValueError("bound_public_corpus_drift")
    gold, digest = load_gold(
        binding / "gold.json", binding / "gold.access.json", operator="engineer"
    )
    if len(gold.cases) != 160 or any(c.split == "holdout" for c in gold.cases):
        raise ValueError("public_positive_fixed_denominator_invalid")
    proposals = json.loads(PROPOSALS.read_bytes())["proposals"]
    if len(proposals) != 42:
        raise ValueError("public_negative_fixed_denominator_invalid")
    recipe = json.loads((binding / "producer.json").read_bytes())
    candidate = candidate_code(recipe)
    config = ConfigManager()
    if not config.embedding_api_key or not config.rerank_api_key:
        raise ValueError("real_model_credentials_missing")
    options, rerank_options = config.file.embedding, config.file.rerank
    embedding = EmbeddingClient(
        base_url=config.embedding_base_url,
        api_key=config.embedding_api_key,
        model=config.embedding_model,
        dim=options.dim,
        batch_size=options.batch_size,
        timeout_s=options.timeout_s,
        max_retries=options.max_retries,
    )
    rerank = RerankClient(
        base_url=config.rerank_base_url,
        api_key=config.rerank_api_key,
        model=config.rerank_model,
        timeout_s=rerank_options.timeout_s,
        max_retries=rerank_options.max_retries,
    )
    engine = create_async_engine(runtime_dsn("reader"), connect_args={"timeout": 10})
    reader = async_sessionmaker(engine, expire_on_commit=False)
    originals = {s.document.source_sha256: verified_bytes(s) for s in sources}

    async def original_source(doc_id: UUID, source_sha256: str) -> bytes | None:
        if adapter.documents[source_sha256]["doc_id"] != str(doc_id):
            raise ValueError("public_original_source_scope_mismatch")
        return originals.get(source_sha256)

    deps = RetrievalDeps(
        session_factory=reader,
        rerank=rerank,
        embedding=embedding,
        original_source=original_source,
    )
    dsn = (
        make_url(runtime_dsn("reader"))
        .set(drivername="postgresql")
        .render_as_string(hide_password=False)
    )
    with psycopg.connect(dsn, row_factory=dict_row) as conn:
        binding_hashes = json.loads((binding / "files.sha256.json").read_bytes())
        for name in ("unit-bindings.json", "sources.json"):
            if content_sha256((binding / name).read_bytes()) != binding_hashes[name]:
                raise ValueError("source_binding_receipt_drift")
        adapter = ActualAdapter(
            SourceCatalog.model_validate_json((binding / "sources.json").read_bytes()),
            conn,
            recipe["parser_version"],
            json.loads((binding / "unit-bindings.json").read_bytes()),
        )
        entities = {
            r["file_hash"]: str(r["entity_id"])
            for r in conn.execute(
                "SELECT DISTINCT d.file_hash,f.entity_id FROM documents d "
                "JOIN tables t USING(doc_id) "
                "JOIN table_cells c USING(table_id) JOIN facts f ON f.source_cell_id=c.cell_id"
            ).fetchall()
        }
        models = conn.execute(
            "SELECT model,count(*) AS n FROM chunk_embeddings GROUP BY model"
        ).fetchall()
    if models != [{"model": config.embedding_model, "n": before["tables"]["chunks"]["rows"]}]:
        raise ValueError("real_corpus_embedding_model_or_coverage_mismatch")
    registered = {s.document.document_id: s.document for s in sources}
    requests: list[tuple[str, str, RetrieveRequest, Case | None, dict[str, Any] | None]] = []
    for case in gold.cases:
        identity = case.financial_identities[0] if case.financial_identities else None
        allowed = [
            adapter.documents[registered[d].source_sha256]["doc_id"]
            for d in case.allowed_document_ids
        ]
        body = RetrieveRequest(
            query=case.query,
            allowed_doc_ids=[UUID(d) for d in allowed],
            entity_id=UUID(entities[registered[case.document_ids[0]].source_sha256]),
            metric_code=public_target_metric(case),
            scope=Scope(identity.scope) if identity else None,
            period_start=date.fromisoformat(identity.period_start)
            if identity and identity.period_start
            else None,
            period_end=date.fromisoformat(identity.period_end) if identity else None,
            period_type=PeriodType(identity.period_type) if identity else None,
            currency=identity.currency if identity else None,
            manifest=RetrieveManifest(
                parser_version=recipe["parser_version"], evaluation_schema_frozen=False
            ),
        )
        requests.append((case.gold_id, case.split, body, case, None))
    for proposal in proposals:
        control = proposal["control"]
        docs = [registered[d] for d in control["document_ids"]]
        body = RetrieveRequest(
            query=control["query"],
            allowed_doc_ids=[UUID(adapter.documents[d.source_sha256]["doc_id"]) for d in docs],
            entity_id=UUID(entities[docs[0].source_sha256]),
            manifest=RetrieveManifest(
                parser_version=recipe["parser_version"], evaluation_schema_frozen=False
            ),
        )
        requests.append((control["control_id"], control["split"], body, None, control))
    descriptor = {
        "stage": "public_engineering_preacceptance",
        "positive_denominator": 160,
        "negative_proposal_denominator": 42,
        "bound_gold_sha256": digest,
        "corpus_sha256": before["corpus_sha256"],
        "producer_code_sha256": recipe["code_sha256"],
        "candidate_code": candidate,
        "embedding_model": config.embedding_model,
        "rerank_model": config.rerank_model,
        "config_sha256": content_sha256((ROOT / "backend/config.yaml").read_bytes()),
        "runner_sha256": content_sha256(await asyncio.to_thread(Path(__file__).read_bytes)),
        "query_parallelism": 2,
        "deadline_s": 45,
        "source_scoring": "evidence-match-v1",
        "original_source_context_policy": "verified_pdf_pages_and_html_selected_nodes_v2",
        "diagnostic_retrieval_query_policy": "explicit_disclosure_clause_v1",
        "table_source_query_policy": "literal_requested_row_label_and_scope_v1",
        "source_eligibility_policy": SOURCE_ELIGIBILITY_POLICY,
        "comparison_input_policy": "explicit_prior_metric_period_identity_v1",
        "lexical_query_rule_version": LEXICAL_RULE_VERSION,
        "approved_source_corrections": json.loads((binding / "binding.json").read_bytes()).get(
            "source_corrections"
        ),
        "positive_constraints": "explicit_annotated_entity_metric_scope_period_currency",
        "computed_metric_target": "production_query_dictionary_not_first_input_identity",
        "negative_constraints": "entity_and_allowed_documents_only",
        "formal_acceptance": False,
        "private_holdout_read": False,
    }
    write_new(output / "candidate.json", descriptor)
    semaphore = asyncio.Semaphore(2)
    completed = 0

    async def one(request: tuple) -> dict[str, Any]:
        nonlocal completed
        key, split, body, case, control = request
        async with semaphore:
            started = time.monotonic()
            result: dict[str, Any] = {
                "id": key,
                "split": split,
                "positive": case is not None,
            }
            try:
                bundle = await run_evidence_retrieval(deps, body=body, deadline=started + 45)
                actual = bundle_to_model(bundle).model_dump(mode="json")
                result.update(
                    {
                        "status": "executed",
                        "bundle": actual,
                        "latency_ms": round((time.monotonic() - started) * 1000, 3),
                    }
                )
                if case is not None:
                    result["score"] = adapter.score(case, actual)
                    result["live_binding_complete"] = case.binding.state == "bound"
                else:
                    result["category"] = control["category"]
                    result["expected_sufficiency"] = control["expected_sufficiency"]
                    result["expected_status_matched"] = (
                        actual["sufficiency"] == control["expected_sufficiency"]
                    )
                    result["no_numeric_answer"] = len(actual["answer_slots"]) == 0
            except Exception as exc:  # noqa: BLE001 — 驱动/API 异常可能含凭证。
                result.update(
                    {
                        "status": "execution_error",
                        "error_type": type(exc).__name__,
                        "latency_ms": round((time.monotonic() - started) * 1000, 3),
                    }
                )
            write_new(output / "queries" / (key + ".json"), result)
            completed += 1
            if completed % 10 == 0:
                print(
                    json.dumps(
                        {
                            "status": "public_preaccept_progress",
                            "completed": completed,
                            "total": 202,
                        }
                    ),
                    flush=True,
                )
            return result

    try:
        results = await asyncio.gather(*(one(r) for r in requests))
    finally:
        await embedding.close()
        await rerank.close()
        await engine.dispose()
    after = await asyncio.to_thread(snapshot, runtime_dsn("reader"), sources=sources)
    for source in sources:
        verified_bytes(source)
    if before["corpus_sha256"] != after["corpus_sha256"]:
        raise ValueError("public_corpus_changed_during_preacceptance")
    positives = [r for r in results if r["positive"]]
    negatives = [r for r in results if not r["positive"]]
    executed = [r for r in results if r["status"] == "executed"]
    summary = {
        **descriptor,
        "status": "public_preacceptance_measured",
        "executed": len(executed),
        "execution_errors": len(results) - len(executed),
        "complete_positive_source_groups": sum(
            r.get("score", {}).get("complete", False) for r in positives
        ),
        "source_group_numerator": sum(
            r.get("score", {}).get("group_numerator", 0) for r in positives
        ),
        "source_group_denominator": sum(len(c.evidence_groups) for c in gold.cases),
        "fact_identity_value_numerator": sum(
            len(r.get("score", {}).get("fact_identity_value_slots", [])) for r in positives
        ),
        "fact_slot_denominator": sum(
            s.fact is not None for c in gold.cases for s in c.answer_slots or []
        ),
        "negative_expected_status_matches": sum(
            r.get("expected_status_matched", False) for r in negatives
        ),
        "negative_no_numeric_answer": sum(r.get("no_numeric_answer", False) for r in negatives),
        "negative_numeric_answers": [
            r["id"] for r in negatives if r.get("bundle", {}).get("answer_slots")
        ],
        "sufficiency_counts": dict(Counter(r["bundle"]["sufficiency"] for r in executed)),
        "health_counts": dict(Counter(r["bundle"]["retrieval_health"] for r in executed)),
        "latency_p95_ms": percentile95([r["latency_ms"] for r in results]),
        "failed_requests": [
            {"id": r["id"], "error_type": r["error_type"]}
            for r in results
            if r["status"] != "executed"
        ],
        "protocol_adopted": False,
        "calibration_frozen": False,
    }
    write_new(output / "corpus-after.json", after)
    write_new(output / "summary.json", summary)
    write_new(
        output / "result-files.sha256.json",
        {
            p.relative_to(output).as_posix(): content_sha256(p.read_bytes())
            for p in sorted((output / "queries").glob("*.json"))
        },
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--binding", type=Path, required=True)
    args = parser.parse_args()
    try:
        args.output.mkdir(parents=True, exist_ok=False)
        result = asyncio.run(run(args.output, args.binding))
    except Exception as exc:  # noqa: BLE001 — 不回显凭证。
        print(
            json.dumps(
                {
                    "status": "public_preacceptance_failed",
                    "error_type": type(exc).__name__,
                    "formal_acceptance": False,
                }
            )
        )
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
