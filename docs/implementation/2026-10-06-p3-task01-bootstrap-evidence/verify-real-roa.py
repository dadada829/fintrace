"""Replay three approved, seen PDF cells independently from production extraction."""

import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p3_gold_contract import AnswerSlot

manifest_path = ROOT / "docs/reviews/p2-core-labels-v5/manifest.json"
body = manifest_path.read_bytes()
assert hashlib.sha256(body).hexdigest() == "a96d3f09981308749720c77de211695786609921a796451df08161869efaebe7"
manifest = json.loads(body)
doc = next(d for d in manifest["documents"] if d["document_id"] == "ashare-000001-2024")
raw = (ROOT / doc["artifact"]["path"]).read_bytes()
assert hashlib.sha256(raw).hexdigest() == doc["artifact"]["sha256"]
slot_path = ROOT / "backend/tests/fixtures/p3/real-roa-v1.json"
slot = AnswerSlot.model_validate_json(slot_path.read_bytes())
records = []
with pymupdf.open(stream=raw, filetype="pdf") as pdf:
    for fact, case_id in zip(slot.calculation.inputs, (
        "ashare-000001-legacy-038", "ashare-000001-legacy-005", "ashare-000001-legacy-026"
    ), strict=True):
        approved = next(f for f in manifest["facts"] if f["case_id"] == case_id)
        source = fact.sources[0]
        assert source.source_sha256 == doc["artifact"]["sha256"]
        assert fact.value == approved["value"]
        for key in ("metric_code", "scope", "period_type", "period_start", "period_end", "unit", "scale", "currency"):
            assert getattr(fact.identity, key) == approved[key]
        page = pdf[source.locator.page - 1]
        x0, y0, x1, y1 = source.locator.bbox
        words = page.get_text("words")
        quote = " ".join(w[4] for w in words if x0 <= (w[0]+w[2])/2 <= x1 and y0 <= (w[1]+w[3])/2 <= y1)
        assert quote == source.quote
        text = "".join(page.get_text("text").split())
        assert "".join(source.row_label.split()) in text
        assert "".join(source.period_header.split()) in text
        records.append({"approved_case_id": case_id, "page": source.locator.page,
                        "quote": quote, "row_label": source.row_label,
                        "period_header": source.period_header, "identity_matches_approved": True})
values = [Decimal(f.value)*f.identity.scale for f in slot.calculation.inputs]
assert Decimal(slot.value) == values[0]/((values[1]+values[2])/2)
result = {"source_sha256": doc["artifact"]["sha256"],
          "fixture_sha256": hashlib.sha256(slot_path.read_bytes()).hexdigest(),
          "source_replay_passed": True, "records": records, "formal_acceptance": False}
(HERE / "real-roa-source-proof.json").write_bytes((json.dumps(result, ensure_ascii=False, indent=2)+"\n").encode())
print(json.dumps({"real_pdf_inputs_verified": len(records)}))
