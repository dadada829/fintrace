"""上传问答的原文选择：每段独立寻址，模型输入与展示复用同一原文。"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.api.schemas.retrieve import EvidenceBundleModel, SourceFragmentModel


@dataclass(frozen=True)
class QuoteOption:
    option_id: str
    evidence_id: str
    fragment: SourceFragmentModel


def quote_options(bundle: EvidenceBundleModel) -> list[QuoteOption]:
    return [
        QuoteOption(f"quote-{item_index}-{fragment_index}", item.evidence_id, fragment)
        for item_index, item in enumerate(bundle.items[:10])
        for fragment_index, fragment in enumerate(item.source_fragments)
        if fragment.quote.strip() and fragment.locators
    ]


def local_quote_selection(bundle: EvidenceBundleModel) -> list[str]:
    """供应商关闭时按问题词项选择原文；仅排序，不改变充分性资格。"""
    terms = set(re.findall(r"[a-z0-9]{2,}|[\u4e00-\u9fff]", bundle.query.casefold()))
    options = quote_options(bundle)
    ranked = sorted(
        options,
        key=lambda option: -sum(term in option.fragment.quote.casefold() for term in terms),
    )
    return [option.option_id for option in ranked[:3]]
