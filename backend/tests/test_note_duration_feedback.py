"""保留 B3 首测失败；仅对已登记转开发的发行人实施共性修复。"""

import copy
import json
from functools import lru_cache
from pathlib import Path

import pytest

from app.facts.extractor import detect_document_scope, resolve_scopes
from app.facts.models import Scope
from app.facts.note_semantics import qualify_note
from app.facts.source_semantics import metric_source_reason, stored_metric_source_reason
from app.facts.source_snapshot import freeze_source, restore_source
from app.ingest.html_authority import financial_statement_starts, section_authority
from app.ingest.inline_units import original_monetary_scale
from app.ingest.models import BlockData, BlockKind
from app.ingest.parser import parse_html_filing

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/implementation/2026-11-04-other-b3-evidence/independent-a"
TRANSITION = json.loads((BASE / "role-transition-v1.json").read_bytes())
REFERENCES = [
    r
    for r in json.loads((BASE / "independent-expected.json").read_bytes())["references"]
    if Path(r["source"]).stem in TRANSITION["transitioned_issuers"]
]
BBASE = BASE.parent / "independent-b"
BTRANSITION = json.loads((BBASE / "role-transition-v3.json").read_bytes())
BREFERENCES = [
    r
    for r in json.loads((BBASE / "independent-expected.json").read_bytes())["references"]
    if Path(r["source"]).stem in BTRANSITION["transitioned_issuers"]
]
REFERENCES += BREFERENCES
CBASE = BASE.parent / "independent-c"
CTRANSITION = json.loads((CBASE / "role-transition-v2.json").read_bytes())
REFERENCES += [
    r
    for r in json.loads((CBASE / "independent-expected-v2.json").read_bytes())["references"]
    if Path(r["source"]).stem in CTRANSITION["transitioned_issuers"]
]
DBASE = BASE.parent / "independent-d"
DTRANSITION = json.loads((DBASE / "role-transition-v1.json").read_bytes())
REFERENCES += [
    r
    for r in json.loads((DBASE / "independent-expected.json").read_bytes())["references"]
    if Path(r["source"]).stem in DTRANSITION["transitioned_issuers"]
]
for group in ("h", "i", "j", "l", "m", "n", "o", "p", "q"):
    directory = BASE.parent / f"independent-{group}"
    transition = json.loads((directory / "role-transition-v1.json").read_bytes())
    expected = {
        "i": "independent-expected-v2.json",
        "m": "independent-expected-v3.json",
        "p": "independent-expected-v2.json",
    }.get(group, "independent-expected.json")
    REFERENCES += [
        r
        for r in json.loads((directory / expected).read_bytes())["references"]
        if Path(r["source"]).stem in transition["transitioned_issuers"]
    ]
POSITIVES = [r for r in REFERENCES if r["expected_qualified"]]


@lru_cache(maxsize=31)
def parsed(path):
    return parse_html_filing((ROOT / path).read_bytes())


def table_for(ref):
    return next(t for t in parsed(ref["source"]).tables if t.ordinal == ref["table_ordinal"])


@pytest.mark.parametrize("ref", REFERENCES)
def test_original_feedback_denominator(ref):
    value, reason = qualify_note(table_for(ref), ref["row"], ref["col"])
    if not ref["expected_qualified"]:
        assert value is None
        return
    assert value is not None, reason
    assert (value.metric_code, str(value.value), value.period_start.isoformat()) == (
        ref["metric_code"],
        ref["value"],
        ref["period_start"],
    )
    assert (value.period_end.isoformat(), value.currency, value.unit, value.scale) == (
        ref["period_end"],
        ref["currency"],
        ref["unit"],
        ref["scale"],
    )


@pytest.mark.parametrize(
    "label",
    [
        "Interest income and other income, net",
        "Interest and other income (expense), net",
        "Other income and interest income, net",
        "Interest income & other income",
    ],
)
def test_mixed_income_cannot_use_interest_identity(label):
    assert metric_source_reason("interest_income", label)
    assert stored_metric_source_reason("interest_income", label, None)
    assert metric_source_reason("other_income", label) is None


@pytest.mark.parametrize("label", ["Interest income", "Interest income from other investments"])
def test_other_investment_description_is_not_itself_a_mixed_income_total(label):
    assert metric_source_reason("interest_income", label) is None


def test_original_mixed_primary_cannot_block_pure_interest_note():
    from app.facts.extractor import extract_facts

    ref = next(r for r in POSITIVES if "/ddog-" in r["source"])
    source = parsed(ref["source"])
    candidates, _ = extract_facts(source.tables, source.blocks)
    income = [c for c in candidates if c.metric_code == "interest_income"]
    assert len(income) == 3
    assert all(c.source_authority == "note" and c.source_table_ordinal == 53 for c in income)
    assert all(
        c.metric_code != "interest_income" for c in candidates if c.source_table_ordinal == 24
    )


@pytest.mark.parametrize("code", ["interest_expense", "interest_income"])
def test_net_interest_concept_cannot_use_gross_identity(code):
    assert metric_source_reason(code, "Interest expense", "InterestIncomeExpenseNonoperatingNet")
    assert metric_source_reason(code, "Interest expense, net (Note 15)")
    assert metric_source_reason("net_interest_income", "Net interest income") is None
    assert (
        metric_source_reason("interest_expense", "Interest expense net of capitalized interest")
        is None
    )


def test_original_net_primary_cannot_block_gross_interest_note():
    from app.facts.extractor import extract_facts

    ref = next(r for r in POSITIVES if "/pm-" in r["source"])
    source = parsed(ref["source"])
    candidates, _ = extract_facts(source.tables, source.blocks)
    interest = [c for c in candidates if c.metric_code == "interest_expense"]
    assert len(interest) == 3
    assert all(c.source_authority == "note" and c.source_table_ordinal == 113 for c in interest)


def test_original_statement_share_units_cannot_hide_monetary_scale():
    from app.facts.extractor import extract_facts

    ref = next(r for r in POSITIVES if "/acic-" in r["source"])
    source = parsed(ref["source"])
    table = next(t for t in source.tables if t.ordinal == 86)
    assert original_monetary_scale(table) == ("thousand", 1000)
    assert (table.unit, table.scale) == ("thousand", 1000)
    candidates, _ = extract_facts(source.tables, source.blocks)
    amounts = [c for c in candidates if c.source_table_ordinal == 86]
    assert all(
        (c.unit, c.scale) == ("per_share", 1)
        for c in amounts
        if c.metric_code in {"basic_eps", "diluted_eps"}
    )
    assert all(
        (c.unit, c.scale) == ("thousand", 1000)
        for c in amounts
        if c.metric_code in {"investment_income", "general_and_administrative"}
    )


@pytest.mark.parametrize("change", ["namespace", "denominator", "currency", "concept", "hidden"])
def test_statement_share_exclusion_requires_original_standard_unit(change):
    ref = next(r for r in POSITIVES if "/acic-" in r["source"])
    table = copy.deepcopy(next(t for t in parsed(ref["source"]).tables if t.ordinal == 86))
    evidence = table.inline_source_evidence
    binding = next(
        b
        for values in evidence.cells.values()
        for b in values
        if dict(b["attributes"])["name"].endswith(":EarningsPerShareBasic")
    )
    attrs = dict(binding["attributes"])
    unit = evidence.units[attrs["unitref"]][0]["children"][0]
    if change == "namespace":
        unit["namespace"] = "https://example.com/instance"
    elif change == "denominator":
        unit["children"][1]["children"][0]["text"] = "xbrli:pure"
    elif change == "currency":
        unit["children"][0]["children"][0]["text"] = "iso4217:EUR"
    elif change == "concept":
        attrs["name"] = attrs["name"].split(":")[0] + ":Revenue"
        binding["attributes"] = list(attrs.items())
    else:
        binding["hidden"] = True
    assert original_monetary_scale(table) is None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "label,context,expected_conflict",
    [
        ("Interest income and other income, net", None, True),
        ("Interest income", None, False),
        ("Interest income from other investments", None, False),
        ("", None, False),
        (None, None, False),
        ("Interest income and other income, net", {"concept": 42}, False),
    ],
)
async def test_existing_interest_source_requires_explicit_original_conflict(
    label, context, expected_conflict
):
    import uuid
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from app.facts.committer import _existing_source_rejection

    table = SimpleNamespace(
        ordinal=24,
        extract_quality={
            "source_row_labels": {"14": label},
            "inline_scope_contexts": {"14,3": context},
        },
    )
    cell = SimpleNamespace(row_idx=14, col_idx=3)
    session = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(first=lambda: (table, cell)))
    )
    existing = SimpleNamespace(source_cell_id=uuid.uuid4(), metric_code="interest_income")
    reason = await _existing_source_rejection(session, existing, uuid.uuid4(), set())
    assert (reason is not None) == expected_conflict


@pytest.mark.parametrize("source", sorted({r["source"] for r in POSITIVES}))
def test_feedback_proofs_survive_original_snapshot(source):
    restored = restore_source(*freeze_source(parsed(source)))
    tables = {t.ordinal: t for t in restored.tables}
    for ref in (r for r in POSITIVES if r["source"] == source):
        table = tables[ref["table_ordinal"]]
        assert qualify_note(table, ref["row"], ref["col"]) == qualify_note(
            table_for(ref), ref["row"], ref["col"]
        )


@pytest.mark.parametrize("change", ["missing", "wrong_day", "quarter"])
def test_external_fiscal_declaration_is_original_proof(change):
    ref = next(r for r in POSITIVES if "/apd-" in r["source"] and r["table_ordinal"] == 48)
    table = copy.deepcopy(table_for(ref))
    for block in table.inline_source_evidence.scope_context["blocks"]:
        if block["text"] == "For the Fiscal Years Ended 30 September":
            block["text"] = {
                "missing": "",
                "wrong_day": "For the Fiscal Years Ended 29 September",
                "quarter": "For the Quarter Ended 30 September",
            }[change]
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize("change", ["narrative", "wrong_day", "quarter"])
def test_layout_annual_title_cannot_be_replaced_with_weaker_text(change):
    ref = next(r for r in POSITIVES if "/silc-" in r["source"])
    table = copy.deepcopy(table_for(ref))
    for source in table.inline_source_evidence.scope_context["annual_sources"]:
        source["title"] = {
            "narrative": (
                "We discuss Consolidated Statements of Operations for the Year Ended December 31"
            ),
            "wrong_day": "Consolidated Statements of Operations for the Year Ended December 30",
            "quarter": "Consolidated Statements of Operations for the Quarter Ended December 31",
        }[change]
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize("change", ["missing", "wrong_year"])
def test_body_duration_region_requires_its_original_date(change):
    ref = next(r for r in POSITIVES if "/ctas-" in r["source"] and r["row"] == 20)
    table = copy.deepcopy(table_for(ref))
    table.grid[13][0] = "" if change == "missing" else "May 31, 2022"
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize("change", ["namespace", "name", "sign"])
def test_old_decimal_transform_keeps_namespace_and_sign_checks(change):
    ref = next(r for r in POSITIVES if "/gmed-" in r["source"])
    table = copy.deepcopy(table_for(ref))
    b = table.inline_source_evidence.cells[ref["row"], ref["col"]][0]
    attrs = dict(b["attributes"])
    if change == "namespace":
        b["namespaces"][attrs["format"].split(":")[0]] = "https://example.com/transformation"
    else:
        attrs["format" if change == "name" else "sign"] = (
            "ixt:numcommadecimal" if change == "name" else "+"
        )
        b["attributes"] = list(attrs.items())
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


def test_old_decimal_transform_still_requires_monetary_consensus():
    ref = next(r for r in POSITIVES if "/gmed-" in r["source"])
    table = copy.deepcopy(table_for(ref))
    # 原表含每股金额，不能给整表统一量级；隔离其原始货币绑定验证旧变换。
    assert original_monetary_scale(table) is None
    evidence = table.inline_source_evidence
    evidence.cells = {(ref["row"], ref["col"]): evidence.cells[ref["row"], ref["col"]]}
    assert original_monetary_scale(table) == ("thousand", 1000)


@pytest.mark.parametrize(
    "issuer,label",
    [
        ("criteo", "Sales and operations and general and administrative expenses"),
        ("clearone", "Capitalized research and product development"),
        ("publix", "Interest and dividend income from cash equivalents"),
        ("itic", "Interest and dividends from cash equivalents"),
        ("gilt", "Research and development expenses, net of capitalized costs"),
    ],
)
def test_complete_label_variants_do_not_allow_mixed_or_subset_values(issuer, label):
    metric = {
        "criteo": "marketing",
        "clearone": "research_and_development",
        "publix": "investment_income",
        "itic": "investment_income",
        "gilt": "research_and_development",
    }[issuer]
    ref = next(r for r in POSITIVES if f"/{issuer}-" in r["source"] and r["metric_code"] == metric)
    table = copy.deepcopy(table_for(ref))
    table.grid[ref["row"]][0] = label
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


def test_insurance_operating_investment_income_is_not_the_same_concept():
    ref = next(r for r in POSITIVES if "/publix-" in r["source"])
    table = copy.deepcopy(table_for(ref))
    b = table.inline_source_evidence.cells[ref["row"], ref["col"]][0]
    attrs = dict(b["attributes"])
    prefix = attrs["name"].split(":")[0]
    attrs["name"] = prefix + ":NetInvestmentIncome"
    b["attributes"] = list(attrs.items())
    assert qualify_note(table, ref["row"], ref["col"])[1] == "unsupported_type"


@pytest.mark.parametrize("change", ["missing", "narrative", "parent_only"])
@pytest.mark.parametrize("issuer,ordinal", [("tsem", 242), ("mmm", 50)])
def test_original_group_heading_is_required_for_annual_proof(change, issuer, ordinal):
    ref = next(
        r for r in POSITIVES if f"/{issuer}-" in r["source"] and r["table_ordinal"] == ordinal
    )
    table = copy.deepcopy(table_for(ref))
    for source in table.inline_source_evidence.scope_context["annual_sources"]:
        source["title"] = {
            "missing": "",
            "narrative": "We discuss Consolidated Statements of Operations",
            "parent_only": "Parent Company Statements of Operations",
        }[change]
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize("change", ["non_usd", "mixed_scale", "hidden", "missing_unit"])
def test_base_dollar_scale_needs_complete_original_usd_consensus(change):
    ref = next(r for r in POSITIVES if "/kins-" in r["source"])
    table = copy.deepcopy(table_for(ref))
    assert original_monetary_scale(table) == ("dollar", 1)
    evidence = table.inline_source_evidence
    attrs = dict(next(iter(evidence.cells.values()))[0]["attributes"])
    if change == "non_usd":
        table.currency = "EUR"
        for units in evidence.units.values():
            for unit in units:
                measure = unit["children"][0]
                prefix = measure["text"].split(":")[0]
                measure["text"] = prefix + ":EUR"
    elif change == "missing_unit":
        evidence.units.pop(attrs["unitref"])
    elif change == "hidden":
        next(iter(evidence.cells.values()))[0]["hidden"] = True
    else:
        attrs["scale"] = "3"
        next(iter(evidence.cells.values()))[0]["attributes"] = list(attrs.items())
    assert original_monetary_scale(table) is None


@pytest.mark.parametrize(
    "text",
    [
        'Company (or, on a standalone basis for the parent company only, the "Holding Company") '
        "operates through its subsidiary.",
        'Company (or, on a standalone basis for the parent company only, the "Holding Company"). '
        "Parent company only financial statements follow.",
        "Parent company only financial statements",
    ],
)
def test_parent_alias_definition_does_not_override_explicit_section_scope(text):
    ref = next(r for r in POSITIVES if "/kins-" in r["source"])
    table = copy.deepcopy(table_for(ref))
    blocks = [
        BlockData(BlockKind.PARA, 0, text="Consolidated financial statements"),
        BlockData(BlockKind.PARA, 1, text=text),
        BlockData(BlockKind.TABLE, 2, source_table_ordinal=table.ordinal),
    ]
    expected = Scope.PARENT if "financial statements" in text.lower() else Scope.CONSOLIDATED
    assert resolve_scopes([table], blocks)[table.ordinal] is expected
    assert detect_document_scope(blocks[1:]) is None


@pytest.mark.parametrize("change", ["wrong_year", "quarter", "narrative"])
def test_original_annual_year_series_cannot_be_replaced_by_context(change):
    ref = next(r for r in POSITIVES if "/gntx-" in r["source"] and r["period_end"] == "2022-12-31")
    table = copy.deepcopy(table_for(ref))
    for block in table.inline_source_evidence.scope_context["blocks"]:
        if block["text"] and block["text"].startswith(
            "FOR THE YEARS ENDED DECEMBER 31, 2024, 2023 AND 2022"
        ):
            block["text"] = {
                "wrong_year": "FOR THE YEARS ENDED DECEMBER 31, 2024, 2023 AND 2021",
                "quarter": "FOR THE QUARTERS ENDED DECEMBER 31, 2024, 2023 AND 2022",
                "narrative": "We discuss years ended December 31, 2024, 2023 and 2022",
            }[change]
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize("change", ["missing", "wrong_year", "intervening_text"])
def test_split_annual_declaration_requires_adjacent_original_continuation(change):
    ref = next(
        r for r in POSITIVES if "/publix-" in r["source"] and r["period_end"] == "2022-12-31"
    )
    table = copy.deepcopy(table_for(ref))
    blocks = table.inline_source_evidence.scope_context["blocks"]
    for i, block in enumerate(blocks):
        if block["text"] == "and December 31, 2022":
            if change == "intervening_text":
                blocks.insert(i, {**block, "text": "Discussion of operating performance"})
            else:
                block["text"] = "" if change == "missing" else "and December 31, 2021"
            break
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize("change", ["wrong_year", "multiple_years", "quarter"])
def test_local_date_never_uses_target_context_as_header(change):
    ref = next(r for r in POSITIVES if "/ko-" in r["source"])
    table = copy.deepcopy(table_for(ref))
    for row in table.grid[: table.header_rows]:
        for col, text in enumerate(row):
            if text and "Year Ended" in text:
                row[col] = {
                    "wrong_year": "Year Ended December 31, 2021",
                    "multiple_years": "Year Ended December 31, 2024 and 2023",
                    "quarter": "Three Months Ended December 31, 2024",
                }[change]
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize(
    "change", ["hidden", "ambiguous", "mixed_scale", "unknown_format", "ratio"]
)
def test_raw_unit_consensus_requires_every_binding(change):
    ref = next(r for r in POSITIVES if "/emr-" in r["source"])
    table = copy.deepcopy(table_for(ref))
    assert original_monetary_scale(table) == ("million", 1000000)
    evidence = table.inline_source_evidence
    bindings = next(iter(evidence.cells.values()))
    binding = bindings[0]
    attrs = dict(binding["attributes"])
    if change == "hidden":
        binding["hidden"] = True
    elif change == "ambiguous":
        binding["attributes"].append(("scale", attrs["scale"]))
    elif change == "mixed_scale":
        attrs["scale"] = "3"
        binding["attributes"] = list(attrs.items())
    elif change == "unknown_format":
        attrs["format"] = "unknown:num-dot-decimal"
        binding["attributes"] = list(attrs.items())
    else:
        evidence.units[attrs["unitref"]][0]["children"][0]["tag"] = "xbrli:divide"
    assert original_monetary_scale(table) is None


@pytest.mark.parametrize(
    "text",
    [
        "We refer to Item 8. Financial Statements",
        "Our financial statements are consolidated",
        "See Financial Statements and Supplementary Data",
        "report of independent accountants discussed",
    ],
)
def test_narrative_cannot_terminate_mda(text):
    assert section_authority(text) is None


@pytest.mark.parametrize(
    "text", ["ITEM 8.", "FINANCIAL STATEMENTS", "FINANCIAL STATEMENTS AND SUPPLEMENTARY DATA."]
)
def test_explicit_next_section_terminates_mda(text):
    assert section_authority(text) == "unknown"


@pytest.mark.parametrize("change", [None, "missing_statement", "narrative", "mda_restart"])
def test_full_statement_sequence_is_required_to_end_mda(change):
    texts = [
        "MANAGEMENT'S DISCUSSION AND ANALYSIS",
        "STATEMENTS OF CONSOLIDATED INCOM E",
        "CONSOLIDATED BALANCE SHEETS",
        "STATEMENTS OF CONSOLIDATED CASH F LOWS",
        "NOTES TO CONSOLIDATED FINANCIAL STATEMENTS",
    ]
    if change == "missing_statement":
        texts.remove("CONSOLIDATED BALANCE SHEETS")
    elif change == "narrative":
        texts.insert(3, "Detailed operating discussion " * 20)
    elif change == "mda_restart":
        texts.insert(3, texts[0])
    blocks = [BlockData(BlockKind.PARA, i, text=t) for i, t in enumerate(texts)]
    assert financial_statement_starts(blocks) == ({1} if change is None else set())


@pytest.mark.parametrize("change", ["missing_header", "wrong_year", "wrong_width"])
def test_continuation_header_cannot_come_from_target_context(change):
    ref = next(r for r in POSITIVES if "/de-" in r["source"])
    table = copy.deepcopy(table_for(ref))
    proof = table.inline_source_evidence.scope_context["duration_header"]
    if change == "missing_header":
        table.inline_source_evidence.scope_context.pop("duration_header")
    elif change == "wrong_width":
        proof["n_cols"] += 1
    else:
        proof["grid"] = [
            [c.replace("2024", "2020") if c else c for c in row] for row in proof["grid"]
        ]
    assert qualify_note(table, ref["row"], ref["col"])[1] == "period_conflict"
