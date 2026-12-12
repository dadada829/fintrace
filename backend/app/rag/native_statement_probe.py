"""Prove an amount in the original PDF of an admitted A-share report."""

from __future__ import annotations

import time
from collections.abc import Sequence
from datetime import date
from functools import partial
from uuid import NAMESPACE_URL, uuid5

from anyio import BrokenWorkerProcess, CapacityLimiter, fail_after, to_process
from sqlalchemy.exc import SQLAlchemyError

from app.config.models import AShareReport
from app.facts.metric_dict import A_SHARE_BASE_METRICS, by_code
from app.facts.models import MetricDef, PeriodType, Scope
from app.ingest.normalize import CNY_AMOUNT_UNITS_BY_SCALE, parse_number
from app.observability.logging import get_logger
from app.rag.cell_locator import pdf_cell_key
from app.rag.evaluation import EvidenceItem, NativeStatementAudit, SourceType, ValueSourceTier
from app.rag.facts_scope import ScopedFactView
from app.rag.hydration import (
    QUOTE_NORMALIZATION_VERSION,
    OriginalSourceLoader,
    SourceFragment,
    SourceLocator,
    normalize_quote,
    quote_hash,
)
from app.rag.models import (
    ANNUAL_YOY_FORMULA,
    ComparisonKind,
    Intent,
    ParsedQuery,
    annual_comparison_value,
)
from app.rag.native_statement import (
    AmountWitness,
    CoveredStatement,
    ScanFailure,
    initialize_pdf_worker,
    scan_statement,
)
from app.rag.numeric_requests import numeric_request_gap
from app.rag.original_pdf import OriginalPdfRegion

_SCAN_LIMITER = CapacityLimiter(1)
_SCAN_BUDGET_S = 4.0
_FALLBACK_BUDGET_S = 8.0
_RESPONSE_RESERVE_S = 0.1
_logger = get_logger(__name__)


async def prepare_native_statement_worker() -> None:
    """Start the bounded PDF worker before the application accepts requests."""
    try:
        with fail_after(_FALLBACK_BUDGET_S):
            await to_process.run_sync(
                initialize_pdf_worker, cancellable=True, limiter=_SCAN_LIMITER
            )
    except (BrokenWorkerProcess, NotImplementedError, OSError, TimeoutError) as exc:
        # A failed startup attempt leaves normal deadline-bound execution available.
        _logger.warning(
            "native_statement_worker_startup_failed", extra={"error": type(exc).__name__}
        )


async def observe_native_statement(
    report: AShareReport,
    parsed: ParsedQuery,
    load_source: OriginalSourceLoader | None,
    *,
    deadline: float,
    for_publication: bool = False,
    comparison_facts: Sequence[ScopedFactView] | None = None,
) -> NativeStatementAudit | None:
    constraints = parsed.constraints
    period = constraints.period
    metric = by_code(constraints.metric_code or "")
    comparison = parsed.comparison
    annual_pair = (
        comparison_facts is not None
        and for_publication
        and parsed.intent is Intent.COMPUTE
        and parsed.a_share_annual_yoy
        and comparison is not None
        and comparison.kind is ComparisonKind.YOY
        and comparison.output in {"delta", "rate"}
    )
    if (
        (not annual_pair and (parsed.intent is not Intent.FACT_QUERY or comparison is not None))
        or parsed.unsupported_expression
        or constraints.allowed_doc_ids != {report.doc_id}
        or constraints.entity_id != report.entity_id
        or constraints.scope is not Scope.CONSOLIDATED
        or constraints.currency != "CNY"
        or metric is None
        or metric.code not in A_SHARE_BASE_METRICS
        or period is None
        or (period.period_end.month, period.period_end.day) != (12, 31)
        or period.period_type not in {None, metric.period_type}
        or (
            period.period_start is not None
            and (
                metric.period_type is not PeriodType.DURATION
                or period.period_start != date(period.period_end.year, 1, 1)
            )
        )
    ):
        return None

    receipt: dict[str, object] = {
        "schema_version": "native-statement-audit-v1",
        "doc_id": str(report.doc_id),
        "document_hash": report.sha256,
        "source_version": report.source_version,
        "parser_version": report.parser_version,
        "locator_version": report.locator_version,
        "entity_id": str(report.entity_id),
        "metric_code": metric.code,
        "statement": metric.statement.value,
        "period_end": period.period_end.isoformat(),
        "scope": Scope.CONSOLIDATED.value,
    }
    scan_cap = _FALLBACK_BUDGET_S if for_publication else _SCAN_BUDGET_S
    budget = min(scan_cap, deadline - time.monotonic() - _RESPONSE_RESERVE_S)
    if budget <= 0:
        return NativeStatementAudit("audit_budget_exhausted", receipt)
    try:
        with fail_after(budget):
            data = await load_source(report.doc_id, report.sha256) if load_source else None
            if data is None:
                return NativeStatementAudit("original_source_unavailable", receipt)
            scan = await to_process.run_sync(
                partial(scan_statement, digest=report.sha256, kind=metric.statement.value),
                data,
                cancellable=True,
                limiter=_SCAN_LIMITER,
            )
    except TimeoutError:
        return NativeStatementAudit("audit_budget_exhausted", receipt)
    except (BrokenWorkerProcess, NotImplementedError, OSError, SQLAlchemyError):
        return NativeStatementAudit("audit_unavailable", receipt)
    if isinstance(scan, ScanFailure):
        return NativeStatementAudit(
            "scan_incomplete", {**receipt, "reason": scan.reason, "page_no": scan.page}
        )
    if scan.years[0] != report.fiscal_year:
        return NativeStatementAudit("report_fiscal_year_mismatch", receipt)

    decision = scan.inspect(metric.aliases, period.period_end.year)
    receipt.update(
        statement_pages=scan.grid_pages,
        statement_start={"page_no": scan.heading.page_no, "bbox": scan.heading.bbox},
        next_statement={"page_no": scan.next_boundary.page_no, "bbox": scan.next_boundary.bbox},
        period_witness={"page_no": scan.period_witness.page_no, "bbox": scan.period_witness.bbox},
        currency_witness={
            "page_no": scan.currency_witness.page_no,
            "bbox": scan.currency_witness.bbox,
        },
        currency="CNY",
        scale=scan.scale,
    )
    if scan.period_report_title_witness is not None:
        receipt["period_support"] = [
            {"page_no": region.page_no, "bbox": region.bbox}
            for region in (scan.period_report_title_witness, *scan.period_support)
        ]
    if scan.opening_balance_witnesses and period.period_end.year == scan.years[1]:
        receipt["opening_balance_witnesses"] = [
            {"page_no": region.page_no, "bbox": region.bbox}
            for region in scan.opening_balance_witnesses
        ]
    if scan.currency_support:
        receipt["currency_support"] = [
            {"page_no": region.page_no, "bbox": region.bbox} for region in scan.currency_support
        ]
    if scan.continuation_witnesses:
        receipt["continuation_witnesses"] = [
            {"page_no": region.page_no, "bbox": region.bbox}
            for region in scan.continuation_witnesses
        ]
    if annual_pair and comparison_facts is not None:
        return _native_annual_comparison(report, parsed, metric, scan, receipt, comparison_facts)
    request_gap = None
    item = None
    if decision.status == "unique_native_cell":
        (amount,) = decision.cells
        receipt["amount_locator"] = {"page_no": amount.page, "bbox": amount.bbox}
        receipt["label_locators"] = [
            {"page_no": fragment.page_no, "bbox": fragment.bbox}
            for fragment in decision.label_fragments
        ]
        if for_publication:
            request_gap = numeric_request_gap(parsed, scale=scan.scale, currency="CNY")
            if request_gap is None:
                item = _native_amount_item(
                    report, metric, period.period_end, scan.scale, amount, decision.label_fragments
                )
    return NativeStatementAudit(decision.status, receipt, item, request_gap)


def _native_annual_comparison(
    report: AShareReport,
    parsed: ParsedQuery,
    metric: MetricDef,
    scan: CoveredStatement,
    receipt: dict[str, object],
    facts: Sequence[ScopedFactView],
) -> NativeStatementAudit:
    comparison = parsed.comparison
    period = parsed.constraints.period
    base = comparison.base_period if comparison else None
    if (
        comparison is None
        or period is None
        or base is None
        or scan.years != (period.period_end.year, base.period_end.year)
        or scan.years != (report.fiscal_year, report.fiscal_year - 1)
        or base.period_end != date(scan.years[1], 12, 31)
        or base.period_type != metric.period_type
        or base.period_start
        != (date(scan.years[1], 1, 1) if metric.period_type is PeriodType.DURATION else None)
    ):
        return NativeStatementAudit("unproven_annual_pair", receipt)
    items: list[EvidenceItem] = []
    for window in (period, base):
        decision = scan.inspect(metric.aliases, window.period_end.year)
        if decision.status != "unique_native_cell":
            return NativeStatementAudit(decision.status, receipt)
        (amount,) = decision.cells
        one = _native_amount_item(
            report,
            metric,
            window.period_end,
            scan.scale,
            amount,
            decision.label_fragments,
        )
        if one is None:
            return NativeStatementAudit("unproven_annual_pair", receipt)
        if any(
            old.period_end == one.period_end
            and (old.scaled_value != one.scaled_value or old.fact.xbrl_agreement == "mismatch")
            for old in facts
        ):
            return NativeStatementAudit("conflicting_amounts", receipt)
        items.append(one)
    current, prior = items
    if current.value is None or prior.value is None or current.evidence_id == prior.evidence_id:
        return NativeStatementAudit("unproven_annual_pair", receipt)
    delta = comparison.output == "delta"
    value = annual_comparison_value(current.value, prior.value, delta=delta)
    if value is None:
        return NativeStatementAudit("non_positive_base", receipt)
    formula = "current - base" if delta else ANNUAL_YOY_FORMULA
    calc = EvidenceItem(
        evidence_id=uuid5(NAMESPACE_URL, f"{current.evidence_id}/{prior.evidence_id}/{formula}"),
        source_type=SourceType.CALC,
        source_fragments=(*current.source_fragments, *prior.source_fragments),
        value=value,
        unit=current.unit if delta else "ratio",
        scale=current.scale if delta else 1,
        currency=current.currency if delta else None,
        value_source_tier=ValueSourceTier.DETERMINISTIC_CALC,
        calc_formula=formula,
        input_evidence_ids=(current.evidence_id, prior.evidence_id),
        entity_id=report.entity_id,
        metric_code=metric.code,
        scope=current.scope,
        period_type=current.period_type,
        period_start=current.period_start,
        period_end=current.period_end,
        label=metric.name_cn,
    )
    receipt["comparison_locators"] = [item.numeric_cell_locator for item in items]
    return NativeStatementAudit(
        "unique_native_comparison",
        receipt,
        calc,
        comparison_inputs=tuple(items),
    )


def _native_amount_item(
    report: AShareReport,
    metric: MetricDef,
    period_end: date,
    scale: int,
    amount: AmountWitness,
    labels: tuple[OriginalPdfRegion, ...],
) -> EvidenceItem | None:
    key = pdf_cell_key(amount.page, amount.bbox)
    value = parse_number(amount.raw)
    if key is None or value is None:
        return None

    def fragment(page: int, bbox: tuple[float, float, float, float], quote: str) -> SourceFragment:
        normalized = normalize_quote(quote)
        return SourceFragment(
            doc_id=report.doc_id,
            document_hash=report.sha256,
            source_version=report.source_version,
            parser_version=report.parser_version,
            locator_version=report.locator_version,
            quote_normalization_version=QUOTE_NORMALIZATION_VERSION,
            quote=quote,
            quote_normalized=normalized,
            quote_hash=quote_hash(normalized),
            locators=(SourceLocator(page_no=page, bbox=list(bbox)),),
        )

    return EvidenceItem(
        evidence_id=uuid5(
            NAMESPACE_URL, f"{report.doc_id}/{report.sha256}/{report.source_version}/{key}"
        ),
        source_type=SourceType.TABLE,
        source_fragments=(
            fragment(amount.page, amount.bbox, amount.raw),
            *(fragment(label.page_no, label.bbox, label.quote) for label in labels),
        ),
        value=value,
        unit=CNY_AMOUNT_UNITS_BY_SCALE[scale],
        scale=scale,
        currency="CNY",
        value_source_tier=ValueSourceTier.TABLE_CELL,
        numeric_cell_locator=key,
        table_kind="row",
        entity_id=report.entity_id,
        metric_code=metric.code,
        scope=Scope.CONSOLIDATED.value,
        period_type=metric.period_type.value,
        period_start=date(period_end.year, 1, 1)
        if metric.period_type is PeriodType.DURATION
        else None,
        period_end=period_end,
        label=metric.name_cn,
    )
