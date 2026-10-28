"""真实输入、冻结执行包与身份边界的离线预检。"""

# ruff: noqa: E402, S101
import copy
import hashlib
import importlib.util
import json
import zipfile
from pathlib import Path

import pytest
from pydantic import ValidationError

BASE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("profile_source_runtime", BASE / "runtime.py")
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)
from app.diligence.contracts import DocumentRef


def test_all_registered_original_bytes():
    plan = runtime.load(BASE / "source-plan.json")
    assert len(plan["sources"]) == 32
    assert sum(r["format"] == "xml" for r in plan["sources"]) == 14
    for row in plan["sources"]:
        assert hashlib.sha256(runtime.original(row)).hexdigest() == row["sha256"]


def test_source_tamper_and_path_escape_refused():
    row = copy.deepcopy(runtime.load(BASE / "source-plan.json")["sources"][0])
    with pytest.raises(ValueError, match="摘要"):
        runtime.original({**row, "sha256": "0" * 64})
    with pytest.raises(ValueError, match="路径越界"):
        runtime.original({**row, "archive": "../outside.htm"})


def test_operator_cannot_impersonate_engineering():
    with pytest.raises(ValueError, match="真实工程身份"):
        runtime.engineering_actor(runtime.load(BASE / "source-plan.json"))


def test_xml_not_forced_into_financial_document_ref():
    with pytest.raises(ValidationError):
        DocumentRef.model_validate(
            {
                "doc_id": "00000000-0000-0000-0000-000000000001",
                "file_sha256": "0" * 64,
                "version": 1,
                "source_kind": "unknown",
                "original_bytes": 1,
                "parser_version": "test",
            }
        )


def test_complete_package_has_no_credentials():
    manifest = json.loads((BASE / "package-manifest.json").read_bytes())
    archive = runtime.PRIVATE / "runtime-package.zip"
    with zipfile.ZipFile(archive) as bundle:
        assert set(bundle.namelist()) == set(manifest)
        assert not any(
            name.endswith((".env", "runtime-resources.json")) for name in bundle.namelist()
        )
        for name, expected in manifest.items():
            assert hashlib.sha256(bundle.read(name)).hexdigest() == expected
            assert hashlib.sha256((runtime.ROOT / name).read_bytes()).hexdigest() == expected
