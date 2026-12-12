"""Project published turns to controlled episodic-memory fields and query terms."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError

from app.api.schemas.retrieve import EvidenceBundleModel, SourceFragmentModel
from app.conversations.history import history_reference
from app.conversations.resolver import is_subjectless_metric_question
from app.conversations.schemas import ConversationContext, SourceIdentity
from app.db.models.conversations import ConversationTurn
from app.rag.models import Intent, PeriodWindow


class EpisodeTopic(StrEnum):
    REVENUE = "revenue"
    EARNINGS = "earnings"
    CASH_FLOW = "cash_flow"
    BALANCE_SHEET = "balance_sheet"
    RISK = "risk"


_TOPIC_ALIASES = {
    EpisodeTopic.REVENUE: ("收入", "营收", "销售额", "revenue", "sales"),
    EpisodeTopic.EARNINGS: ("利润", "毛利", "盈利", "profit", "earnings"),
    EpisodeTopic.CASH_FLOW: ("现金流", "现金创造能力", "产生现金的能力", "cash flow"),
    EpisodeTopic.BALANCE_SHEET: ("资产", "负债", "权益", "assets", "liabilities"),
    EpisodeTopic.RISK: ("风险", "收入质量", "背离", "risk"),
}
_PARENT_INCOME = "net_income_attributable_parent"
_PARENT_ALIASES = (
    "归母净利润",
    "归母净收益",
    "归属于母公司股东的净利润",
    "归属于母公司所有者的净利润",
    "net income attributable to parent",
)
_NET_SALES_QUALIFIER = "销售净额"
_METRICS = {
    "total_revenue": (EpisodeTopic.REVENUE, ("营业收入", "营收")),
    "total_operating_revenue": (EpisodeTopic.REVENUE, ("营业总收入",)),
    "net_sales": (EpisodeTopic.REVENUE, ("销售收入", _NET_SALES_QUALIFIER, "net sales")),
    "net_income": (EpisodeTopic.EARNINGS, ("净利润", "net income")),
    _PARENT_INCOME: (EpisodeTopic.EARNINGS, _PARENT_ALIASES),
    "gross_profit": (EpisodeTopic.EARNINGS, ("毛利", "gross profit")),
    "cfo_operating": (EpisodeTopic.CASH_FLOW, ("经营现金流", "经营活动现金流")),
    "total_assets": (EpisodeTopic.BALANCE_SHEET, ("总资产", "资产总计", "total assets")),
    "total_liabilities": (EpisodeTopic.BALANCE_SHEET, ("总负债", "负债合计")),
}
_HISTORY_REFERENCE = (
    r"(?:我们\s*)?(?:之前|以前|上[回次]|刚才|刚刚|先前|此前|前[面次])"
    r"(?:\s*我们)?\s*(?:提[到起]?|说到?|谈到?|讲到?|聊到?|问|看|分析|讨论|回顾)(?:过的|过|的)"
)
_REQUEST_LEAD = (
    r"(?:(?:请问?|麻烦)\s*)?(?:(?:我们?|你们?)\s*)?"
    r"(?:(?:能不能|可不可以|能否|可以|能|想)\s*)?(?:帮我\s*)?"
)
_RETRIEVE_ACTION = r"(?:找|翻|调)出(?:来)?"
_RECALL_ACTION = (
    rf"(?:再\s*)?(?:还记得|看看|翻一翻|找一找|{_RETRIEVE_ACTION}|"
    r"(?:回顾|回看|回忆|翻看|翻|找)(?:一下|下)?)"
)
_QUESTION_END = r"\s*(?:吧|好吗|可以吗|吗)?[。！？.!?]*"
_HISTORY = re.compile(rf"{_REQUEST_LEAD}(?:{_RECALL_ACTION}\s*)?{_HISTORY_REFERENCE}")
_HISTORY_CONTINUE = r"(?:继续|接着)\s*(?:讲|说|聊|看)(?:一下|下)?"
_HISTORY_PERIOD_ORDER = (
    r"[，,]\s*(?:(?:按|按照)\s*(?:报告期|财报期|期间)\s*(?:取|选|看)"
    r"|(?:取|选|看)\s*(?:报告期|财报期|期间)"
    r"|(?:继续|接着)?\s*(?:讲|说|看)\s*(?:报告期|财报期|期间))\s*"
    r"(?:更|较)(?P<order>早|晚)的?那(?:一)?次"
)
_PERIOD_ORDER_SUFFIX = re.compile(rf"{_HISTORY_PERIOD_ORDER}{_QUESTION_END}$")
_HISTORY_OBJECT_COMMAND = re.compile(
    rf"{_REQUEST_LEAD}[把将]\s*{_HISTORY_REFERENCE}\s*(?P<topic>[^，,。！？!?；;：:\n]+?)\s*"
    rf"(?:{_RETRIEVE_ACTION}(?:{_HISTORY_PERIOD_ORDER})?|{_HISTORY_CONTINUE}){_QUESTION_END}"
)
_HISTORY_TOPIC_FIRST = re.compile(
    rf"(?P<topic>[^，,。！？!?；;：:\n]+?)\s*[，,：:]\s*"
    rf"{_REQUEST_LEAD}{_RECALL_ACTION}\s*{_HISTORY_REFERENCE}\s*"
    rf"(?:那|这)(?:一|两|几|[2-5])?(?:段|条|节|部分|个话题){_QUESTION_END}"
)
_FRESH_TOPIC_REQUEST = re.compile(
    rf"{_REQUEST_LEAD}(?:给我|替我)?\s*(?:重算|计算|算|比较|分析|预测|解释|查)"
)
_FRESH_TOPIC_QUESTION = re.compile(r"(?:是多少|有多少|是多少呢|怎么算|怎么样|如何)\s*$")
_YEAR = re.compile(r"(?<!\d)(20\d{2}|19\d{2})\s*年")
_SUBANNUAL = re.compile(r"季度|半年|[一二三四1234]季|(?<![a-z0-9])q[1-4](?![a-z0-9])")
# 能不能 is a request form. A standalone 不能 still declines recall.
_SKIP_HISTORY = re.compile(
    r"(?:(?<!能)不(?:用|必|需要|要|能)?|无(?:需|须)|别|禁止|停止)\s*"
    r"(?:(?:先|再|继续|回头|回去|帮我|想|打算)\s*){0,4}"
    r"(?:[把将][^，。！？；,!?;\n]{0,12})?"
    r"(?:回顾|回看|复述|翻|读|查|调取|调出|提及|找|回忆|看|讲|说|聊)"
)
_TOPIC_PARAPHRASES = {
    EpisodeTopic.REVENUE: re.compile(
        r"(?:做生意|做买卖|卖货|卖产品|销售商品|出售商品)"
        r"[^，。！？；,!?;\n]{0,12}(?:进账|进来的钱|所得|营业款|卖了多少钱)"
    ),
    EpisodeTopic.EARNINGS: re.compile(r"(?:最后|最终)赚到手"),
    EpisodeTopic.CASH_FLOW: re.compile(
        r"(?:日常经营|日常运转|主营业务|经营运转)"
        r"[^，。！？；,!?;\n]{0,12}(?:带回|带来|收支相抵|收支相减)"
        r"[^，。！？；,!?;\n]{0,10}(?:现款|现钱|现金|钱)"
    ),
}
_AFTER_COST = r"(?:之后|以后|后)?\s*(?:还|能|所)?\s*(?:赚|剩|留下)"
_METRIC_PARAPHRASES = {
    "net_income": re.compile(
        r"(?:减去|扣完|扣除|刨去)(?:各项|全部|所有)?(?:开支|成本|费用)"
        r"(?:和|跟|及|以及|、)(?:税费|税金|税款|税)" + _AFTER_COST
    ),
    "gross_profit": re.compile(
        r"(?:"
        r"(?:减去|扣掉|扣除|刨去)(?:卖出货物的|商品的?|产品的?)?(?:直接成本|销售成本)"
        r"|(?:把)?(?:直接成本|销售成本)(?:减掉|扣掉|扣除))" + _AFTER_COST
    ),
    "total_assets": re.compile(
        r"全部家当|一共拥有多少家当|(?:各种|全部|所有)财产(?:加在一起|合计|总共)"
    ),
    "total_liabilities": re.compile(
        r"(?:所有|全部)欠款(?:加起来|合计|一共)"
        r"|(?:还欠外面|欠别人的)(?:钱)?(?:加起来|合计|一共|总共)(?:有)?(?:多少|的钱)"
        r"|(?:一共|总共)(?:还)?欠(?:了)?多少债"
    ),
}
_SOURCES = TypeAdapter(list[SourceIdentity])


class EpisodeReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    evidence_id: str
    doc_id: UUID
    quote_hash: str


@dataclass(frozen=True)
class EpisodeDraft:
    entity_id: UUID
    topic: EpisodeTopic
    metric_code: str | None
    intent: Intent
    period: PeriodWindow
    references: tuple[EpisodeReference, ...]
    dependencies: tuple[SourceIdentity, ...]

    @property
    def terms(self) -> tuple[str, ...]:
        terms = [f"topic:{self.topic.value}"]
        if self.metric_code is not None:
            terms.append(f"metric:{self.metric_code}")
        if self.intent == Intent.COMPUTE:
            terms.append("intent:compute")
        return tuple(terms)


@dataclass(frozen=True)
class EpisodeQuery:
    topics: tuple[EpisodeTopic, ...]
    terms: tuple[str, ...]
    year: int | None = None
    required_metrics: tuple[str, ...] = ()
    period_order: Literal["earlier", "later"] | None = None


def _mentions(text: str, aliases: tuple[str, ...]) -> bool:
    return any(
        re.search(r"(?<!经)营收", text)
        if alias == "营收"
        else re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", text)
        if alias.isascii()
        else alias in text
        for alias in aliases
    )


def _historical_topic(text: str) -> str | None:
    marker = _HISTORY.match(text)
    if marker is not None:
        return text[marker.end() :].strip()
    command = _HISTORY_OBJECT_COMMAND.fullmatch(text)
    if command is not None:
        return command["topic"].strip()
    topic_first = _HISTORY_TOPIC_FIRST.fullmatch(text)
    if topic_first is None:
        return None
    topic = topic_first["topic"].strip()
    if _FRESH_TOPIC_REQUEST.match(topic) or _FRESH_TOPIC_QUESTION.search(topic):
        return None
    return topic


def episode_query(question: str) -> EpisodeQuery | None:
    """Return only supported historical topic terms and deterministic constraints."""
    question_text = question.strip().casefold()
    text = _historical_topic(question_text)
    if text is None:
        return None
    years = {int(year) for year in _YEAR.findall(text)}
    order = _PERIOD_ORDER_SUFFIX.search(question_text)
    if (
        not text
        or text.startswith(("不", "未", "没", "别"))
        or _SKIP_HISTORY.search(question_text)
        or _SUBANNUAL.search(text)
        or history_reference(text)
        or len(years) > 1
        or (order is not None and years)
    ):
        return EpisodeQuery((), ())
    text = re.sub(r"归母\s+净(利润|收益)", r"归母净\1", text)
    topics = {topic for topic, aliases in _TOPIC_ALIASES.items() if _mentions(text, aliases)}
    qualified = _mentions(text, _PARENT_ALIASES)
    metrics = []
    metric_text = text
    if qualified:
        topics.add(EpisodeTopic.EARNINGS)
        metrics.append(_PARENT_INCOME)
        for alias in _PARENT_ALIASES:
            metric_text = metric_text.replace(alias, " ")
    for code, (topic, aliases) in _METRICS.items():
        if _mentions(metric_text, aliases):
            topics.add(topic)
            metrics.append(code)
    required_metrics = tuple(metrics) if qualified or _NET_SALES_QUALIFIER in text else ()
    if not metrics:
        inferred = [code for code, pattern in _METRIC_PARAPHRASES.items() if pattern.search(text)]
        if len(inferred) > 1:
            return EpisodeQuery((), ())
        if inferred:
            metrics = inferred
            topics.add(_METRICS[inferred[0]][0])
            required_metrics = tuple(inferred)
        else:
            topics.update(
                topic for topic, pattern in _TOPIC_PARAPHRASES.items() if pattern.search(text)
            )
    terms = [
        *(f"topic:{topic.value}" for topic in sorted(topics)),
        *(f"metric:{code}" for code in metrics),
    ]
    if "同比" in text or "环比" in text:
        terms.append("intent:compute")
    return EpisodeQuery(
        tuple(sorted(topics)),
        tuple(terms),
        next(iter(years), None),
        required_metrics,
        ("earlier" if order["order"] == "早" else "later") if order else None,
    )


def allows_reduced_episode_scope(question: str) -> bool:
    """Permit narrowing only when the recall names no issuer, even by an unknown alias."""
    query = episode_query(question)
    if query is None or not query.terms:
        return False
    topic = _historical_topic(question.strip().casefold())
    return bool(topic and is_subjectless_metric_question(_PERIOD_ORDER_SUFFIX.sub("", topic)))


def _located(fragment: SourceFragmentModel) -> bool:
    return any(
        locator.source_anchor
        or locator.block_order is not None
        or (locator.page_no is not None and locator.bbox is not None)
        or (
            locator.table_ordinal is not None
            and locator.row_idx is not None
            and locator.col_idx is not None
        )
        for locator in fragment.locators
    )


def episode_from_publication(
    turn: ConversationTurn, context: ConversationContext, *, used_preference: bool = False
) -> EpisodeDraft | None:
    """Return a memory write only when V1 published a sufficient and cited answer."""
    if (
        used_preference
        or context.blocked_reason is not None
        or context.pending is not None
        or turn.execution_status != "completed"
        or turn.resolution_status != "resolved"
        or turn.sufficiency != "sufficient"
        or not turn.answer_snapshot
        or not turn.evidence_snapshot
        or not turn.evidence_bundle_id
        or not turn.source_dependencies
    ):
        return None
    try:
        bundle = EvidenceBundleModel.model_validate(turn.evidence_snapshot)
        dependencies = tuple(_SOURCES.validate_python(turn.source_dependencies))
    except ValidationError:
        return None
    if bundle.sufficiency != "sufficient" or bundle.bundle_id != turn.evidence_bundle_id:
        return None
    sources = frozenset(dependencies)
    focus = context.focus
    if (
        focus.entity is None
        or focus.period is None
        or not focus.entity.usable(sources)
        or not focus.period.usable(sources)
    ):
        return None

    metric = (
        focus.metric.value if focus.metric is not None and focus.metric.usable(sources) else None
    )
    if (turn.parsed_question or {}).get("rule") == "R06":
        topic, intent = EpisodeTopic.RISK, Intent.DIAGNOSTIC
        metric = None
    elif (
        metric is not None
        and metric in _METRICS
        and bundle.intent
        in {
            Intent.FACT_QUERY,
            Intent.COMPUTE,
            Intent.DIAGNOSTIC,
        }
    ):
        topic, intent = _METRICS[metric][0], Intent(bundle.intent)
    else:
        return None

    citations = turn.answer_snapshot.get("citations") or []
    delivered = {
        (citation.get("evidence_id"), citation.get("doc_id"), citation.get("quote_hash"))
        for citation in citations
        if isinstance(citation, dict)
        and all(
            isinstance(citation.get(key), str) for key in ("evidence_id", "doc_id", "quote_hash")
        )
    }
    refs = {}
    for item in bundle.items:
        for fragment in item.source_fragments:
            try:
                source = SourceIdentity.model_validate(
                    fragment.model_dump(include=set(SourceIdentity.model_fields))
                )
            except ValidationError:
                return None
            if source not in sources:
                return None
            key = (item.evidence_id, fragment.doc_id, fragment.quote_hash)
            if (
                key in delivered
                and re.fullmatch(r"[0-9a-f]{64}", fragment.quote_hash)
                and _located(fragment)
            ):
                refs[key] = EpisodeReference(
                    evidence_id=item.evidence_id,
                    doc_id=source.doc_id,
                    quote_hash=fragment.quote_hash,
                )
    if not refs:
        return None
    return EpisodeDraft(
        focus.entity.value,
        topic,
        metric,
        intent,
        focus.period.value,
        tuple(refs.values()),
        dependencies,
    )
