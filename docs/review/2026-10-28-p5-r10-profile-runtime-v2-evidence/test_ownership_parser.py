"""固定14份XML与941字段路径原值逐项重放；不提升财务来源资格。"""

# ruff: noqa: S101
import gzip
import importlib.util
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

BASE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("ownership_parser", BASE / "ownership_parser.py")
parser = importlib.util.module_from_spec(spec)
spec.loader.exec_module(parser)


def originals():
    plan = json.loads((parser.ORIGINAL / "source-plan.json").read_bytes())
    return [
        (row, gzip.decompress((parser.ROOT / row["archive"]).read_bytes()))
        for row in plan["sources"]
        if row["format"] == "xml"
    ]


def test_all_fourteen_originals_match_all_941_existing_field_witnesses():
    prior = json.loads(
        (
            parser.ROOT / "docs/review/2026-10-27-p5-r10-ownership-updates-evidence/"
            "ownership-source-fields.json"
        ).read_bytes()
    )
    indexed = {row["source_sha256"]: row for row in prior}
    count = 0
    for row, raw in originals():
        actual = parser.fields(raw, parser.CIKS[row["ticker"]])
        assert actual == indexed[row["sha256"]]["all_leaf_witnesses"]
        result = parser.parse(raw, filename="original.xml")
        assert str(result.source_kind) == "unknown"
        assert result.extractor is None and result.tables == []
        assert len(result.blocks) == len(actual)
        for block, witness in zip(result.blocks, actual, strict=True):
            assert block.source_anchor == "xml:" + witness["path"]
            assert block.text == witness["path"] + " = " + json.dumps(
                witness["value"], ensure_ascii=False
            )
        count += len(actual)
    assert len(originals()) == 14 and count == 941


def test_original_default_parser_has_no_ingestible_xml_blocks():
    _, raw = originals()[0]
    result = parser.parse_document(raw, filename="source.xml")
    assert not result.tables and not any(block.text.strip() for block in result.blocks)


def test_changed_or_unregistered_source_rejected_before_parse():
    _, raw = originals()[0]
    with pytest.raises(ValueError, match="白名单"):
        parser.parse(raw + b" ", filename="source.xml")


def test_wrong_issuer_and_dtd_rejected():
    _, raw = originals()[0]
    with pytest.raises(ValueError, match="发行人"):
        parser.fields(raw, "1")
    with pytest.raises(ValueError, match="DTD"):
        parser.fields(b'<!DOCTYPE x [<!ENTITY e "value">]><x>&e;</x>', "1")


def test_ocr_and_financial_document_ref_not_admitted():
    from app.diligence.contracts import DocumentRef

    row, raw = originals()[0]
    with pytest.raises(ValueError, match="OCR"):
        parser.parse(raw, ocr_enabled=True)
    with pytest.raises(ValidationError):
        DocumentRef.model_validate(
            {
                "doc_id": "00000000-0000-0000-0000-000000000001",
                "file_sha256": row["sha256"],
                "version": 1,
                "source_kind": "unknown",
                "original_bytes": len(raw),
                "parser_version": parser.VERSION,
            }
        )
