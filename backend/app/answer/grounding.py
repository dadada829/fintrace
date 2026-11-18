"""只冻结实际参与覆盖核验的选段；不新增检索或扩展来源集合。"""

import json
from typing import Any

from app.answer.contracts import GroundingContext, GroundingQuote
from app.api.product_quotes import QuoteDecision, _matches_witness, coverage_quote_options
from app.api.schemas.retrieve import EvidenceBundleModel


class GroundingUnavailableError(ValueError):
    """生成所需的请求内见证或来源身份不完整。"""


def build_grounding(
    bundle: EvidenceBundleModel,
    decision: QuoteDecision,
    citations: list[dict[str, Any]],
    sources: list[dict[str, Any]],
    *,
    disclosure_only: bool = False,
) -> GroundingContext:
    if (
        decision.coverage != "complete"
        or not decision.ids
        or len(set(decision.ids)) != len(decision.ids)
        or not bundle.requirements
        or len(bundle.requirements) > 32
        or any(not r.satisfied for r in bundle.requirements)
        or len(citations) != len(sources)
    ):
        raise GroundingUnavailableError("生成缺少完整需求或覆盖见证")
    legal = {
        option.option_id: option
        for option in coverage_quote_options(bundle, disclosure_only=disclosure_only)
    }
    sent = {option.option_id: option for option in decision.sent_options}
    if len(sent) != len(decision.sent_options) or any(
        legal.get(key) != option for key, option in sent.items()
    ):
        raise GroundingUnavailableError("覆盖输入与当前证据包不一致")
    quotes = []
    used_sources = set()
    for key in decision.ids:
        option = sent.get(key)
        witnesses = tuple(span for ref, span in decision.witnesses if ref == key)
        if (
            option is None
            or not witnesses
            or any(
                not span.strip() or not _matches_witness(span, option.fragment.quote)
                for span in witnesses
            )
        ):
            raise GroundingUnavailableError("选段未参与覆盖核验或缺少逐字见证")
        fragment = option.fragment.model_dump(mode="json")
        matches = [
            source
            for citation, source in zip(citations, sources, strict=True)
            if citation["evidence_id"] == option.evidence_id
            and all(citation.get(field) == value for field, value in fragment.items())
        ]
        if len(matches) != 1:
            raise GroundingUnavailableError("选段没有唯一的已核验来源")
        source_ref = matches[0]["source_ref"]
        used_sources.add(source_ref)
        quotes.append(
            GroundingQuote(
                key,
                option.evidence_id,
                option.fragment.quote,
                witnesses,
                source_ref,
                option.fragment.model_dump_json(),
            )
        )
    if used_sources != {source["source_ref"] for source in sources}:
        raise GroundingUnavailableError("生成来源集合与覆盖选段不一致")
    limitations = list(dict.fromkeys(bundle.warnings))
    if bundle.retrieval_health == "degraded":
        limitations.append("本次检索存在降级，回答仅依据当前已核验原文。")
    return GroundingContext(
        bundle.bundle_id,
        bundle.query,
        json.dumps(bundle.constraints, ensure_ascii=False, sort_keys=True),
        tuple((f"R{index:02}", r.detail) for index, r in enumerate(bundle.requirements, 1)),
        tuple(quotes),
        tuple((f"L{index:02}", text) for index, text in enumerate(limitations, 1)),
    )
