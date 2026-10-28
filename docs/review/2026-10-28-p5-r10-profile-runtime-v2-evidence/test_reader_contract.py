"""对已回查的真实来源记录验证原件、身份和XML资格拒绝路径；不再重复写库。"""

# ruff: noqa: S101
import copy
import gzip
import importlib.util
import json
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("profile_reader", BASE / "verify_reader.py")
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)


def actual_record(fmt):
    verified = json.loads((BASE / "reader-verification.json").read_bytes())
    result = next(row for row in verified["sources"] if row["original_format"] == fmt)
    plan = reader.load(reader.ORIGINAL / "source-plan.json")
    expected = next(row for row in plan["sources"] if row["key"] == result["key"])
    stored = {
        "job_id": result["job_id"],
        "doc_id": result["doc_id"],
        "job_hash": result["sha256"],
        "doc_hash": result["sha256"],
        "source_data": gzip.decompress((reader.ROOT / expected["archive"]).read_bytes()),
        "byte_size": result["original_bytes"],
        "status": "succeeded",
        "embed_requested": False,
        "source_kind": result["source_kind"],
        "attempt": result["stored_job_attempt"],
    }
    return expected, result, stored


@pytest.mark.parametrize("fmt", ["html", "xml"])
def test_verified_native_source_identity_and_bytes(fmt):
    expected, result, stored = actual_record(fmt)
    assert reader.check_record(expected, result, stored)["owner_reader_original_bytes_verified"]


def test_wrong_native_doc_id_rejected():
    expected, result, stored = actual_record("html")
    stored["doc_id"] = "00000000-0000-0000-0000-000000000001"
    with pytest.raises(ValueError, match="真实作业"):
        reader.check_record(expected, result, stored)


def test_changed_stored_original_bytes_rejected():
    expected, result, stored = actual_record("xml")
    stored["source_data"] += b" "
    with pytest.raises(ValueError, match="原件字节"):
        reader.check_record(expected, result, stored)


def test_xml_cannot_claim_financial_document_ref_compatibility():
    expected, result, stored = actual_record("xml")
    result = copy.deepcopy(result)
    result["financial_document_ref_compatible"] = True
    with pytest.raises(ValueError, match="类型"):
        reader.check_record(expected, result, stored)


def test_unexpected_embedding_request_rejected():
    expected, result, stored = actual_record("html")
    stored["embed_requested"] = True
    with pytest.raises(ValueError, match="费用范围"):
        reader.check_record(expected, result, stored)
