"""ADR-0078's versioned index over a final, already verified answer."""

from typing import Any, Literal

from pydantic import BaseModel

from app import __version__
from app.api.schemas.retrieve import RequirementModel
from app.rag.cell_locator import table_cell_key
from app.rag.hydration import LOCATOR_VERSION

ANSWER_VIEW_HEADER = "X-FinTrace-Answer-View"


class AnswerView(BaseModel):
    version: Literal["answer-view-v1"] = "answer-view-v1"
    bundle_id: str
    sufficiency: str
    health: str
    answer_mode: str
    synthesis_status: str
    requirements: list[RequirementModel]
    gaps: list[str]
    numeric_segment_indexes: list[int]
    source_refs: list[str]
    pdf_source_refs: list[str]
    preferred_locators: dict[str, int]
    candidate_evidence_ids: list[str]


def compatible_pdf_refs(sources: list[dict[str, Any]], refs: list[str]) -> list[str]:
    eligible = set(refs)
    return [
        source["source_ref"]
        for source in sources
        if source["source_ref"] in eligible
        and source["parser_version"] == __version__
        and source["locator_version"] == LOCATOR_VERSION
        and any(locator["page_no"] for locator in source["locators"])
    ]


def with_answer_view(answer: dict[str, Any]) -> dict[str, Any]:
    """Reference final segments and sources in place, keeping historical snapshots compact."""
    if answer.get("presentation_version") != "answer-presentation-v1":
        return answer
    evidence = answer["evidence"]
    disputed = answer["sufficiency"] in {"ambiguous", "conflicting"}
    candidate_ids = (
        [item["evidence_id"] for item in evidence["items"] if item["value"] is not None]
        if disputed and answer["health"] != "failed"
        else []
    )
    approved = {slot["evidence_id"] for slot in evidence["answer_slots"]}
    sources = {source["source_ref"]: source for source in answer["sources"]}
    used_refs: dict[str, None] = {}
    numeric_indexes = []
    preferred_locators: dict[str, int] = {}
    for index, segment in enumerate(answer["segments"]):
        refs = segment["source_refs"]
        used_refs.update(dict.fromkeys(ref for ref in refs if ref in sources))
        numeric = segment.get("numeric")
        if (
            answer["sufficiency"] == "sufficient"
            and answer["health"] != "failed"
            and numeric is not None
            and numeric["evidence_id"] in approved
            and refs
            and sources.keys() >= set(refs)
        ):
            numeric_indexes.append(index)
            if numeric.get("source_type") == "fact":
                # Fact hydration puts the source cell first, followed by row and header context.
                original = sources[refs[0]]["locators"]
                if len(original) == 1 and original[0].get("col_idx") is not None:
                    preferred_locators[refs[0]] = 0
            elif numeric.get("source_type") == "table":
                location = numeric["numeric_cell_locator"]
                for ref in refs:
                    for position, locator in enumerate(sources[ref]["locators"]):
                        cell = table_cell_key(
                            locator["table_ordinal"],
                            locator["row_idx"],
                            locator["col_idx"],
                            locator["page_no"],
                            locator["bbox"],
                        )
                        if cell is not None and cell == location:
                            preferred_locators[ref] = position
                            break
    view = AnswerView(
        bundle_id=evidence["bundle_id"],
        sufficiency=answer["sufficiency"],
        health=answer["health"],
        answer_mode=answer["answer_mode"],
        synthesis_status=answer["synthesis_status"],
        requirements=evidence["requirements"],
        gaps=answer["gaps"],
        numeric_segment_indexes=numeric_indexes,
        source_refs=list(used_refs),
        pdf_source_refs=compatible_pdf_refs(answer["sources"], list(used_refs)),
        preferred_locators=preferred_locators,
        candidate_evidence_ids=candidate_ids,
    )
    return {**answer, "answer_view": view.model_dump(mode="json")}
