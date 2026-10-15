"""有明确反向引文时核验英文外部代工容量关系；不声称覆盖一般语义。"""

from __future__ import annotations

import re

from scripts.p3_gold_contract import normalize_quote
from scripts.p3_support_certificates import SupportResponse, validate_certificate
from scripts.p3_support_task_view import _PROJECT, _co_located, _spans

_QUESTION = re.compile(
    r"\b(?:use|uses|utilize|utilizes|utilise|utilises|combine|combines)\b[^?]{0,180}"
    r"\b(?:third[- ]party|external)\s+foundry\s+(?:manufacturing\s+)?capacity\b",
    re.I,
)
_INCOMING = re.compile(
    r"(?P<prefix>[^.!?;]{0,80}?)\b(?:we|our company)\b(?P<before>[^.!?;]{0,80}?)"
    r"\b(?:use|uses|used|utilize|utilized|utilizes|utilise|utilised|utilises|rely|relies|relied)\b"
    r"(?P<after>[^.!?;]{0,50}?)\b(?:third[- ]party|external)\s+"
    r"(?:foundry\s+(?:manufacturing\s+)?capacity|foundries)\b",
    re.I,
)
_UNPROVED_ACTUAL = re.compile(
    r"\b(?:not|never|no|plan|planning|aim|aiming|intend|intending|expect|may|might|would|could|will|seek|seeking|if|unless|assuming|should|were)\b"
    r"|n['’]t\b",
    re.I,
)
_OUTGOING = re.compile(
    r"\bprovider of\b[^.!?;]{0,130}\b(?:for|to)\s+third parties\b"
    r"|\b(?:manufactur(?:e|es|ing)|foundry|capacity)\b[^.!?;]{0,130}"
    r"\b(?:third[- ]party|external)\s+customers\b"
    r"|\bfoundry capacity to manufacture\b[^.!?;]{0,80}\bfor others\b",
    re.I,
)


def incoming_capacity(quote: str) -> bool:
    for match in _INCOMING.finditer(normalize_quote(quote)):
        if not _UNPROVED_ACTUAL.search(
            match["prefix"] + " " + match["before"] + " " + match["after"]
        ):
            return True
    return False


def is_capacity_question(query: str) -> bool:
    return bool(_QUESTION.search(query))


def qualify_foundry_direction(
    query: str, bundle: dict, result: SupportResponse
) -> tuple[SupportResponse, dict]:
    """有明确流出、未识别到实际流入的组返回未知；没有流出模式时沿用原处理。"""
    validate_certificate(bundle, result.model_dump())
    if result.decision != "supported" or not _QUESTION.search(query):
        return result, {"applied": False}
    accepted, rejected, relations = [], [], []
    for index, certificate in enumerate(result.certificates):
        quotes = [normalize_quote(c.quote) for c in certificate.citations]
        outgoing = any(_OUTGOING.search(q) for q in quotes)
        incoming = any(incoming_capacity(q) for q in quotes)
        relations.append(
            {
                "certificate_index": index,
                "outgoing_clause_recognized": outgoing,
                "incoming_clause_recognized": incoming,
            }
        )
        if outgoing and not incoming:
            rejected.append(index)
        else:
            accepted.append(index)
    if not rejected:
        return result, {
            "applied": True,
            "accepted_certificate_indexes": accepted,
            "rejected_certificate_indexes": [],
            "reason": None,
            "group_relations": relations,
        }
    receipt = {
        "applied": True,
        "accepted_certificate_indexes": accepted,
        "rejected_certificate_indexes": rejected,
        "reason": "cited_capacity_supply_to_customers_does_not_prove_external_capacity_use",
        "group_relations": relations,
    }
    if accepted:
        return result.model_copy(
            update={"certificates": [result.certificates[i] for i in accepted]}
        ), receipt
    unknown = result.model_copy(
        update={
            "decision": "unknown",
            "certificates": [],
            "conditions": [c.model_copy(update={"decision": "unknown"}) for c in result.conditions],
        }
    )
    return unknown, receipt


def qualify_project_scope(
    bundle: dict, payload: dict, result: SupportResponse
) -> tuple[SupportResponse, dict]:
    """共同组的每条引用都需连接命名工程；不靠某个整题条件下标替代引用连接。"""
    validate_certificate(bundle, result.model_dump())
    projects = list(dict.fromkeys(_PROJECT.findall(payload["query"])))
    if len(projects) != 1 or result.decision != "supported":
        return result, {"applied": False}
    parents = [f for item in payload["items"] for f in item["fragments"]]
    accepted, rejected = [], []
    for index, certificate in enumerate(result.certificates):
        linked = set()
        for parent in parents:
            text, located = normalize_quote(parent["quote"]), []
            for citation_index, citation in enumerate(certificate.citations):
                child = bundle["items"][citation.item_index]["source_fragments"][
                    citation.fragment_index
                ]
                if _co_located(parent, child):
                    span = _spans(text, normalize_quote(citation.quote))
                    if span is not None:
                        located.append((*span, {citation_index}))
            located.sort(key=lambda s: (s[0], s[1]))
            components = []
            for start, end, indexes in located:
                if components and (
                    start <= components[-1][1] or not text[components[-1][1] : start].strip()
                ):
                    components[-1][1] = max(end, components[-1][1])
                    components[-1][2].update(indexes)
                else:
                    components.append([start, end, set(indexes)])
            for start, end, indexes in components:
                if normalize_quote(projects[0]) in text[start:end]:
                    linked.update(indexes)
        unlinked = sorted(set(range(len(certificate.citations))) - linked)
        if unlinked:
            rejected.append({"certificate_index": index, "unlinked_citation_indexes": unlinked})
        else:
            accepted.append(index)
    receipt = {
        "applied": True,
        "accepted_certificate_indexes": accepted,
        "rejected": rejected,
        "every_joint_citation_requires_project_connection": True,
    }
    if accepted:
        return result.model_copy(
            update={"certificates": [result.certificates[i] for i in accepted]}
        ), receipt
    return result.model_copy(
        update={
            "decision": "unknown",
            "certificates": [],
            "conditions": [c.model_copy(update={"decision": "unknown"}) for c in result.conditions],
        }
    ), receipt
