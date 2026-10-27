"""通道 B：模型只能建议指标与原表坐标，事实值从原格读取。"""

from __future__ import annotations

import json
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.facts.authority import table_authority
from app.facts.extractor import resolve_column_scopes
from app.facts.metric_dict import all_metrics, by_code, match_metric
from app.facts.models import (
    ExtractionGap,
    ExtractorKind,
    FactCandidate,
    PeriodPrecision,
    Scope,
    UnitSource,
)
from app.facts.pdf_guard import pdf_row_error, pdf_value_error
from app.facts.source_semantics import (
    metric_source_reason,
    qualified_metric_code,
    source_metric_contexts,
    source_row_label,
)
from app.ingest.models import Extractor, TableData
from app.ingest.normalize import parse_number
from app.ingest.periods import detect_period_columns
from app.llm.client import LLMClient


class MetricSuggestion(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    metric_code: str
    row: int = Field(ge=0)
    col: int = Field(ge=0)


class SuggestionBatch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    suggestions: list[MetricSuggestion] = Field(max_length=150)


def ground_suggestions(
    table: TableData, suggestions: SuggestionBatch, *, scope: Scope | None
) -> tuple[list[FactCandidate], list[ExtractionGap]]:
    periods = detect_period_columns(table)
    column_scopes = resolve_column_scopes(table, scope)
    metric_contexts = source_metric_contexts(table)
    candidates: list[FactCandidate] = []
    gaps: list[ExtractionGap] = []
    for suggestion in suggestions.suggestions:
        metric = by_code(suggestion.metric_code)
        reason = None
        if table.context_error or (
            table.extractor in {Extractor.PDF_LINES, Extractor.PDF_TEXT}
            and table.quality.is_low_quality
        ):
            reason = table.context_error or "LLM 补充表未通过质量闸门"
        elif metric is None or metric.is_computed or metric.statement != table.statement_kind:
            reason = "LLM 指标代码未知、为计算指标或报表类型不符"
        elif (
            suggestion.row < table.header_rows
            or suggestion.row >= table.n_rows
            or suggestion.col >= len(table.grid[suggestion.row])
        ):
            reason = "LLM 坐标越界或指向表头"
        elif suggestion.col not in periods:
            reason = "LLM 坐标没有确定性期间映射"
        elif column_scopes.get(suggestion.col) is None or table.unit is None or table.scale is None:
            reason = "LLM 补充缺少确定性口径"
        elif parse_number(table.grid[suggestion.row][suggestion.col]) is None:
            reason = "LLM 坐标原格不是独立数值"
        elif metric is not None:
            label = source_row_label(table, suggestion.row)
            context = metric_contexts.get(str(suggestion.row), {})
            reason = metric_source_reason(
                metric.code,
                label,
                table.cell_concepts.get((suggestion.row, suggestion.col), ""),
                context,
            )
            reason = (
                reason
                or pdf_value_error(table, suggestion.row, suggestion.col)
                or pdf_row_error(table, suggestion.row, metric, set(periods))
            )
            if reason is None:
                matched = match_metric(label)
                matched_code = qualified_metric_code(
                    matched.code if matched else None, label, context
                )
                from app.facts.xbrl import CONCEPT_MAP

                if matched_code != metric.code and table.cell_concepts.get(
                    (suggestion.row, suggestion.col)
                ) not in CONCEPT_MAP.get(metric.code, ()):
                    reason = "LLM 标签映射缺少词表或源格 XBRL 概念证据"
        if reason:
            gaps.append(
                ExtractionGap(suggestion.metric_code, reason, table.ordinal, suggestion.row)
            )
            continue
        if metric is None:
            raise RuntimeError("校验后指标定义缺失")
        period = periods[suggestion.col]
        per_share = metric.code in {"basic_eps", "diluted_eps"}
        candidates.append(
            FactCandidate(
                metric_code=metric.code,
                value=parse_number(table.grid[suggestion.row][suggestion.col]),
                source_table_ordinal=table.ordinal,
                source_cell=(suggestion.row, suggestion.col),
                label=table.grid[suggestion.row][table.label_column] or "",
                period_end=period.period_end,
                period_type=metric.period_type,
                period_start=period.period_start,
                scope=column_scopes.get(suggestion.col),
                unit="per_share" if per_share else table.unit,
                scale=1 if per_share else table.scale,
                currency=table.currency,
                extractor=ExtractorKind.LLM,
                confidence=Decimal("0.6"),
                period_precision=PeriodPrecision(period.precision),
                unit_source=UnitSource(table.unit_source),
                source_authority=table_authority(table),
                source_format=table.extractor.value,
                source_concept=table.cell_concepts.get((suggestion.row, suggestion.col)),
            )
        )
    return candidates, gaps


async def extract_table_llm(
    table: TableData, *, scope: Scope | None, client: LLMClient
) -> tuple[list[FactCandidate], list[ExtractionGap]]:
    if not client.configured:
        return [], [ExtractionGap("", "LLM 通道未配置，未执行补充抽取", table.ordinal)]
    if scope is None or table.statement_kind.value == "other" or not detect_period_columns(table):
        return [], [
            ExtractionGap("", "LLM 表格缺少确定性主体/报表/期间，未发起模型调用", table.ordinal)
        ]
    if table.n_rows > 150 or table.n_cols > 40:
        return [], [ExtractionGap("", "LLM 单表规模超过输入上限，需要按原坐标分批", table.ordinal)]
    prompt = json.dumps(
        {
            "metrics": {
                m.code: m.name_cn
                for m in all_metrics()
                if not m.is_computed and m.statement == table.statement_kind
            },
            "rows": [
                {
                    "row": row,
                    "cells": [{"col": col, "text": text} for col, text in enumerate(cells) if text],
                }
                for row, cells in enumerate(table.grid)
            ],
            "header_rows": table.header_rows,
            "instruction": "输出 suggestions 数组；最多建议 20 个原表数值坐标。"
            "row 和 col 必须使用输入中显式标注的原始坐标，不得对非空行列重新编号。"
            "每个坐标只能指向独立数值，不得指向标签、空格或币种符号。"
            "优先净利润、营业收入、资产总计和经营/投资/融资现金流量净额。",
        },
        ensure_ascii=False,
    )
    try:
        content = await client.structured_completion(
            prompt=prompt, schema=SuggestionBatch.model_json_schema()
        )
        suggestions = SuggestionBatch.model_validate_json(content)
    except Exception as exc:  # noqa: BLE001 -- 外部模型边界将所有失败显式转成 extraction gap
        import httpx

        detail = (
            f"HTTP {exc.response.status_code}"
            if isinstance(exc, httpx.HTTPStatusError)
            else type(exc).__name__
        )
        if type(exc) is ValueError and str(exc).startswith("LLM "):
            detail = str(exc)
        return [], [ExtractionGap("", f"LLM 结构化补充失败：{detail}", table.ordinal)]
    return ground_suggestions(table, suggestions, scope=scope)
