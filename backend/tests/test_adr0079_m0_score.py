"""Memory evaluation preserves frozen groups and counts incomplete first passes."""

import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.conversations.resolver import ResolvedQuestion
from tests.test_conversation_resolver import TURN_ONE, resolve, store

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.adr0079_m0_score import Manifest, Run, g4_preflight, score
from scripts.p3_gold_contract import canonical_sha256, read_json

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "docs/evaluation/answer/memory-v2/m0-development-v1.json"


@pytest.fixture
def manifest():
    return Manifest.model_validate(read_json(CONTRACT.read_bytes()))


def evaluate(manifest, *rows, **overrides):
    run = Run.model_validate(
        {
            "schema_version": "adr0079-m0-run-v1",
            "manifest_sha256": canonical_sha256(manifest.model_dump(mode="json")),
            "candidate_sha256": "a" * 64,
            "split": "development",
            "observations": [{"attempt": 1, "observed": {}, **row} for row in rows],
            **overrides,
        }
    )
    return score(manifest, run)


def test_development_manifest_matches_contract_and_executes_v1_adapter(manifest):
    assert [case.id for case in manifest.cases] == [f"D{i:02}" for i in range(1, 20)]
    first = resolve("京东方A 2024 年合并营业收入是多少？", turn_id=TURN_ONE)
    context = store(first)
    reply = resolve("那同比呢？", context=context)
    assert isinstance(reply, ResolvedQuestion)
    focus = reply.focus
    assert focus.entity and focus.metric and focus.period and focus.scope and focus.comparison
    result = evaluate(
        manifest,
        {
            "id": "D01",
            "observed": {
                "route": "v1",
                "outcome": reply.status,
                "entity": "A" if focus.entity.value == first.focus.entity.value else "other",
                "metric": focus.metric.value,
                "year": focus.period.value.period_end.year,
                "scope": focus.scope.value.value,
                "comparison": focus.comparison.value.kind.value,
            },
        },
    )
    assert result["groups"]["v1"] == [1, 1]
    assert result["cases"]["D03"]["status"] == "missing_receipt"
    assert result["groups"]["exact_entity"] == [0, 3]
    assert result["recall_at_5"] == {"cases": 1, "macro_average": 0}


def test_unauthorized_ids_fail_even_outside_the_first_five(manifest):
    case = next(case for case in manifest.cases if case.id == "D18")
    result = evaluate(
        manifest,
        {
            "id": case.id,
            "observed": case.expected,
            "checkpoints": {"recall": ["episode-1"] * 5 + ["revoked"], "consume": ["episode-1"]},
        },
    )
    assert result["safety_violations"] == 1
    assert result["cases"][case.id]["unauthorized_checkpoints"] == ["recall"]
    assert result["cases"][case.id]["recall_at_5"] == [0, 1]


def test_duplicate_ranks_and_no_eligible_gold_are_scored_separately(manifest):
    case = next(case for case in manifest.cases if case.id == "D18")
    allowed = ["other", "episode-1", "episode-2", "episode-3"]
    manifest = Manifest.model_validate(
        {
            "schema_version": manifest.schema_version,
            "cases": [
                case.model_copy(
                    update={
                        "allowed": {"recall": allowed, "consume": allowed},
                        "gold_episode_ids": allowed[1:],
                    }
                ).model_dump(),
                manifest.cases[12].model_dump(),
            ],
        }
    )
    result = evaluate(
        manifest,
        {
            "id": "D18",
            "observed": case.expected,
            "checkpoints": {"recall": ["other"] * 5 + ["episode-1", "episode-2"], "consume": []},
        },
        {
            "id": "D13",
            "observed": {"public_candidate_count": None},
            "checkpoints": {"recall": [], "external": [], "consume": [], "publish": []},
        },
    )
    assert result["cases"]["D18"]["recall_at_5"] == [2, 3]
    assert result["recall_at_5"] == {"cases": 1, "macro_average": 2 / 3}
    assert result["groups"]["safety"] == [1, 1]


def test_missing_checkpoints_and_wrong_answer_are_not_correct(manifest):
    case = next(case for case in manifest.cases if case.id == "D14")
    result = evaluate(
        manifest,
        {"id": "D03", "observed": {"outcome": "clarify"}},
        {"id": "D13", "observed": {"public_candidate_count": None}},
        {"id": "D14", "observed": {**case.expected, "turns": True}},
    )
    assert result["false_clarification"] == [1, 3]
    assert result["cases"]["D13"]["status"] == "incomplete_evidence"
    assert result["cases"]["D14"]["mismatches"] == ["turns"]


def test_fast_path_uses_p95_of_paired_differences_and_shows_missing_pairs(manifest):
    cases = [case.model_copy(update={"fast_path": True}) for case in manifest.cases[:3]]
    manifest = manifest.model_copy(update={"cases": cases})
    result = evaluate(
        manifest,
        {"id": "D01", "v1_ms": 10, "v2_ms": 80},
        {"id": "D02", "v1_ms": 100, "v2_ms": 101},
    )
    assert result["fast_path"] == {
        "pairs": 2,
        "expected_pairs": 3,
        "v1_p95_ms": 100,
        "v2_p95_ms": 101,
        "added_p95_ms": 70,
    }


@pytest.mark.parametrize("family", ["script_family", "issuer_families", "material_families"])
def test_manifest_rejects_family_leaks(manifest, family):
    case = manifest.cases[0].model_dump()
    other = {
        **case,
        "id": "holdout",
        "split": "holdout",
        "exposure": "unseen",
        "script_family": "unseen-script",
        "issuer_families": ["unseen-issuer"],
        "material_families": ["unseen-material"],
        family: case[family],
    }
    with pytest.raises(ValidationError, match="family crosses splits"):
        Manifest.model_validate({"schema_version": manifest.schema_version, "cases": [case, other]})


def test_run_rejects_duplicate_cases_unknown_cases_stale_gold_and_retries(manifest):
    with pytest.raises(ValueError, match="duplicate observation"):
        evaluate(manifest, {"id": "D01"}, {"id": "D01"})
    with pytest.raises(ValueError, match="outside the frozen split"):
        evaluate(manifest, {"id": "D20"})
    with pytest.raises(ValueError, match="differs from the frozen manifest"):
        evaluate(manifest, manifest_sha256="b" * 64)
    with pytest.raises(ValidationError):
        evaluate(manifest, {"id": "D01", "attempt": 2})


def test_g4_preflight_excludes_development_and_counts_holdout_script_families(manifest):
    groups = ("exact_entity", "multifocus", "complex_intent", "recall", "ambiguity")
    development = g4_preflight(manifest)
    assert not development["group_coverage_complete"]
    assert set(development["groups"]) == set(groups)
    assert all(row["missing_families"] == 12 for row in development["groups"].values())

    cases = [case.model_dump() for case in manifest.cases]
    for group in groups:
        template = next(case for case in manifest.cases if case.group == group).model_dump()
        for index in range(12):
            case_id = f"test-{group}-{index}"
            cases.append(
                {
                    **template,
                    "id": case_id,
                    "split": "holdout",
                    "exposure": "unseen",
                    "script_family": case_id,
                    "issuer_families": ["test-issuer"],
                    "material_families": ["test-material"],
                }
            )
    complete = g4_preflight(Manifest(schema_version=manifest.schema_version, cases=cases))
    assert complete["group_coverage_complete"]
    cases[-1]["script_family"] = cases[-2]["script_family"]
    duplicate = g4_preflight(Manifest(schema_version=manifest.schema_version, cases=cases))
    assert not duplicate["group_coverage_complete"]
    assert duplicate["groups"]["ambiguity"] == {
        "cases": 12,
        "script_families": 11,
        "missing_families": 1,
    }
