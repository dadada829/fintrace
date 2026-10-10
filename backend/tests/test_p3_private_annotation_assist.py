"""真实公开原 DOM 回放及私有准备边界；测试不访问六份 Holdout 正文。"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import scripts.p3_promote_annotation_draft as promotion  # noqa: E402
from scripts.p3_annotation_source_parts import (  # noqa: E402
    SourcePart,
    assignment_documents,
    extend_metadata,
    validated_parts,
)
from scripts.p3_evidence_match import SourceCatalog  # noqa: E402
from scripts.p3_gold_contract import (  # noqa: E402  # noqa: E402
    AccessManifest,
    Document,
    GoldManifest,
    canonical_sha256,
    content_sha256,
)
from scripts.p3_native_statement_cells import (  # noqa: E402
    header_year,
    statement_unit,
)
from scripts.p3_owner_annotation_workspace import content_valid  # noqa: E402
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


@pytest.fixture
def public_linked_part(actual_public_replay):
    _, original, raw, _, _ = actual_public_replay
    # 在真实公开 NVIDIA 原件上复现“附件缺少 DEI”的形态；保留原财务值和上下文。
    # 链接是显式的测试变异，绝不作为下载或私有资格证据。
    linked = raw.replace(b"</body>", b'<a href="financial-part.htm">part</a></body>')
    assert linked != raw
    child_raw = re.sub(rb"dei:Document(PeriodEndDate|FiscalYearFocus)", rb"test:Removed\1", raw)
    assert child_raw != raw
    child_raw, resource_count = re.subn(
        rb"<xbrli:(context|unit)\b[^>]*>.*?</xbrli:\1>", b"", child_raw, flags=re.DOTALL
    )
    assert resource_count > 0
    parent = original.model_copy(
        update={"document_id": "nvda-2024", "source_sha256": content_sha256(linked)}
    )
    child = parent.model_copy(
        update={
            "document_id": "nvda-2024-financial-part",
            "source_sha256": content_sha256(child_raw),
            "source_url": parent.source_url.rsplit("/", 1)[0] + "/financial-part.htm",
        }
    )
    part = SourcePart(
        parent_document_id=parent.document_id,
        document=child,
        report_year=2024,
        private_source_path="annotation-source-supplements-v1/financial-part.htm",
        use_authorization_sha256=content_sha256(b"public-role-test-use-only"),
        qualification_status="owner_history_confirmation_pending",
    )
    return parent, linked, part, child_raw


def test_linked_part_uses_actual_parent_period_and_keeps_distinct_byte_identity(
    public_linked_part, actual_public_replay
):
    parent, raw, part, child_raw = public_linked_part
    with pytest.raises(ValueError, match="report_period_end_not_unique"):
        NativeReplay().collect(part.document, child_raw, 2024)
    replay = NativeReplay()
    facts, _ = replay.collect_part(parent, raw, part, child_raw)
    original_facts = actual_public_replay[3]
    assert [(f.value, f.identity.period_end) for f in facts] == [
        (f.value, f.identity.period_end) for f in original_facts
    ]
    assert len(facts) == 10 and replay.verify()["source_unit_mismatches"] == 0
    assert all(f.sources[0].source_sha256 == content_sha256(child_raw) for f in facts)
    assert part.document.source_sha256 != parent.source_sha256


@pytest.mark.parametrize("changed", ["family", "filing", "entity", "source_bytes", "link"])
def test_part_never_trusts_wrong_family_filing_entity_hash_or_missing_original_link(
    public_linked_part, changed
):
    parent, raw, part, child_raw = public_linked_part
    if changed == "family":
        part = part.model_copy(
            update={"document": part.document.model_copy(update={"family_id": "other"})}
        )
    elif changed == "filing":
        part = part.model_copy(
            update={
                "document": part.document.model_copy(
                    update={
                        "source_url": part.document.source_url.replace(
                            "000104581024000029", "000104581024000030"
                        )
                    }
                )
            }
        )
    elif changed == "entity":
        changed_raw = raw.replace(b">0001045810<", b">0000000001<")
        assert changed_raw != raw
        raw = changed_raw
        parent = parent.model_copy(update={"source_sha256": content_sha256(raw)})
    elif changed == "source_bytes":
        child_raw += b"changed"
    else:
        raw = raw.replace(b"financial-part.htm", b"other-part.htm")
        parent = parent.model_copy(update={"source_sha256": content_sha256(raw)})
    with pytest.raises(ValueError):
        NativeReplay().collect_part(parent, raw, part, child_raw)


def test_part_period_conflict_and_wrong_parent_year_remain_rejected(public_linked_part):
    parent, raw, part, child_raw = public_linked_part
    conflicted = child_raw.replace(b"test:RemovedPeriodEndDate", b"dei:DocumentPeriodEndDate")
    conflicted, replacements = re.subn(
        rb'(name="dei:DocumentPeriodEndDate".*?), 2024</ix:nonnumeric>',
        rb"\1, 2023</ix:nonnumeric>",
        conflicted,
        flags=re.DOTALL,
    )
    assert replacements == 1
    changed = part.model_copy(
        update={
            "document": part.document.model_copy(
                update={"source_sha256": content_sha256(conflicted)}
            )
        }
    )
    with pytest.raises(ValueError, match="period_conflicts"):
        NativeReplay().collect_part(parent, raw, changed, conflicted)
    wrong_year_raw = raw.replace(b">2024</ix:nonnumeric>", b">2025</ix:nonnumeric>")
    assert wrong_year_raw != raw
    wrong_parent = parent.model_copy(update={"source_sha256": content_sha256(wrong_year_raw)})
    with pytest.raises(ValueError, match="parent_period_not_unique"):
        NativeReplay().collect_part(wrong_parent, wrong_year_raw, part, child_raw)


def test_source_part_assignment_scope_is_explicit_and_qualification_stays_pending(
    public_linked_part,
):
    parent, raw, part, child_raw = public_linked_part
    metadata = extend_metadata(
        {"documents": [parent.model_dump(mode="json")], "assignments": []},
        [part],
        "annotation-ai-draft-v15",
    )
    assert validated_parts(metadata) == [part]
    assert metadata["source_parts_qualification_verified"] is False
    assert canonical_sha256(metadata) == (
        "e8993c2baa52a7454764fc9c7f6461c394d936c289bc738330974e039f80c402"
    )
    facts, _ = NativeReplay().collect_part(parent, raw, part, child_raw)
    doc = part.document.model_copy(update={"split": "holdout", "exposure": "unseen"})
    assignment = {
        "assignment_id": "part-positive",
        "document_id": parent.document_id,
        "kind": "structured",
        "category": None,
    }
    case = make_case(assignment, doc, facts[0], None)
    item = {
        **assignment,
        "case": case.model_dump(mode="json"),
        "control": None,
        "review": {"status": "pending", "reviewer_id": None, "content_sha256": None},
        "corpus_predicate_receipt_sha256": None,
    }
    with pytest.raises(ValueError, match="预登记分配"):
        content_valid(item, assignment)
    assert (
        content_valid(
            item, assignment, source_documents=assignment_documents(metadata, parent.document_id)
        )
        == case
    )


@pytest.mark.parametrize("attribute", ["contextref", "unitref"])
def test_shared_reference_must_resolve_to_original_declared_resource(public_linked_part, attribute):
    parent, raw, part, child_raw = public_linked_part
    changed_raw, count = re.subn(
        attribute.encode() + rb'="[^"]+"',
        attribute.encode() + b'="missing-original-resource"',
        child_raw,
        count=1,
    )
    assert count == 1 and changed_raw != child_raw
    changed = part.model_copy(
        update={
            "document": part.document.model_copy(
                update={"source_sha256": content_sha256(changed_raw)}
            )
        }
    )
    with pytest.raises(ValueError, match="shared_resource_unresolved"):
        NativeReplay().collect_part(parent, raw, changed, changed_raw)


def test_conflicting_child_context_cannot_override_original_parent(public_linked_part):
    parent, raw, part, child_raw = public_linked_part
    context = re.search(rb"<xbrli:context\b[^>]*>.*?</xbrli:context>", raw, re.DOTALL)
    assert context is not None
    changed_context = context.group().replace(b">0001045810<", b">0000000001<")
    assert changed_context != context.group()
    changed_raw = child_raw.replace(b"</body>", changed_context + b"</body>")
    changed = part.model_copy(
        update={
            "document": part.document.model_copy(
                update={"source_sha256": content_sha256(changed_raw)}
            )
        }
    )
    with pytest.raises(ValueError, match="shared_resource_conflict"):
        NativeReplay().collect_part(parent, raw, changed, changed_raw)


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
