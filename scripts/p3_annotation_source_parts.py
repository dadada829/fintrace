"""同次申报附件的私有草案来源：独立摘要、真实链接；不代签新增来源资格。"""

from __future__ import annotations

import re
from typing import Any, Literal
from urllib.parse import urljoin, urlsplit
from xml.etree.ElementTree import Element, tostring

from scripts.p2_original_html import OriginalDOM, text_of
from scripts.p3_gold_contract import Digest, Document, StrictModel, Text, content_sha256


class SourcePart(StrictModel):
    parent_document_id: Text
    document: Document
    report_year: int
    private_source_path: Text
    use_authorization_sha256: Digest
    qualification_status: Literal["owner_history_confirmation_pending"]


def filing_directory(doc: Document) -> str:
    url = urlsplit(doc.source_url)
    expected = rf"/Archives/edgar/data/{re.escape(doc.entity_key)}/\d{{18}}/[^/]+\.htm"
    if (
        url.scheme != "https"
        or url.netloc != "www.sec.gov"
        or url.query
        or url.fragment
        or not re.fullmatch(expected, url.path)
    ):
        raise ValueError("official_sec_filing_url_required")
    return doc.source_url.rsplit("/", 1)[0]


def validated_parts(metadata: dict[str, Any]) -> list[SourcePart]:
    parts = [SourcePart.model_validate(p) for p in metadata.get("source_parts", [])]
    documents = {d["document_id"]: Document.model_validate(d) for d in metadata["documents"]}
    seen: set[str] = set()
    for part in parts:
        child = part.document
        parent = documents.get(part.parent_document_id)
        if (
            parent is None
            or part.parent_document_id in {p.document.document_id for p in parts}
            or child.document_id in seen
            or documents.get(child.document_id) != child
            or child.document_id == parent.document_id
            or child.source_sha256 == parent.source_sha256
            or parent.source_kind != "html_filing"
            or child.source_kind != "html_filing"
            or any(
                getattr(child, name) != getattr(parent, name)
                for name in (
                    "entity_key",
                    "family_id",
                    "market",
                    "language",
                    "split",
                    "exposure",
                )
            )
            or filing_directory(child) != filing_directory(parent)
            or parent.document_id.rsplit("-", 1)[-1] != str(part.report_year)
            or not re.fullmatch(
                r"annotation-source-supplements-v\d+/[a-z0-9_-]+\.htm",
                part.private_source_path,
            )
        ):
            raise ValueError("source_part_family_filing_or_identity_mismatch")
        seen.add(child.document_id)
    return parts


def extend_metadata(
    base: dict[str, Any], parts: list[SourcePart], predecessor: str
) -> dict[str, Any]:
    if not re.fullmatch(r"annotation-ai-draft-v\d+", predecessor) or not parts:
        raise ValueError("source_part_predecessor_required")
    result = {
        **base,
        "schema_version": "p3-owner-annotation-workspace-v2",
        "documents": base["documents"] + [p.document.model_dump(mode="json") for p in parts],
        "source_parts": [p.model_dump(mode="json") for p in parts],
        "predecessor_run": predecessor,
        "source_parts_qualification_verified": False,
    }
    if len({d["document_id"] for d in result["documents"]}) != len(result["documents"]):
        raise ValueError("source_part_document_duplicate")
    validated_parts(result)
    return result


def assignment_documents(metadata: dict[str, Any], document_id: str) -> list[str]:
    return [document_id] + [
        part.document.document_id
        for part in validated_parts(metadata)
        if part.parent_document_id == document_id
    ]


def shared_resources(parent: OriginalDOM, child: OriginalDOM) -> dict[str, dict[str, Element]]:
    resources: dict[str, dict[str, Element]] = {"context": {}, "unit": {}}
    for original in (parent, child):
        for node in original.root.iter():
            kind = node.tag.split(":")[-1]
            if kind not in resources or not node.get("id"):
                continue
            identifier = node.get("id")
            if identifier is None:
                continue
            previous = resources[kind].get(identifier)
            if previous is not None and tostring(previous) != tostring(node):
                raise ValueError("source_part_shared_resource_conflict")
            resources[kind][identifier] = node
    for node in child.root.iter():
        if node.tag not in {"ix:nonfraction", "ix:nonnumeric"}:
            continue
        if node.get("contextref") not in resources["context"] or (
            node.tag == "ix:nonfraction" and node.get("unitref") not in resources["unit"]
        ):
            raise ValueError("source_part_shared_resource_unresolved")
    return resources


def documents_preserved(
    previous: list[Document], current: list[Document], metadata: dict[str, Any]
) -> bool:
    added = {d.document_id for d in current} - {d.document_id for d in previous}
    approved = {p.document.document_id for p in validated_parts(metadata)}
    return all(d in current for d in previous) and added <= approved


def verify_part_link(
    parent: Document, parent_raw: bytes, part: SourcePart, raw: bytes
) -> tuple[list[str], list[str]]:
    if (
        content_sha256(parent_raw) != parent.source_sha256
        or content_sha256(raw) != part.document.source_sha256
    ):
        raise ValueError("source_part_original_sha256_mismatch")
    validated_parts(
        {
            "documents": [
                parent.model_dump(mode="json"),
                part.document.model_dump(mode="json"),
            ],
            "source_parts": [part.model_dump(mode="json")],
        }
    )
    dom, child = OriginalDOM(parent_raw), OriginalDOM(raw)
    if part.document.source_url not in {
        urljoin(parent.source_url, node.get("href", "")) for node in dom.root.iter("a")
    }:
        raise ValueError("source_part_original_parent_link_missing")
    resources = shared_resources(dom, child)
    for original in (dom, child):
        identifiers = {
            text_of(n).lstrip("0")
            for n in original.root.iter()
            if n.tag.split(":")[-1] == "identifier"
            and n.get("scheme", "").rstrip("/").lower()
            in {"http://www.sec.gov/cik", "https://www.sec.gov/cik"}
        }
        if (original is dom or identifiers) and identifiers != {parent.entity_key.lstrip("0")}:
            raise ValueError("source_part_original_entity_mismatch")
    for context in resources["context"].values():
        identifiers = {
            text_of(n).lstrip("0") for n in context.iter() if n.tag.split(":")[-1] == "identifier"
        }
        if identifiers != {parent.entity_key.lstrip("0")}:
            raise ValueError("source_part_original_entity_mismatch")
    return (
        [
            text_of(n)
            for n in dom.root.iter()
            if n.get("name", "").lower() == "dei:documentperiodenddate"
        ],
        [
            text_of(n)
            for n in dom.root.iter()
            if n.get("name", "").lower() == "dei:documentfiscalyearfocus"
        ],
    )
