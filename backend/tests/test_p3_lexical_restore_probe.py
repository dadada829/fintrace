"""合并恢复的原型保持边界、数值词项、空结果与失败传播。"""

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import DBAPIError

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import p3_lexical_restore_probe as probe
from scripts.p3_ts_rank import _build_restoring_stmt
from scripts.p3_ts_rank import retrieve_ts_rank as retrieve_lexical_channel


@pytest.fixture(params=["prototype", "prior_default", "table_absorbed"])
def implementation(request):
    return {
        "prototype": probe.retrieve_restoring,
        "prior_default": retrieve_lexical_channel,
        "table_absorbed": probe.retrieve_table_absorbed,
    }[request.param]


class Session:
    def __init__(
        self,
        mode="auto",
        *,
        error=None,
        original="'regulatory' & '2025' | 'regulatory'",
        empty=False,
        restore_error=None,
        wrong_mode=False,
        bad_score=False,
    ):
        self.mode, self.original = mode, original
        self.error, self.empty, self.restore_error = error, empty, restore_error
        self.wrong_mode, self.bad_score = wrong_mode, bad_score
        self.calls = []

    async def execute(self, stmt, params=None):
        self.calls.append((str(stmt), params))
        if "current_setting" in str(stmt):
            previous, self.mode = self.mode, "force_custom_plan"
            return SimpleNamespace(one=lambda: (previous, self.mode, self.original))
        if str(stmt).startswith("SELECT set_config"):
            if self.restore_error:
                raise self.restore_error
            self.mode = params["previous_mode"]
            return SimpleNamespace()
        if self.error:
            raise self.error
        self.mode = "incorrect" if self.wrong_mode else params["previous_mode"]
        row = SimpleNamespace(
            chunk_id=None if self.empty else UUID(int=2),
            text=None if self.empty else "original source",
            score=None if self.empty else "bad" if self.bad_score else 0.5,
            restored_mode=self.mode,
        )
        return SimpleNamespace(all=lambda: [row])


async def retrieve(session, implementation, space=probe.EvidenceSpace.NARRATIVE):
    return await implementation(
        session, "regulatory jurisdictions 2025", allowed_doc_ids=[UUID(int=1)], space=space
    )


@pytest.mark.parametrize("space", list(probe.EvidenceSpace))
@pytest.mark.parametrize("mode", ["auto", "force_generic_plan", "force_custom_plan"])
@pytest.mark.parametrize("empty", [False, True])
async def test_two_round_trips_restore_every_mode_and_zero_results(
    space, mode, empty, implementation
):
    session = Session(mode, empty=empty)
    result = await retrieve(session, implementation, space)
    assert len(session.calls) == 2 and session.mode == mode
    if isinstance(result, probe.RestoreResult):
        assert result.previous_mode == result.restored_mode == mode
    else:
        assert result.requested == (40 if space is probe.EvidenceSpace.NARRATIVE else 30)
        assert result.shortfall_reason == "lexical_corpus_exhausted"
        assert result.rule_version == "v3_strict_union_any_text"
        assert result.scoring_source == "lexical_ts_rank"
    assert result.returned == (0 if empty else 1)
    assert session.calls[1][1]["score_tsquery"] == "'2025' | 'regulatory'"
    assert session.calls[1][1]["prepared_tsquery"] == (
        "'regulatory'"
        if space is probe.EvidenceSpace.NARRATIVE
        or implementation in {probe.retrieve_table_absorbed, retrieve_lexical_channel}
        else session.original
    )
    if not empty:
        assert result.candidates[0].score == 0.5 and result.candidates[0].text == "original source"


@pytest.mark.parametrize(
    "space,limit", [(probe.EvidenceSpace.NARRATIVE, 40), (probe.EvidenceSpace.TABLE, 30)]
)
@pytest.mark.parametrize("production", [False, True])
def test_restoring_cte_guarantees_a_left_row_and_preserves_inner_and_outer_order(
    space, limit, production
):
    stmt = (
        _build_restoring_stmt(allowed_doc_ids=[UUID(int=1)], space=space, limit=limit)
        if production
        else probe.restoring_statement([UUID(int=1)], space, limit)
    )
    compiled = stmt.compile(dialect=postgresql.dialect())
    sql = str(compiled)
    assert "WITH restored AS MATERIALIZED" in sql
    assert "FROM restored LEFT OUTER JOIN LATERAL" in sql
    assert "ORDER BY score DESC, chunks.chunk_id ASC" in sql
    assert "ORDER BY ranked.score DESC, ranked.chunk_id ASC" in sql
    assert "chunks.doc_id IN" in sql and "chunks.chunk_type IN" in sql
    assert compiled.params["param_1"] == limit
    assert compiled.params["set_config_1"] == "plan_cache_mode"
    assert compiled.params["set_config_2"] is True


async def test_missing_restore_receipt_is_failure_even_when_no_candidates(implementation):
    class MissingReceipt(Session):
        async def execute(self, stmt, params=None):
            result = await super().execute(stmt, params)
            return (
                SimpleNamespace(all=lambda: []) if str(stmt).startswith("WITH restored") else result
            )

    session = MissingReceipt()
    with pytest.raises(ValueError, match="verified"):
        await retrieve(session, implementation)
    assert len(session.calls) == 3 and session.mode == "auto"


@pytest.mark.parametrize("space", list(probe.EvidenceSpace))
async def test_reference_preserves_three_round_trips_after_production_promotion(space):
    class ReferenceSession(Session):
        async def execute(self, stmt, params=None):
            if str(stmt).startswith("SELECT chunks.chunk_id"):
                self.calls.append((str(stmt), params))
                assert self.mode == "force_custom_plan" and "previous_mode" not in params
                return SimpleNamespace(
                    all=lambda: [
                        SimpleNamespace(chunk_id=UUID(int=2), text="original source", score=0.5)
                    ]
                )
            return await super().execute(stmt, params)

    session = ReferenceSession()
    reference = await retrieve(session, probe.retrieve_separate_reference, space)
    assert len(session.calls) == 3 and session.mode == "auto"
    production = await retrieve(Session(), retrieve_lexical_channel, space)
    assert reference.candidates == production.candidates


@pytest.mark.parametrize(
    "error", [DBAPIError("query", {}, RuntimeError("fixture")), asyncio.CancelledError()]
)
async def test_failed_database_or_cancellation_never_runs_cleanup_in_broken_transaction(
    error, implementation
):
    session = Session(error=error)
    with pytest.raises(type(error)) as caught:
        await retrieve(session, implementation)
    assert caught.value is error and len(session.calls) == 2


async def test_python_failure_before_restoration_keeps_original_error_when_cleanup_also_fails(
    caplog,
    implementation,
):
    original = RuntimeError("original fixture failure")
    session = Session(error=original, restore_error=RuntimeError("cleanup fixture failure"))
    with pytest.raises(RuntimeError) as caught:
        await retrieve(session, implementation)
    assert caught.value is original and len(session.calls) == 3
    assert (
        "lexical_restore_probe_cleanup_failed"
        if implementation is probe.retrieve_restoring
        else "lexical_plan_restore_failed"
    ) in caplog.text


@pytest.mark.parametrize("fault", ["invalid_native", "wrong_restore", "bad_score"])
async def test_failed_preparation_or_unverified_restore_or_bad_row_cannot_be_success(
    fault, implementation
):
    session = Session(
        original=None if fault == "invalid_native" else "'regulatory'",
        wrong_mode=fault == "wrong_restore",
        bad_score=fault == "bad_score",
    )
    with pytest.raises((TypeError, ValueError)):
        await retrieve(session, implementation)
    assert session.mode == "auto"
    assert len(session.calls) == (3 if fault == "wrong_restore" else 2)


@pytest.mark.parametrize(
    "query,docs,limit",
    [("", [], None), ("...", [], None), ("public", [], None), ("public", [UUID(int=1)], 0)],
)
async def test_empty_query_and_bad_scope_or_limit_never_change_settings(
    query, docs, limit, implementation
):
    session = Session()
    if query in {"", "..."}:
        result = await implementation(
            session, query, allowed_doc_ids=docs, space=probe.EvidenceSpace.NARRATIVE, limit=limit
        )
        assert result.returned == 0
    else:
        with pytest.raises(ValueError):
            await implementation(
                session,
                query,
                allowed_doc_ids=docs,
                space=probe.EvidenceSpace.NARRATIVE,
                limit=limit,
            )
    assert session.calls == [] and session.mode == "auto"


@pytest.mark.parametrize("space", list(probe.EvidenceSpace))
async def test_table_adapter_changes_only_a_copied_filter_binding(space):
    calls = []

    async def execute(stmt, parameters):
        calls.append((stmt, parameters))
        return "unchanged-result"

    stmt = probe.restoring_statement([UUID(int=1)], space, 7)
    parameters = {
        "prepared_tsquery": "'a' & '2025' | 'a'",
        "score_tsquery": "'2025' | 'a'",
        "previous_mode": "force_generic_plan",
    }
    original = dict(parameters)
    adapter = probe.TableFilterSession(SimpleNamespace(execute=execute), space)
    assert await adapter.execute(stmt, parameters) == "unchanged-result"
    assert parameters == original and calls[0][0] is stmt
    assert calls[0][1]["score_tsquery"] == original["score_tsquery"]
    assert calls[0][1]["previous_mode"] == original["previous_mode"]
    assert calls[0][1]["prepared_tsquery"] == (
        "'a'" if space is probe.EvidenceSpace.TABLE else original["prepared_tsquery"]
    )
    if space is probe.EvidenceSpace.NARRATIVE:
        assert calls[0][1] is parameters


@pytest.mark.parametrize("parameters", [None, {}, {"prepared_tsquery": None}])
async def test_table_adapter_rejects_invalid_native_binding_before_sql(parameters):
    async def execute(*_args):
        raise AssertionError("unexpected database access")

    adapter = probe.TableFilterSession(SimpleNamespace(execute=execute), probe.EvidenceSpace.TABLE)
    with pytest.raises((ValueError, TypeError)):
        await adapter.execute(
            probe.restoring_statement([UUID(int=1)], probe.EvidenceSpace.TABLE, 7), parameters
        )
