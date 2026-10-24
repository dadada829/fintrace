"""基于本批真实原件的源格资格与失败防线，不发起数据库或模型调用。"""

import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from app.ingest.parser import parse_document
from source import candidate, load, read_original, rows_for_source


@pytest.fixture(scope="module")
def batch():
    cases, specs, _ = load()
    return cases, specs


@pytest.fixture(scope="module")
def alphabet(batch):
    cases, specs = batch
    spec = specs["N1"]
    raw = read_original(spec)
    return (
        parse_document(raw, filename=spec["file"]),
        raw,
        spec,
        rows_for_source(cases, "N1"),
    )


@pytest.mark.parametrize("key", ("N1", "N3", "N4"))
def test_qualified_production_candidates(batch, key):
    cases, specs = batch
    spec = specs[key]
    raw = read_original(spec)
    parsed = parse_document(raw, filename=spec["file"])
    selected = [
        candidate(parsed, raw, spec, role, cell)
        for role, cell in rows_for_source(cases, key)
    ]
    assert {f.metric_code for f in selected} == {"goodwill", "total_equity"}
    assert len({f.source_table_ordinal for f in selected}) == 1


@pytest.mark.parametrize("key", ("N2", "N5"))
def test_unqualified_sources_remain_excluded(batch, key):
    cases, specs = batch
    assert key not in specs
    with pytest.raises(ValueError, match="不合格预检来源"):
        rows_for_source(cases, key)


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("value", "1"),
        ("scale", 1),
        ("period_end", "2024-12-31"),
        ("source_cell", [0, 0]),
        ("source_authority", "unknown"),
    ),
)
def test_changed_source_binding_rejected(alphabet, field, value):
    parsed, raw, spec, rows = alphabet
    role, cell = rows[0]
    altered = copy.deepcopy(cell)
    altered[field] = value
    with pytest.raises(ValueError, match="同一|唯一合并主表"):
        candidate(parsed, raw, spec, role, altered)


def test_changed_original_rejected(alphabet):
    parsed, raw, spec, rows = alphabet
    role, cell = rows[0]
    with pytest.raises(ValueError, match="原件身份"):
        candidate(parsed, raw + b" ", spec, role, cell)
