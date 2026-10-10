"""真实公开原 DOM 回放及私有准备边界；测试不访问六份 Holdout 正文。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import scripts.p3_promote_annotation_draft as promotion  # noqa: E402
from scripts.p3_evidence_match import SourceCatalog  # noqa: E402
from scripts.p3_gold_contract import (  # noqa: E402  # noqa: E402
    AccessManifest,
    Document,
    GoldManifest,
    content_sha256,
)
from scripts.p3_native_statement_cells import (  # noqa: E402
    header_year,
    statement_unit,
)
from scripts.p3_private_annotation_assist import (  # noqa: E402
    NativeReplay,
    make_case,
    metric_from_label,
    original_date,
    original_number,
)

FIXTURE = ROOT / "backend/tests/fixtures/p3/annotation-assist"


@pytest.fixture(scope="module")
def actual_public_replay():
    raw = (FIXTURE / "nvda-public-native-excerpt.htm").read_bytes()
    provenance = json.loads((FIXTURE / "provenance.json").read_bytes())
    assert content_sha256(raw) == provenance["excerpt_sha256"]
    assert provenance["private_report_body_read"] is False
    doc = Document(
        document_id="nvda-2024-public-excerpt",
        entity_key="1045810",
        market="SEC",
        language="en",
        source_kind="html_filing",
        source_sha256=content_sha256(raw),
        source_url=provenance["full_source_url"],
        family_id="public-native-excerpt-fixture",
        split="train",
        exposure="seen",
    )
    replay = NativeReplay()
    facts, passages = replay.collect(doc, raw, 2024)
    return replay, doc, raw, facts, passages


def test_real_sec_english_display_date_is_accepted_without_guessing():
    provenance = json.loads((FIXTURE / "provenance.json").read_bytes())
    assert original_date(provenance["original_report_end_display"][0]) == "2024-01-28"
    with pytest.raises(ValueError, match="not_parseable"):
        original_date("not-an-original-date")


def test_actual_public_native_cells_produce_full_financial_identity_and_replay(
    actual_public_replay,
):
    replay, doc, _, facts, _ = actual_public_replay
    assert len(facts) == 10
    assert {f.identity.metric_code for f in facts} == {
        "total_assets",
        "total_liabilities",
        "total_revenue",
        "net_income",
        "operating_income",
    }
    assert all(f.identity.document_id == doc.document_id for f in facts)
    assert all(f.identity.scope == "consolidated" and f.identity.currency == "USD" for f in facts)
    assert all(f.sources[0].row_label and f.sources[0].period_header for f in facts)
    assert replay.verify()["source_unit_mismatches"] == 0


def test_frozen_source_mismatch_stops_before_dom_parsing(actual_public_replay):
    _, doc, raw, _, _ = actual_public_replay
    replay = NativeReplay()
    with pytest.raises(ValueError, match="source_sha256_mismatch"):
        replay.collect(doc, raw + b"changed", 2024)
    assert replay.raw == replay.doms == {}


def test_real_report_year_mismatch_cannot_create_annotations(actual_public_replay):
    _, doc, raw, _, _ = actual_public_replay
    with pytest.raises(ValueError, match="report_year_mismatch"):
        NativeReplay().collect(doc, raw, 2026)


def test_original_missing_cell_is_never_converted_to_zero():
    for token in ("", "—", "-", "N/A", "not a number"):
        with pytest.raises(ValueError):
            original_number(token)
    assert original_number("(1,234.50)").is_signed()


def test_independent_replay_detects_tampered_real_source_quote(actual_public_replay):
    replay, _, _, _, _ = actual_public_replay
    # 对真实原件生成的源单元篡改后重放；不制造虚构 Holdout 数据。
    clone = NativeReplay()
    clone.units = dict(replay.units)
    clone.origins = dict(replay.origins)
    clone.raw = dict(replay.raw)
    clone.doms = dict(replay.doms)
    key = next(iter(clone.units))
    origin = clone.origins[clone.units[key].key]
    clone.units[key] = clone.units[key].model_copy(update={"quote": "tampered-original-quote"})
    clone.origins[clone.units[key].key] = origin
    assert clone.verify()["source_unit_mismatches"] == 1


def test_numeric_draft_remains_unbound_and_explicitly_pending_independent_review(
    actual_public_replay,
):
    _, doc, _, facts, _ = actual_public_replay
    result = make_case(
        {"assignment_id": "public-draft-regression", "kind": "structured"}, doc, facts[0], None
    )
    assert result.binding.state == "unbound"
    assert result.annotation_stage == "acceptance_ready"
    assert "独立语义/人工复核待完成" in result.annotation_origin
    assert result.answer_slots and result.answer_slots[0].fact == facts[0]


def test_chinese_statement_labels_keep_net_income_separate_from_parent_share():
    assert metric_from_label("五、净利润（净亏损以－号填列）") == "net_income"
    assert metric_from_label("归属于母公司股东的净利润") is None
    assert metric_from_label("资产总计") == "total_assets"


@pytest.fixture
def public_promotion_workspace(actual_public_replay, tmp_path, monkeypatch):
    replay, doc, _, facts, _ = actual_public_replay
    # 公开原件上的角色试点；仅切换试点 schema 角色，绝不登记真实未见资格或权限证据。
    role_doc = doc.model_copy(update={"split": "holdout", "exposure": "unseen"})
    assignment = {
        "assignment_id": "owner-positive-001",
        "kind": "structured",
        "document_id": doc.document_id,
        "category": None,
    }
    case = make_case(assignment, role_doc, facts[0], None)
    gold = GoldManifest(
        schema_version="p3-gold-v1",
        dataset_id="public-role-draft",
        purpose="pilot",
        quote_normalization_version="quote-norm-v1",
        documents=[role_doc],
        cases=[case],
        negative_controls=[],
    )
    catalog = SourceCatalog(
        schema_version="p3-match-source-v1",
        parser_version="public-native-test",
        locator_version="locator-v1",
        normalization_version="quote-norm-v1",
        documents=[role_doc],
        units=list(replay.units.values()),
    )
    work, run = tmp_path / "work", tmp_path / "run"
    work.mkdir()
    run.mkdir()

    def write(path, value):
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    write(
        work / "workspace.json",
        {"documents": [role_doc.model_dump(mode="json")], "assignments": [assignment]},
    )
    item = {
        **assignment,
        "case": None,
        "control": None,
        "review": {"status": "pending", "reviewer_id": None, "content_sha256": None},
        "corpus_predicate_receipt_sha256": None,
    }
    write(work / "owner-positive-001.json", item)
    write(run / "gold.json", gold.model_dump(mode="json"))
    digest = content_sha256((run / "gold.json").read_bytes())
    access = AccessManifest(
        schema_version="p3-gold-access-v1",
        artifact_sha256=digest,
        visibility="sealed_holdout",
        prepared_by="project_owner",
    )
    write(run / "gold.access.json", access.model_dump(mode="json"))
    write(run / "sources.json", catalog.model_dump(mode="json"))
    aggregate = {
        "status": "automated_drafts_prepared",
        "source_unit_mismatches": 0,
        "independent_review_complete": False,
        "candidate_executed": False,
        "private_draft_gold_sha256": digest,
        "positive_drafts": 1,
        "negative_drafts": 0,
    }
    write(run / "aggregate.json", aggregate)
    monkeypatch.setattr(promotion, "prepare_root", lambda root: root.resolve())
    monkeypatch.setattr(promotion, "owner_file", lambda root, path: path.read_bytes())
    return tmp_path, item, write


def test_verified_draft_is_promoted_but_independent_review_is_never_signed(
    public_promotion_workspace,
):
    root, _, _ = public_promotion_workspace
    result = promotion.promote(root, "work", "run")
    item = json.loads((root / "work/owner-positive-001.json").read_bytes())
    assert item["case"] is not None
    assert item["review"] == {"status": "pending", "reviewer_id": None, "content_sha256": None}
    assert result["independent_review_declarations_written"] == 0
    assert result["formal_acceptance"] is result["independent_review_complete"] is False
    assert (root / "run/review.md").is_file()
    assert (root / "run/promotion-backup/owner-positive-001.json").is_file()


def test_owner_existing_work_is_not_overwritten(public_promotion_workspace):
    root, item, write = public_promotion_workspace
    item["review"]["reviewer_id"] = "owner-real-work-in-progress"
    path = root / "work/owner-positive-001.json"
    write(path, item)
    original = path.read_bytes()
    with pytest.raises(ValueError, match="never_overwrite"):
        promotion.promote(root, "work", "run")
    assert path.read_bytes() == original
    assert not (root / "run/promotion-backup").exists()


def test_unsigned_draft_access_hash_drift_is_rejected(public_promotion_workspace):
    root, _, _ = public_promotion_workspace
    path = root / "run/gold.json"
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="hash_or_access"):
        promotion.promote(root, "work", "run")
    assert not (root / "work/sources.json").exists()


def test_promotion_file_failure_restores_original_blank_item(
    public_promotion_workspace, monkeypatch
):
    root, _, _ = public_promotion_workspace
    path = root / "work/owner-positive-001.json"
    original = path.read_bytes()
    actual_replace = promotion.os.replace
    calls = 0

    def fail_catalog_move(source, destination):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("source_catalog_move_failure")
        actual_replace(source, destination)

    monkeypatch.setattr(promotion.os, "replace", fail_catalog_move)
    with pytest.raises(OSError, match="source_catalog_move_failure"):
        promotion.promote(root, "work", "run")
    assert path.read_bytes() == original
    assert not (root / "work/sources.json").exists()


def test_actual_public_mixed_bank_statement_keeps_consolidated_columns_and_original_words():
    raw = (FIXTURE / "icbc-public-native-excerpt.pdf").read_bytes()
    proof = json.loads((FIXTURE / "icbc-provenance.json").read_bytes())
    assert content_sha256(raw) == proof["excerpt_sha256"]
    assert proof["private_report_body_read"] is False
    doc = Document(
        document_id="icbc-public-native-2023",
        entity_key="601398",
        market="A_SHARE",
        language="zh",
        source_kind="native_pdf",
        source_sha256=content_sha256(raw),
        source_url=proof["full_source_url"],
        family_id="icbc-public-native-fixture",
        split="train",
        exposure="seen",
    )
    replay = NativeReplay()
    replay.native_pdf_only = True
    facts, _ = replay.collect(doc, raw, 2023)
    actual = [
        {
            "metric_code": f.identity.metric_code,
            "period_end": f.identity.period_end,
            "value": f.value,
            "scale": f.identity.scale,
        }
        for f in facts
    ]
    assert sorted(actual, key=lambda f: (f["metric_code"], f["period_end"])) == sorted(
        proof["expected"], key=lambda f: (f["metric_code"], f["period_end"])
    )
    assert len(facts) == 10
    SourceCatalog(
        schema_version="p3-match-source-v1",
        parser_version="public-native-regression",
        locator_version="locator-v1",
        normalization_version="quote-norm-v1",
        documents=[doc],
        units=list(replay.units.values()),
        contexts=list(replay.contexts.values()),
    )
    assert replay.verify()["source_unit_mismatches"] == 0
    replay.pdfs[doc.document_id].close()


def test_statement_unit_never_guesses_currency_or_chooses_between_conflicting_scales():
    assert statement_unit("单位：人民币百万元") == ("百万元", 1000000)
    assert statement_unit("单位：元 币种：人民币") == ("元", 1)
    assert statement_unit("单位：美元") is None
    assert statement_unit("单位：元") is None
    assert statement_unit("单位：人民币元；另一表单位：人民币万元") is None


def test_pdf_year_glyph_spacing_does_not_crash_or_invent_missing_year():
    assert header_year("2 023 年 12 月 31 日") == 2023
    with pytest.raises(ValueError, match="header_year_missing"):
        header_year("本年金额")


@pytest.fixture
def public_extension_workspace(public_promotion_workspace):
    root, item, write = public_promotion_workspace
    first_gold = GoldManifest.model_validate_json((root / "run/gold.json").read_bytes())
    first = first_gold.cases[0]
    item["case"] = first.model_dump(mode="json")
    write(root / "work/owner-positive-001.json", item)
    prior_sources = (root / "run/sources.json").read_bytes()
    (root / "work/sources.json").write_bytes(prior_sources)
    second_id = "owner-positive-002"
    second = first.model_copy(update={"gold_id": second_id})
    metadata = json.loads((root / "work/workspace.json").read_bytes())
    assignment = {**metadata["assignments"][0], "assignment_id": second_id}
    metadata["assignments"].append(assignment)
    write(root / "work/workspace.json", metadata)
    write(root / "work" / (second_id + ".json"), {**item, **assignment, "case": None})
    gold = first_gold.model_copy(update={"cases": [first, second]})
    write(root / "run/gold.json", gold.model_dump(mode="json"))
    digest = content_sha256((root / "run/gold.json").read_bytes())
    access = json.loads((root / "run/gold.access.json").read_bytes())
    access["artifact_sha256"] = digest
    write(root / "run/gold.access.json", access)
    aggregate = json.loads((root / "run/aggregate.json").read_bytes())
    aggregate.update(positive_drafts=2, private_draft_gold_sha256=digest)
    write(root / "run/aggregate.json", aggregate)
    return root, write, prior_sources


def test_extension_only_fills_blank_work_and_preserves_original_item_bytes(
    public_extension_workspace,
):
    root, _, prior_sources = public_extension_workspace
    original = (root / "work/owner-positive-001.json").read_bytes()
    result = promotion.promote(root, "work", "run", extend=True)
    assert result["work_items_written"] == 1
    assert result["existing_work_items_preserved"] == 1
    assert result["existing_work_item_bytes_unchanged"] is True
    assert (root / "work/owner-positive-001.json").read_bytes() == original
    assert (root / "run/promotion-backup/sources.json").read_bytes() == prior_sources
    assert result["independent_review_declarations_written"] == 0


def test_extension_refuses_modified_existing_question(public_extension_workspace):
    root, write, _ = public_extension_workspace
    path = root / "work/owner-positive-001.json"
    item = json.loads(path.read_bytes())
    item["case"]["query"] += " owner revision"
    write(path, item)
    original = path.read_bytes()
    with pytest.raises(ValueError, match="never_overwrite"):
        promotion.promote(root, "work", "run", extend=True)
    assert path.read_bytes() == original
    assert not (root / "run/promotion-backup").exists()


def test_extension_refuses_removing_original_source_units(public_extension_workspace):
    root, write, _ = public_extension_workspace
    path = root / "run/sources.json"
    catalog = json.loads(path.read_bytes())
    catalog["units"] = catalog["units"][:-1]
    write(path, catalog)
    with pytest.raises(ValueError, match="never_remove_or_modify"):
        promotion.promote(root, "work", "run", extend=True)
    assert not (root / "run/promotion-backup").exists()


def test_extension_catalog_move_failure_rolls_back_new_item_and_keeps_prior_catalog(
    public_extension_workspace,
    monkeypatch,
):
    root, _, prior_sources = public_extension_workspace
    blank = root / "work/owner-positive-002.json"
    original = blank.read_bytes()
    actual_replace = promotion.os.replace

    def fail_catalog(source, destination):
        if Path(destination).name == "sources.json":
            raise OSError("catalog_move_failure")
        return actual_replace(source, destination)

    monkeypatch.setattr(promotion.os, "replace", fail_catalog)
    with pytest.raises(OSError, match="catalog_move_failure"):
        promotion.promote(root, "work", "run", extend=True)
    assert blank.read_bytes() == original
    assert (root / "work/sources.json").read_bytes() == prior_sources
