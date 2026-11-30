"""M2 的结构、来源、文本边界、逐论断支持及实际输出覆盖校验。"""

import re
import unicodedata

from app.answer.contracts import ClaimDraft, GroundingContext, Verification


class DraftRejectedError(ValueError):
    """供应商草稿不能作为已验证答案交付。"""


class DisclosureCoverageGapError(DraftRejectedError):
    """A well-formed verification found an unmet disclosure requirement."""


def _has_numeric_expression(text: str, *, disclosure_only: bool = False) -> bool:
    if disclosure_only:
        # Relative references and pronouns do not state a financial value.
        # The verifier still checks what they refer to and the reporting period.
        text = re.sub(
            r"(?<![零〇一二三四五六七八九十百千万亿两第])"
            r"(?:两者|二者|上一财年|前一期|任(?:意)?一时点|同一(?:会计|报告)?期间|"
            r"同一资产负债表日|二手(?=设备|车辆|商品|市场))",
            "",
            text,
        )
        # Qualitative disclosure can identify a counterparty role or the name of a measure.
        # Keep adjacent quantities and actual percentages subject to the regular check.
        text = re.sub(r"(?<=[从由往至])另?一(?:个)?(?=第三方配送中心)", "", text)
        text = re.sub(
            r"(?<![零〇一二三四五六七八九十百千万亿两第\d])第三方|百分比",
            "",
            text,
        )
    # 这些完整词中的“一”表达普通词义，不是数值或数量。
    text = re.sub(
        r"一般|一致|一旦|统一|一贯|一律|一并|进一步|唯一|某一时点|同一时点|零部件|零配件|零件|零售",
        "",
        text,
    )
    # 不定量的“部分”不携带数值；“第一部分”等序数仍须拒绝。
    text = re.sub(
        r"(第\s*)?一部分",
        lambda match: match.group(0) if match.group(1) else "",
        text,
    )
    return any(unicodedata.numeric(char, None) is not None for char in text) or bool(
        re.search(
            r"\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
            r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|"
            r"forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion|trillion|"
            r"percent|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|half|"
            r"quarter|double|triple|twice)\b|[%％‰‱]|\b\w+[- ]fold\b|[两俩半]",
            text,
            re.I,
        )
    )


def render_claims(draft: ClaimDraft, context: GroundingContext) -> list[dict]:
    quotes = {quote.quote_ref: quote for quote in context.quotes}
    segments = [
        {
            "claim_id": claim.id,
            "text": claim.text_template.strip(),
            "quote_refs": claim.quote_refs,
            "numeric_refs": [],
            "source_refs": list(dict.fromkeys(quotes[ref].source_ref for ref in claim.quote_refs)),
            "requirement_refs": claim.requirement_refs,
        }
        for claim in draft.claims
    ]
    # 服务端限制始终补入，不能依赖模型是否选择输出 limitation Claim。
    segments.extend(
        {
            "text": text,
            "limitation_ref": ref,
            "quote_refs": [],
            "numeric_refs": [],
            "source_refs": [],
        }
        for ref, text in context.limitations
        if ref not in {claim.limitation_ref for claim in draft.claims}
    )
    return segments


def validate_draft(
    draft: ClaimDraft,
    context: GroundingContext,
    *,
    max_claims: int,
    max_claim_chars: int,
    disclosure_only: bool = False,
) -> None:
    ids = [claim.id for claim in draft.claims]
    if len(set(ids)) != len(ids) or len(ids) > max_claims:
        raise DraftRejectedError("claim_identity")
    quotes = {quote.quote_ref for quote in context.quotes}
    requirements = dict(context.requirements)
    aspect_quotes = {
        ref: {quote for quote, _ in witnesses} for ref, witnesses in context.aspect_witnesses
    }
    limitations = dict(context.limitations)
    covered = set()
    for claim in draft.claims:
        text = claim.text_template.strip()
        if (
            not text
            or len(text) > max_claim_chars
            or re.search(r"[<>{}\[\]`]|https?://|www\.|[\x00-\x1f\x7f-\x9f]", text, re.I)
            or len(set(claim.quote_refs)) != len(claim.quote_refs)
            or not set(claim.quote_refs) <= quotes
            or len(set(claim.requirement_refs)) != len(claim.requirement_refs)
            or not set(claim.requirement_refs) <= requirements.keys()
        ):
            raise DraftRejectedError("claim_structure_or_reference")
        if claim.type == "limitation":
            if (
                limitations.get(claim.limitation_ref or "") != text
                or claim.quote_refs
                or claim.requirement_refs
            ):
                raise DraftRejectedError("limitation_identity")
        else:
            if not claim.quote_refs or claim.limitation_ref is not None:
                raise DraftRejectedError("claim_source")
            if aspect_quotes and (
                not claim.requirement_refs
                or any(
                    not aspect_quotes[ref].intersection(claim.quote_refs)
                    for ref in claim.requirement_refs
                )
            ):
                raise DraftRejectedError("claim_aspect_witness_missing")
            # M2 没有合法数值槽；包括年份、中文数词和比例在内的数值不自由转述。
            # Unicode numeric 覆盖全角、上标、罗马数字等；遇到数值表达整次退回原文。
            if _has_numeric_expression(text, disclosure_only=disclosure_only):
                raise DraftRejectedError("unbound_numeric_expression")
            covered.update(claim.requirement_refs)
    if covered != requirements.keys():
        raise DraftRejectedError("output_requirements_missing")


def validate_verification(
    draft: ClaimDraft,
    context: GroundingContext,
    verification: Verification,
    *,
    disclosure_only: bool = False,
) -> None:
    by_id = {claim.id: claim for claim in draft.claims}
    verdicts = {v.claim_id: v.status for v in verification.claims}
    all_supported = all(status == "supported" for status in verdicts.values())
    if (
        len(verdicts) != len(verification.claims)
        or verdicts.keys() != by_id.keys()
        or not verification.limitations_preserved
        or (not disclosure_only and not all_supported)
    ):
        raise DraftRejectedError("semantic_support_rejected")
    checked = {r.requirement_ref for r in verification.requirements}
    if (
        len(checked) != len(verification.requirements)
        or checked != dict(context.requirements).keys()
    ):
        raise DraftRejectedError("output_coverage_missing")
    for requirement in verification.requirements:
        if (
            (requirement.status == "complete" and not requirement.claim_ids)
            or len(set(requirement.claim_ids)) != len(requirement.claim_ids)
            or not set(requirement.claim_ids) <= by_id.keys()
            or any(
                by_id[key].type != "disclosed_fact"
                or requirement.requirement_ref not in by_id[key].requirement_refs
                for key in requirement.claim_ids
            )
        ):
            raise DraftRejectedError("output_coverage_rejected")
    statuses = {r.status for r in verification.requirements}
    if (
        disclosure_only
        and "incomplete" in statuses
        and "unknown" not in statuses
        and all(
            verdicts[claim_id] == "supported"
            for requirement in verification.requirements
            for claim_id in requirement.claim_ids
        )
    ):
        raise DisclosureCoverageGapError("composite_disclosure_unavailable")
    if not all_supported:
        raise DraftRejectedError("semantic_support_rejected")
    if statuses != {"complete"}:
        raise DraftRejectedError("output_coverage_rejected")
