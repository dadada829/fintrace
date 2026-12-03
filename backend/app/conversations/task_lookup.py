"""Bounded natural-language lookup for existing annual-report tasks."""

import re
from datetime import datetime
from typing import Literal
from unicodedata import normalize
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.db.models.runs import RunStatus
from app.facts.metric_dict import by_code, normalize_label

_TASK = r"(?:年报|财报)(?:问答任务|查询任务|任务|问答|查询)"
_RECENCY = r"(?:上次|上回|之前|刚才)(?:的)?"
_CONTINUE = re.compile(
    rf"(?:请帮我|请|帮我)?\s*(?:继续|接着做|恢复|查看|查找|找一下)\s*"
    rf"(?:{_RECENCY}|那个)?\s*(.*?)\s*{_TASK}(?:呢|吧)?"
)
_PROGRESS = re.compile(rf"(?:{_RECENCY})?\s*(.*?)\s*{_TASK}(?:做到哪了|进度如何|进度怎么样)")
_YEAR = re.compile(r"((?:19|20)[0-9]{2})(?![0-9])\s*(?:年度|年)?\s*")
_METRIC_ALIASES = {"营收": "total_revenue", "经营现金流": "cfo_operating"}
ResumeBlockReason = Literal["terminal", "cancel_requested", "unknown_step", "not_paused", "expired"]


class LocateConversationTask(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=600)


class TaskLookupCandidate(BaseModel):
    run_id: UUID
    ticker: str
    fiscal_year: int
    metric_code: str
    created_at: datetime
    status: RunStatus
    paused: bool
    control_version: int
    event_watermark: int
    can_resume: bool
    resume_blocked_reason: ResumeBlockReason | None


class ConversationTaskLookup(BaseModel):
    outcome: Literal["found", "choose_task", "unavailable", "unsupported"]
    scope_revision: int
    candidates: list[TaskLookupCandidate] = Field(default_factory=list)
    has_more: bool = False


def task_detail(question: str) -> str | None:
    text = normalize("NFKC", question).strip().rstrip("。!?").strip()
    match = _CONTINUE.fullmatch(text) or _PROGRESS.fullmatch(text)
    return match[1] if match else None


def task_metric_filters(
    detail: str, aliases: tuple[str, ...], fiscal_year: int, metric_codes: frozenset[str]
) -> set[str | None]:
    """Return matching metric filters for one authorized issuer and year."""
    text = detail.casefold()
    tails = {text}
    for alias in aliases:
        name = normalize("NFKC", alias).strip().casefold()
        if name and text.startswith(name):
            tails.add(text.removeprefix(name).strip().removeprefix("的").strip())

    filters: set[str | None] = set()
    for tail in tails:
        year = _YEAR.match(tail)
        if year:
            if int(year[1]) != fiscal_year:
                continue
            tail = tail[year.end() :].removeprefix("的").strip()
        if not tail:
            filters.add(None)
            continue
        label = normalize_label(tail.removeprefix("合并").strip())
        for code in metric_codes:
            metric = by_code(code)
            if metric and (
                label in (*metric.aliases, normalize_label(metric.name_cn))
                or _METRIC_ALIASES.get(label) == code
            ):
                filters.add(code)
    return filters
