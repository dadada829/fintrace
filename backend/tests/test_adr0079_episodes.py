"""Exercise the isolated M2 storage and authorized lexical baseline."""

import json
from dataclasses import asdict, replace
from datetime import date

import pytest
import pytest_asyncio

from app.config.models import AnswerR06Policy
from app.conversations.episode_store import EpisodeStore
from app.conversations.episodes import (
    EpisodeDraft,
    EpisodeReference,
    EpisodeTopic,
    episode_from_publication,
    episode_query,
)
from app.conversations.materials import load_selected
from app.conversations.schemas import ConversationContext, SubmitTurn
from app.db.models.conversations import ConversationSession, ConversationTurn
from app.errors import RunStateConflictError
from app.facts.models import PeriodPrecision, PeriodType
from app.rag.models import Intent, PeriodWindow
from tests import adr0079_episode_schema
from tests.test_adr0079_publication import _FIRST_QUESTION, _stored, memory_flow  # noqa: F401
from tests.test_adr0079_storage import (
    _apply,
    _session,
    _set_epoch,
    _statement,
    _turn,
    memory_schema,  # noqa: F401
)
from tests.test_conversation_answer_integration import intent, product  # noqa: F401
from tests.test_conversation_repository import conversation_factory  # noqa: F401
from tests.test_conversation_resolver import DOC_A, DOC_B


@pytest.mark.parametrize(
    "question, topics",
    [
        ("把前面谈过的合并资产总计找出来，按报告期取更早的那次。", (EpisodeTopic.BALANCE_SHEET,)),
        ("把之前聊过的合并资产总计继续讲一下。", (EpisodeTopic.BALANCE_SHEET,)),
        ("将上回讨论过的现金流调出来，按照期间选较晚的那一次", (EpisodeTopic.CASH_FLOW,)),
        ("把之前提过的销售净额接着聊下", (EpisodeTopic.REVENUE,)),
        ("把之前聊过的合并资产总计不要继续讲一下。", ()),
        ("把之前聊过的合并资产总计找出来，再算一下今年同比。", None),
        ("把本期合并资产总计继续讲一下。", None),
        ("之前说的收入质量问题呢？", (EpisodeTopic.REVENUE, EpisodeTopic.RISK)),
        ("刚才分析过哪些风险", (EpisodeTopic.RISK,)),
        ("请回顾上次讨论的2023年经营现金流", (EpisodeTopic.CASH_FLOW,)),
        ("那同比呢", None),
        ("继续第三个问题", None),
        ("之前的2024年利润", None),
        ("刚才说的2023年和2024年净利润", ()),
        ("之前说的2024年三季度收入", ()),
        ("刚才聊的宏观政策", ()),
        ("先前说过别读旧收入", ()),
        ("刚才讨论过的现金创造能力", (EpisodeTopic.CASH_FLOW,)),
        ("此前分析过的产生现金的能力", (EpisodeTopic.CASH_FLOW,)),
        ("先前提到的2024年归母净收益", (EpisodeTopic.EARNINGS,)),
        ("刚才说的2025年经营现金流，不用再翻出来", ()),
        ("之前聊的第三个问题：营业收入", ()),
        ("上回说的2024年Q3营收", ()),
        ("上次说的2024年现金流需要回顾", (EpisodeTopic.CASH_FLOW,)),
        ("找一下以前谈到的资产总计", (EpisodeTopic.BALANCE_SHEET,)),
        ("请回看刚才提起的销售净额", (EpisodeTopic.REVENUE,)),
        ("不要回看刚才说到的现金流", None),
        ("找一下2024年资产总计", None),
        ("想看看此前谈过的第三个问题", ()),
        ("回看以前说到的经营现金流，别再翻原文", ()),
        ("回看以前讨论过的第一季度总资产", ()),
        ("请回忆一下我们先前提过的2023年毛利", (EpisodeTopic.EARNINGS,)),
        ("翻下以前说到的2024年负债合计", (EpisodeTopic.BALANCE_SHEET,)),
        ("请将此前谈过的2022年销售净额翻出来吧？", (EpisodeTopic.REVENUE,)),
        ("麻烦帮我翻一翻上回说过的2021年净利润", (EpisodeTopic.EARNINGS,)),
        ("帮我把以前聊过的总资产调出来", (EpisodeTopic.BALANCE_SHEET,)),
        ("请把2022年销售净额找出来", None),
        ("请把之前提到的销售净额算一下", None),
        ("请把之前提到的销售净额找出来，再算今年的同比", None),
        ("别回忆一下上回说过的2023年毛利", None),
        ("请把之前提到的上半年销售净额找出来", ()),
        ("请把之前谈过的2022年和2023年销售净额找出来", ()),
        ("请把之前提到的第二个问题的销售净额找出来", ()),
        ("请把之前提到的2022年销售净额先别找出来", ()),
        ("请将上回说过的销售净额暂不翻出来", ()),
        ("帮我把之前聊过的经营现金流先不要调出来", ()),
        ("请把之前分析过的净利润我不想找出来", ()),
        ("能不能回看一下刚才聊到过的2024年归母净利润", (EpisodeTopic.EARNINGS,)),
        ("我们回忆一下前次分析过的总资产", (EpisodeTopic.BALANCE_SHEET,)),
        ("前面讲到的2023年现金流还有记录吗", (EpisodeTopic.CASH_FLOW,)),
        ("我想把前面聊到的资产总计调出来", (EpisodeTopic.BALANCE_SHEET,)),
        ("总资产，能不能回看刚才聊到的那一节", (EpisodeTopic.BALANCE_SHEET,)),
        ("2021年营业收入：麻烦回忆一下前次讨论过的那一段", (EpisodeTopic.REVENUE,)),
        ("总资产，别翻一下前面分析过的那一段", None),
        ("2021年营业收入，回看一下上回说过的那段，另外算同比", None),
        ("2021年营业收入，回看一下原件", None),
        ("请计算2021年营业收入，回看一下上回说过的那段", None),
        ("2021年营业收入是多少，回看一下上回说过的那段", None),
        ("2021年和2022年销售净额，回看一下上回说过的那段", ()),
        ("二季度营业收入，回看一下上回说过的那段", ()),
        ("第二个问题，回看一下上回说过的那段", ()),
        ("先前聊到的净利润，请不要回看", ()),
        ("总资产，能不能翻看上回说过的那几条吗", (EpisodeTopic.BALANCE_SHEET,)),
        ("请问能把上次讲到的2022年净利润翻出来吗？", (EpisodeTopic.EARNINGS,)),
        ("你还记得前面谈到的2021年营业收入吗", (EpisodeTopic.REVENUE,)),
        ("麻烦你再回顾一下上回聊过的2023年毛利", (EpisodeTopic.EARNINGS,)),
        ("能否帮我调出之前讲过的2020年经营现金流", (EpisodeTopic.CASH_FLOW,)),
        ("我还记得2021年营业收入吗", None),
        ("2023年总资产，别再翻看上回谈过的那几条", None),
        ("把前面讲过的2022年净利润暂时不翻出来吗", ()),
    ],
)
def test_explicit_historical_topic_query(question, topics):
    lookup = episode_query(question)
    if topics is None:
        assert lookup is None
    else:
        assert lookup is not None and lookup.topics == tuple(sorted(topics))


@pytest.mark.parametrize(
    ("question", "order"),
    [
        ("把刚才谈到的资产总计调出来，按报告期选更早的那次。", "earlier"),
        ("前面提过的合并资产总计，接着看报告期更晚的那次。", "later"),
        ("前面问过的合并资产总计，选报告期较早的那次。", "earlier"),
    ],
)
def test_explicit_historical_period_order(question, order):
    lookup = episode_query(question)
    assert lookup is not None and lookup.period_order == order
    assert lookup.year is None and "metric:total_assets" in lookup.terms


async def _schema(factory, operation):
    async with factory.begin() as db:
        connection = await db.connection()
        await connection.run_sync(_apply, operation)


@pytest_asyncio.fixture
async def episode_schema(memory_schema):  # noqa: F811
    factory, session_id, _, _ = memory_schema
    await _schema(factory, adr0079_episode_schema.upgrade)
    try:
        yield factory, session_id
    finally:
        await _schema(factory, adr0079_episode_schema.downgrade)


async def _record(
    db,
    session,
    seq,
    doc,
    topic,
    metric,
    *,
    dependencies=None,
    principal="alice",
    year=2024,
    intent=Intent.FACT_QUERY,
):
    turn_id = await _turn(db, session, seq, epoch=1)
    dependencies = dependencies if dependencies is not None else (doc.source,)
    await _statement(
        db,
        """
        UPDATE conversation_turns SET sufficiency='sufficient', context_version_used=:version,
            answer_snapshot='{}', evidence_bundle_id='fixture-bundle',
            source_dependencies=CAST(:sources AS jsonb) WHERE turn_id=:turn
        """,
        turn=turn_id,
        version=seq - 1,
        sources=json.dumps([source.model_dump(mode="json") for source in dependencies]),
    )
    await _statement(
        db,
        """
        UPDATE conversation_sessions SET last_admitted_turn_seq=:seq, last_turn_seq=:seq,
            context_version=:seq WHERE session_id=:session
        """,
        seq=seq,
        session=session,
    )
    candidate = EpisodeDraft(
        doc.entity_id,
        topic,
        metric,
        intent,
        PeriodWindow(
            PeriodType.DURATION, date(year, 1, 1), date(year, 12, 31), PeriodPrecision.EXACT
        ),
        (EpisodeReference(evidence_id="verified", doc_id=doc.source.doc_id, quote_hash="a" * 64),),
        dependencies,
    )
    store = EpisodeStore(db, principal, session)
    assert await store.publish(turn_id, candidate) == turn_id
    assert await store.publish(turn_id, candidate) is None
    return turn_id


@pytest.mark.integration
async def test_sql_ranks_only_authorized_episodes_and_rechecks_revisions(episode_schema):
    factory, session = episode_schema
    async with factory.begin() as db:
        await _set_epoch(db, session)
        first = await _record(db, session, 2, DOC_A, EpisodeTopic.REVENUE, "net_sales")
        recent = await _record(
            db,
            session,
            3,
            DOC_A,
            EpisodeTopic.REVENUE,
            "total_revenue",
            dependencies=(DOC_A.source, DOC_B.source),
        )
        cash = await _record(db, session, 4, DOC_B, EpisodeTopic.CASH_FLOW, "cfo_operating")
        foreign = await _session(db, principal="bob")
        await _set_epoch(db, foreign)
        await _record(db, foreign, 5, DOC_A, EpisodeTopic.REVENUE, "total_revenue", principal="bob")

        topics = episode_query("之前说过的2024年营收")
        assert topics is not None and topics.year == 2024
        store = EpisodeStore(db, "alice", session)
        ranked = await store.search(topics, (DOC_A, DOC_B))
        assert [row.episode_id for row in ranked] == [recent, first]
        assert [row.episode_id for row in await store.search(topics, (DOC_A, DOC_B), limit=1)] == [
            recent
        ]
        assert await store.search(topics, (DOC_A, DOC_B), entity_id=DOC_B.entity_id) == ()
        assert await store.search(episode_query("刚才聊的2023年营收"), (DOC_A, DOC_B)) == ()
        assert [
            row.episode_id
            for row in await store.search(
                episode_query("刚才分析过的现金流"),
                (DOC_A, DOC_B),
            )
        ] == [cash]
        assert await EpisodeStore(db, "bob", session).search(topics, (DOC_A, DOC_B)) == ()
        assert await EpisodeStore(db, "alice", foreign).search(topics, (DOC_A, DOC_B)) == ()
        assert await store.search(topics, (DOC_A, DOC_A)) == ()
        assert await store.revalidate(ranked[0], (DOC_A, DOC_B), lock=True) == ranked[0]

        changed = replace(DOC_B, source=DOC_B.source.model_copy(update={"locator_version": "v2"}))
        assert [row.episode_id for row in await store.search(topics, (DOC_A, changed))] == [first]
        assert await store.revalidate(ranked[0], (DOC_A, changed)) is None
        await _statement(
            db,
            "UPDATE conversation_sessions SET selected_doc_ids=ARRAY[:doc]::uuid[] "
            "WHERE session_id=:session",
            doc=DOC_A.source.doc_id,
            session=session,
        )
        assert await store.revalidate(ranked[0], (DOC_A, DOC_B)) is None
        await _statement(
            db,
            "UPDATE memory_episodes SET revision=2, pending_index_revision=2 "
            "WHERE episode_id=:episode",
            episode=first,
        )
        assert await store.revalidate(ranked[1], (DOC_A, DOC_B)) is None
        await _statement(
            db,
            "UPDATE conversation_sessions SET expires_at=now() WHERE session_id=:session",
            session=session,
        )
        assert await store.search(topics, (DOC_A, DOC_B)) == ()
        await _statement(
            db,
            "UPDATE conversation_sessions SET expires_at=NULL WHERE session_id=:session",
            session=session,
        )
        await _set_epoch(db, session, 2)
        assert await store.search(topics, (DOC_A, DOC_B)) == ()


@pytest.mark.integration
async def test_qualified_profit_never_falls_back_to_total_profit(episode_schema):
    factory, session = episode_schema
    async with factory.begin() as db:
        await _set_epoch(db, session)
        total = await _record(db, session, 2, DOC_A, EpisodeTopic.EARNINGS, "net_income")
        store = EpisodeStore(db, "alice", session)
        qualified = episode_query("先前提到的2024年归母净收益")
        assert qualified is not None
        assert qualified.required_metrics == ("net_income_attributable_parent",)
        assert "metric:net_income" not in qualified.terms
        assert await store.search(qualified, (DOC_A,)) == ()

        parent = await _record(
            db,
            session,
            3,
            DOC_A,
            EpisodeTopic.EARNINGS,
            "net_income_attributable_parent",
        )
        for question in (
            "先前提到的2024年归母净收益",
            "上次说过的归母 净利润",
            "刚才聊过的归属于母公司股东的净利润",
            "请回看上回提起的归属于母公司所有者的净利润",
        ):
            results = await store.search(episode_query(question), (DOC_A,))
            assert [result.episode_id for result in results] == [parent]
        assert (await store.search(episode_query("刚才讨论过的净利润"), (DOC_A,)))[
            0
        ].episode_id == total

        gross = episode_query("上回说的减去销售成本以后剩下多少钱")
        assert gross is not None
        assert gross.required_metrics == ("gross_profit",)
        assert await store.search(gross, (DOC_A,)) == ()

        sales = episode_query("回看刚才谈到的2024年销售净额")
        assert sales is not None
        assert sales.required_metrics == ("net_sales",)
        await _record(db, session, 4, DOC_A, EpisodeTopic.REVENUE, "total_revenue")
        assert await store.search(sales, (DOC_A,)) == ()
        net_sales = await _record(db, session, 5, DOC_A, EpisodeTopic.REVENUE, "net_sales")
        assert [row.episode_id for row in await store.search(sales, (DOC_A,))] == [net_sales]
        command = episode_query("请把刚才谈到的2024年销售净额找出来")
        assert command == sales
        trailing = episode_query("2024年销售净额，能不能翻一下上回聊到的那一段")
        assert trailing == sales


@pytest.mark.integration
@pytest.mark.parametrize(
    "product,abort,topic",
    [
        (None, False, EpisodeTopic.REVENUE),
        (None, True, EpisodeTopic.REVENUE),
        ("r06", False, EpisodeTopic.RISK),
    ],
    indirect=["product"],
)
async def test_episode_is_computed_and_committed_with_the_actual_answer(
    memory_flow,  # noqa: F811
    monkeypatch,
    abort,
    topic,
):
    flow, writes, execute, first, _, _ = memory_flow
    factory = flow.factory
    question, recall = _FIRST_QUESTION, "之前聊过的营收"
    if topic == EpisodeTopic.RISK:
        flow.config.answer_synthesis.r06_policy = AnswerR06Policy(
            revenue_metric="total_revenue",
            max_period_day_difference=1,
            divergence_threshold="0.05",
        )
        question = "Upload Test Inc. 2025年合并营业收入与经营现金流增速是否背离？"
        recall = "刚才分析过哪些风险"
    await _schema(factory, adr0079_episode_schema.upgrade)
    try:
        publish_focus = writes.publish

        async def publish(db, session, turn, context):
            await publish_focus(db, session, turn, context)
            draft = episode_from_publication(turn, context)
            assert draft is not None and draft.topic == topic
            assert episode_from_publication(turn, context, used_preference=True) is None
            assert (
                await EpisodeStore(db, "alice", session.session_id).publish(turn.turn_id, draft)
                == turn.turn_id
            )
            if abort:
                raise RunStateConflictError("注入情景发布故障")

        monkeypatch.setattr(writes, "publish", publish)
        body = SubmitTurn.model_validate(intent(question, version=1))

        async def submit():
            return await flow.submit(writes.session_id, body, execute=execute, budget_seconds=15)

        if abort:
            with pytest.raises(RunStateConflictError, match="注入情景发布故障"):
                await submit()
        else:
            saved = await submit()
            assert saved.sufficiency == "sufficient" and await submit() == saved

        _, turn, focuses, _, calls = await _stored(flow, writes)
        async with factory() as db:
            rows = (
                await _statement(
                    db,
                    """
                SELECT episode_id, source_seq, revision, pending_index_revision FROM memory_episodes
                """,
                )
            ).all()
            assert calls == 0
            if abort:
                assert (
                    rows == []
                    and turn.execution_status == "failed"
                    and turn.answer_snapshot is None
                )
                assert len(focuses) == 1 and focuses[0].last_seq == 1
                return
            assert [tuple(row) for row in rows] == [(saved.turn_id, 2, 1, 1)]
            assert rows[0].episode_id != first.turn_id
            owner = await db.get(ConversationSession, writes.session_id)
            docs = await load_selected(db, await flow._visible(db, set(owner.selected_doc_ids)))
            store = EpisodeStore(db, "alice", writes.session_id)
            (found,) = await store.search(episode_query(recall), docs)
            assert found.topic == topic
            assert found.source_turn_id == saved.turn_id and found.references
            assert not {"answer", "value", "quote", "question"} & asdict(found).keys()

            published = await db.get(ConversationTurn, saved.turn_id)
            context = ConversationContext.from_storage(owner.context, owner.context_schema_version)
            assert episode_from_publication(published, context) is not None
            published.answer_snapshot = {**published.answer_snapshot, "citations": []}
            assert episode_from_publication(published, context) is None
            published.answer_snapshot = turn.answer_snapshot
            published.sufficiency = "insufficient"
            assert episode_from_publication(published, context) is None
    finally:
        await _schema(factory, adr0079_episode_schema.downgrade)
