"""已曝光真实客户段落的契约与错误边界；变异不作为财务 Gold。"""

import copy
import json
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.diligence.inputs import DiligenceInputs, ReceivableStatement
from app.diligence.receivables import parse_receivables
from tests.p5_receivables_support import ROOT, contract_parts, inputs, rehash


def test_real_statement_and_context_cover_all_numbers():
    bundle = inputs()
    assert len(bundle.narrative_amounts) == 8
    assert len(bundle.text_numbers) == 15
    assert len(bundle.customer_balances) == 2
    assert sum(a.metric_code == "customer_receivables_net" for a in bundle.narrative_amounts) == 2
    assert bundle == DiligenceInputs.model_validate_json(bundle.model_dump_json())


def test_all_four_actual_paragraphs_preserve_all_financial_and_date_tokens():
    rows = json.loads(
        (ROOT / "docs/review/2026-10-23-p5-r07-proposal-evidence/table-census.json").read_bytes()
    )
    financial = dates = 0
    for row in rows:
        groups, entries = parse_receivables(row["paragraph"]["text"])
        assert len(entries) == len(row["numbers"]["financial_amounts"])
        assert sum(len(g.numbers) for g in groups) == len(row["numbers"]["date_tokens"])
        financial += len(entries)
        dates += sum(len(g.numbers) for g in groups)
    assert (financial, dates) == (32, 24)


@pytest.mark.parametrize(
    "change",
    [
        "unknown_number",
        "bad_day",
        "reverse_years",
        "wrong_category",
        "extra_date",
        "missing_dollar",
        "unsupported_suffix",
    ],
)
def test_real_paragraph_mutations_fail_without_number_or_date_guessing(change):
    text = contract_parts()[1].source.raw_text
    changes = {
        "unknown_number": lambda t: t + " 123",
        "bad_day": lambda t: t.replace("December 31", "December 32", 1),
        "reverse_years": lambda t: t.replace("2024 and 2025", "2025 and 2024", 1),
        "wrong_category": lambda t: t.replace(
            "customer receivables", "non-customer receivables", 1
        ),
        "extra_date": lambda t: t + " As of December 31, 2024 and 2025.",
        "missing_dollar": lambda t: t.replace("$", "", 1),
        "unsupported_suffix": lambda t: t.replace(
            "billion. Prepaid", "billion excluding taxes. Prepaid", 1
        ),
    }
    with pytest.raises(ValueError):
        parse_receivables(changes[change](text))


@pytest.mark.parametrize(
    "change",
    [
        "policy",
        "entity",
        "date_kind",
        "orphan_amount",
        "selection_omitted",
        "extra_candidate",
        "false_main",
        "amount_hash",
        "receipt_actor",
        "receipt_hash",
        "date_index",
        "cutoff",
        "unqualified_selection",
        "duplicate_statement",
    ],
)
def test_actual_input_mutations_fail_at_freezing_boundary(change):
    data = copy.deepcopy(inputs().model_dump(mode="json"))
    if change == "policy":
        data["policy"].pop("receivable_basis")
    elif change == "entity":
        data["narrative_amounts"][0]["entity_id"] = str(uuid4())
    elif change == "date_kind":
        data["text_numbers"][-1]["kind"] = "page"
    elif change == "orphan_amount":
        data["receivable_statements"][0]["entries"][0]["fact_id"] = str(uuid4())
    elif change == "selection_omitted":
        data["customer_balances"].pop()
    elif change == "extra_candidate":
        data["customer_balances"][0]["candidate_fact_ids"].append(str(uuid4()))
    elif change == "false_main":
        data["customer_balances"][0]["canonical_fact_id"] = str(uuid4())
    elif change == "amount_hash":
        data["receivable_statements"][0]["entries"][0]["amount_sha256"] = "0" * 64
    elif change == "receipt_actor":
        data["receivable_statements"][0]["receipt"]["actor"] = "user"
    elif change == "receipt_hash":
        data["receivable_statements"][0]["receipt"]["proposition_sha256"] = "0" * 64
    elif change == "date_index":
        data["receivable_statements"][0]["entries"][0]["date_index"] = 1
    elif change == "cutoff":
        data["policy"]["information_cutoff"] = "2026-10-22"
    elif change == "unqualified_selection":
        data["policy"]["qualification_hashes"].pop()
    else:
        data["receivable_statements"].append(data["receivable_statements"][0])
    with pytest.raises(ValidationError):
        DiligenceInputs.model_validate(data)


def test_statement_proposition_excludes_receipt_and_has_stable_golden():
    _, statement, amounts, numbers, selections = contract_parts()
    data = {
        "statement": statement.model_dump(mode="json"),
        "amounts": [a.model_dump(mode="json") for a in amounts],
        "numbers": [n.model_dump(mode="json") for n in numbers],
        "selections": [s.model_dump(mode="json") for s in selections],
    }
    raw = (
        json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode()
    assert (
        raw
        == (
            ROOT / "backend/tests/fixtures/p5/customer-receivables-2025-contract-v1.json"
        ).read_bytes()
    )

    assert (
        statement.proposition_sha256
        == ReceivableStatement.model_validate(statement.model_dump(mode="json")).proposition_sha256
    )


@pytest.mark.parametrize("change", ["entity", "date_kind", "orphan", "candidate", "period"])
def test_semantic_rejections_hold_after_all_hashes_are_recomputed(change):
    data = inputs().model_dump(mode="json")
    if change == "entity":
        data["narrative_amounts"][0]["entity_id"] = str(uuid4())
        message = "冻结目标"
    elif change == "date_kind":
        data["text_numbers"][-1]["kind"] = "page"
        message = "日期数字分类"
    elif change == "orphan":
        data["receivable_statements"][0]["entries"][0]["fact_id"] = str(uuid4())
        message = "引用悬空"
    elif change == "candidate":
        data["customer_balances"][0]["candidate_fact_ids"].append(str(uuid4()))
        message = "候选"
    else:
        data["narrative_amounts"][0]["period"]["end"] = "2025-12-31"
        message = "日期"
    with pytest.raises(ValidationError, match=message):
        DiligenceInputs.model_validate(rehash(data))


def test_unknown_comparability_is_preserved_without_a_customer_main():
    data = inputs().model_dump(mode="json")
    data["receivable_statements"][0]["comparability"] = "unknown"
    for selection in data["customer_balances"]:
        selection["canonical_fact_id"] = None
    result = DiligenceInputs.model_validate(rehash(data))
    assert result.receivable_statements[0].comparability == "unknown"
    assert all(s.canonical_fact_id is None for s in result.customer_balances)
