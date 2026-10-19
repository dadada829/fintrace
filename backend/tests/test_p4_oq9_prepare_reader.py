"""副本目标与显式来源范围的前置拒绝；不连接数据库。"""

import re
import uuid
from types import SimpleNamespace

import pytest
from scripts import p4_oq9_prepare_reader as copy
from sqlalchemy.engine import make_url


@pytest.mark.parametrize(
    "database",
    ["fintrace_eval_20261011_v4", "postgres", "fintrace_p4_reader_eval", "fintrace_p4_reader_1234"],
)
def test_copy_refuses_protected_shared_or_unregistered_targets(database):
    url = make_url(f"postgresql://admin:fixture@192.168.100.128:15432/{database}")
    with pytest.raises(ValueError, match="outside_owned"):
        copy.require_new_target(url, database)


@pytest.mark.parametrize("host,port", [("127.0.0.1", 15432), ("192.168.100.128", 5432)])
def test_copy_refuses_unregistered_instance(host, port):
    database = "fintrace_p4_reader_1234567890abcdef"
    url = make_url(f"postgresql://admin:fixture@{host}:{port}/{database}")
    with pytest.raises(ValueError, match="outside_owned"):
        copy.require_new_target(url, database)


def test_unknown_table_has_no_implicit_copy_scope():
    with pytest.raises(ValueError, match="unregistered_copy_table"):
        copy.selection("private_holdout", uuid.UUID(int=1))


@pytest.mark.parametrize("split,exposure", [("holdout", "seen"), ("dev", "unseen")])
def test_development_source_refuses_holdout_or_unseen_even_with_dev_enabled(
    monkeypatch, split, exposure
):
    source = SimpleNamespace(
        document=SimpleNamespace(document_id="candidate", split=split, exposure=exposure)
    )
    monkeypatch.setattr(copy, "inventory", lambda: ([source], None))
    with pytest.raises(ValueError, match="approved_public_train_source_missing"):
        copy.development_source("candidate", include_dev=True)


def test_seen_dev_requires_explicit_opt_in(monkeypatch):
    source = SimpleNamespace(
        document=SimpleNamespace(document_id="candidate", split="dev", exposure="seen")
    )
    monkeypatch.setattr(copy, "inventory", lambda: ([source], None))
    with pytest.raises(ValueError, match="approved_public_train_source_missing"):
        copy.development_source("candidate")
    assert copy.development_source("candidate", include_dev=True) is source


@pytest.mark.parametrize("name", ["documents", "chunks", "ingest_jobs", "table_cells", "facts"])
def test_document_related_selections_bind_the_full_document_identity(name):
    doc_id = uuid.UUID("e80cda58-5c0a-4c33-88ec-383c88f0512a")
    rendered = copy.selection(name, doc_id).as_string()
    match = re.search(r"'([0-9a-f-]+)'::uuid", rendered)
    assert match is not None and uuid.UUID(match.group(1)) == doc_id
    assert "LIMIT" not in rendered
