"""ADR-0069：原始证据与兼容边界；采集成功不授予附注写入资格。"""

import copy
import hashlib
import json
import uuid

import pytest

from app.facts.source_snapshot import freeze_source, restore_source, snapshot_digest
from app.ingest.parser import parse_html_filing
from app.ingest.store import build_table_row

SOURCE = b"""<html xmlns:ix="http://www.xbrl.org/2013/inlineXBRL"
xmlns:xbrli="http://www.xbrl.org/2003/instance" xmlns:g="http://fasb.org/us-gaap/2025">
<xbrli:context id="c"><xbrli:entity><xbrli:identifier scheme="sec">123</xbrli:identifier>
</xbrli:entity><xbrli:period><xbrli:instant>2025-01-31</xbrli:instant></xbrli:period></xbrli:context>
<xbrli:unit id="u"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>
<table><tr><td>Inventory</td><td>2025</td></tr><tr><td>Total inventory</td><td>
<ix:nonFraction name="g:InventoryNet" contextRef="c" unitRef="u" scale="6">123</ix:nonFraction>
</td></tr></table></html>"""


def test_raw_binding_resource_and_source_hash_survive_snapshot_and_json_storage():
    parsed = parse_html_filing(SOURCE)
    table = parsed.tables[0]
    evidence = table.inline_source_evidence
    assert evidence is not None
    assert evidence.source_sha256 == hashlib.sha256(SOURCE).hexdigest()
    assert evidence.cells[(1, 1)][0]["text"] == "123"
    assert dict(evidence.cells[(1, 1)][0]["attributes"])["scale"] == "6"
    assert evidence.cells[(1, 1)][0]["namespaces"]["g"].endswith("2025")
    assert len(evidence.contexts["c"]) == len(evidence.units["u"]) == 1
    payload, digest = freeze_source(parsed)
    assert restore_source(payload, digest) == parsed
    row = build_table_row(table, table_id=uuid.uuid4(), doc_id=uuid.uuid4())
    metadata = row["extract_quality"]["inline_source_evidence"]
    assert json.loads(json.dumps(metadata)) == metadata
    assert metadata["cells"]["1,1"][0]["text"] == "123"


def test_duplicate_context_and_multiple_tags_are_not_overwritten():
    context = SOURCE[
        SOURCE.index(b"<xbrli:context") : SOURCE.index(b"</xbrli:context>")
        + len(b"</xbrli:context>")
    ]
    source = SOURCE.replace(b"<xbrli:unit", context + b"<xbrli:unit", 1)
    source = source.replace(
        b"</ix:nonFraction>",
        b"</ix:nonFraction>"
        b'<ix:nonFraction name="g:Other" contextRef="missing" unitRef="u">456</ix:nonFraction>',
        1,
    )
    evidence = parse_html_filing(source).tables[0].inline_source_evidence
    assert len(evidence.contexts["c"]) == 2
    assert len(evidence.cells[(1, 1)]) == 2
    assert "missing" not in evidence.contexts


def test_hidden_binding_and_local_namespace_are_explicit():
    source = SOURCE.replace(
        b"<ix:nonFraction", b'<span style="display:none"><ix:nonFraction xmlns:g="urn:local"'
    )
    source = source.replace(b"</ix:nonFraction>", b"</ix:nonFraction></span>")
    binding = parse_html_filing(source).tables[0].inline_source_evidence.cells[(1, 1)][0]
    assert binding["hidden"] is True
    assert binding["namespaces"]["g"] == "urn:local"


@pytest.mark.parametrize("version", ["facts-source-v1", "facts-source-v2"])
def test_old_snapshots_cannot_acquire_new_evidence(version):
    payload, _ = freeze_source(parse_html_filing(SOURCE))
    payload["version"] = version
    table = payload["parsed"]["fields"]["pages"][0]["fields"]["tables"][0]["fields"]
    with pytest.raises(ValueError, match="版本"):
        restore_source(payload, snapshot_digest(payload))
    table.pop("inline_source_evidence")
    restored = restore_source(payload, snapshot_digest(payload))
    assert restored.tables[0].inline_source_evidence is None
    bad = copy.deepcopy(payload)
    bad["parsed"]["fields"]["pages"][0]["fields"]["tables"][0]["fields"]["unknown"] = None
    with pytest.raises(ValueError, match="版本"):
        restore_source(bad, snapshot_digest(bad))
