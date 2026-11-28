from hashlib import sha256

import pymupdf
import pytest

from app.rag.pdf_revenue import read_revenue_reconciliations


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Disaggregation of Revenue\nYear Ended December 31, (in millions) 2024 2023\n"
            "Revenue from contracts with customers 90 80\n"
            "Lease Revenue 10 9\nTotal 100 89",
            ((2024, 100), (2023, 89)),
        ),
        (
            "Disaggregation of Revenue\nYear Ended December 31, (in millions) 2024 2023\n"
            "Revenue from contracts with customers 90 80\n"
            "Lease Revenue 10 9\nTotal 100 90",
            (),
        ),
        (
            "Summarized financial information for our segments is presented below.\n"
            "East West Corporate Total (in millions) Net revenue:\n"
            "2024 42 58 0 100\n2023 40 46 3 89\nOperating income (loss):",
            ((2024, 100), (2023, 89)),
        ),
        (
            "Sales by business line (in millions) Net revenue:\n"
            "2024 42 58 0 100\n2023 40 46 3 89\nOperating income (loss):",
            (),
        ),
    ],
)
def test_revenue_proof_requires_disclosed_auditable_totals(text, expected):
    with pymupdf.open() as doc:
        doc.new_page().insert_text((48, 60), text)
        raw = doc.tobytes()
    proof = read_revenue_reconciliations(raw, source_sha256=sha256(raw).hexdigest())
    assert (proof[0].values if proof else ()) == expected
    if proof:
        assert proof[0].source.page_no == 1
