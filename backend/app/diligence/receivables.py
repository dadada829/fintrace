"""客户应收的原文语法和跨账册资格；不连接数据库或选择混合应收。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from typing import TYPE_CHECKING, Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from app.diligence.contracts import AnalysisPeriod, FrozenContract, Sha256
from app.diligence.narrative import NUMBER

if TYPE_CHECKING:
    from app.diligence.inputs import DiligenceInputs

VALIDATOR_VERSION = "p5-customer-receivables-parallel-usd-v1"
VALIDATOR_ACTOR = "p5-customer-receivables-validator"
Component = Literal["customer_net", "vendor_net", "seller_net", "other_net", "prepaid_other"]


class TextRange(FrozenContract):
    start: int = Field(ge=0, strict=True)
    end: int = Field(gt=0, strict=True)

    @model_validator(mode="after")
    def nonempty(self) -> Self:
        if self.start >= self.end:
            raise ValueError("原文区间为空或反向")
        return self


class ReceivableDateGroup(FrozenContract):
    span: TextRange
    ends: tuple[date, date]
    numbers: tuple[TextRange, ...] = Field(min_length=3, max_length=4)


class ReceivableEntry(FrozenContract):
    fact_id: UUID
    amount_sha256: Sha256
    component: Component
    qualifier: TextRange
    date_group: int = Field(ge=0, strict=True)
    date_index: int = Field(ge=0, le=1, strict=True)


class CustomerBalanceSelection(FrozenContract):
    period: AnalysisPeriod
    candidate_fact_ids: tuple[UUID, ...] = Field(min_length=1)
    statement_hashes: tuple[Sha256, ...] = Field(min_length=1)
    canonical_fact_id: UUID | None

    @model_validator(mode="after")
    def point_selection(self) -> Self:
        if self.period.kind != "point_in_time":
            raise ValueError("客户余额选择必须是时点")
        if len(set(self.candidate_fact_ids)) != len(self.candidate_fact_ids) or len(
            set(self.statement_hashes)
        ) != len(self.statement_hashes):
            raise ValueError("客户候选或 Statement 摘要重复")
        if (
            self.canonical_fact_id is not None
            and self.canonical_fact_id not in self.candidate_fact_ids
        ):
            raise ValueError("客户主选不属于候选集合")
        return self


@dataclass(frozen=True)
class ParsedReceivable:
    component: Component
    amount: TextRange
    qualifier: TextRange
    date_group: int
    date_index: int


DATES = re.compile(
    r"(?:As of|as of) December (?P<d1>\d{1,2}), (?P<y1>20\d{2}) and "
    r"(?:December (?P<d2>\d{1,2}), )?(?P<y2>20\d{2})"
)
PAIR = re.compile(
    r"(?<![\w-])(?P<label>(?:customer|vendor|seller|other) receivables, net|"
    r"Prepaid expenses and other current assets)"
    r"(?:, which [^.]*,|,)? were \$\s*(?P<a>\d+(?:\.\d+)?) "
    r"(?:thousand|million|billion) and \$\s*(?P<b>\d+(?:\.\d+)?) "
    r"(?:thousand|million|billion)\b"
)
COMPONENTS: dict[str, Component] = {
    "customer receivables, net": "customer_net",
    "vendor receivables, net": "vendor_net",
    "seller receivables, net": "seller_net",
    "other receivables, net": "other_net",
    "Prepaid expenses and other current assets": "prepaid_other",
}


def metric_for(component: Component) -> str:
    return (
        "customer_receivables_net"
        if component == "customer_net"
        else f"receivables_context.{component}"
    )


def parse_receivables(
    text: str,
) -> tuple[tuple[ReceivableDateGroup, ...], tuple[ParsedReceivable, ...]]:
    """只接受已核验的两年并列结构；所有实际数字必须被金额或日期精确覆盖。"""
    dates, pairs = list(DATES.finditer(text)), list(PAIR.finditer(text))
    if not dates or not pairs or "customer receivables, net" not in {p["label"] for p in pairs}:
        raise ValueError("不支持的客户应收并列日期或分项语法")
    prepaid = [p for p in pairs if p["label"] == "Prepaid expenses and other current assets"]
    if len(dates) != (2 if prepaid else 1) or len({p["label"] for p in pairs}) != len(pairs):
        raise ValueError("应收日期组或分项数量不唯一")
    ordinary = [p for p in pairs if p not in prepaid]
    if not text[ordinary[-1].end() :].startswith("."):
        raise ValueError("应收金额后有尚未支持的限定语")
    groups = []
    for match in dates:
        ends = (
            date(int(match["y1"]), 12, int(match["d1"])),
            date(int(match["y2"]), 12, int(match["d2"] or match["d1"])),
        )
        if any(d.day != 31 for d in ends) or ends[1].year != ends[0].year + 1:
            raise ValueError("首版只接受相邻两个 December 31 年末")
        groups.append(
            ReceivableDateGroup(
                span=TextRange(start=match.start(), end=match.end()),
                ends=ends,
                numbers=tuple(
                    TextRange(start=match.start(k), end=match.end(k))
                    for k in ("d1", "y1", "d2", "y2")
                    if match[k]
                ),
            )
        )
    entries = []
    previous_end = dates[0].end()
    for pair in pairs:
        component = COMPONENTS[pair["label"]]
        group_index = 1 if component == "prepaid_other" else 0
        if group_index == 0:
            if text[previous_end : pair.start()].strip() not in {",", ", and", "and"}:
                raise ValueError("应收限定词或并列顺序不受支持")
            previous_end = pair.end()
        elif pair.end() > dates[1].start() or text[pair.end() : dates[1].start()].strip():
            raise ValueError("预付金额必须使用本句紧接的明确日期")
        for index, name in enumerate(("a", "b")):
            entries.append(
                ParsedReceivable(
                    component=component,
                    amount=TextRange(start=pair.start(name), end=pair.end(name)),
                    qualifier=TextRange(start=pair.start("label"), end=pair.end("label")),
                    date_group=group_index,
                    date_index=index,
                )
            )
    actual = {(m.start(), m.end()) for m in NUMBER.finditer(text)}
    covered = {(n.start, n.end) for g in groups for n in g.numbers}
    covered.update((e.amount.start, e.amount.end) for e in entries)
    if actual != covered:
        raise ValueError("完整应收段落存在未覆盖数字")
    return tuple(groups), tuple(entries)


def validate_receivable_inputs(inputs: DiligenceInputs) -> set[UUID]:
    """同时验证选择完整性和金额归属，返回唯一由新资格承担的金额 ID。"""
    statements, selections = inputs.receivable_statements, inputs.customer_balances
    if inputs.policy.receivable_basis is None:
        if statements or selections or inputs.customer_review_notes:
            raise ValueError("客户分项记录缺少显式准入政策")
        return set()
    if inputs.policy.revenue_metric not in (None, "net_sales"):
        raise ValueError("客户应收首版只接受 net_sales 收入口径")
    target = inputs.target.snapshot.analysis
    amounts = {a.fact_id: a for a in inputs.narrative_amounts}
    qualifications = set(inputs.policy.qualification_hashes)
    owned: set[UUID] = set()
    customer: dict[AnalysisPeriod, set[UUID]] = {}
    owner = {}
    if len({s.source.sha256 for s in statements}) != len(statements):
        raise ValueError("同一应收段落重复登记 Statement")
    for statement in statements:
        if (statement.entity_id, statement.scope, statement.currency) != (
            target.entity_id,
            target.scope,
            target.currency,
        ) or statement.source.doc_id not in {d.doc_id for d in target.documents}:
            raise ValueError("应收 Statement 超出冻结目标")
        if statement.available_by > inputs.policy.information_cutoff:
            raise ValueError("应收来源在信息截止日尚不可得")
        if statement.receipt.sha256 not in qualifications:
            raise ValueError("应收 Statement 回执尚无冻结资格")
        _, parsed = parse_receivables(statement.source.raw_text)
        spans = [n for n in inputs.text_numbers if n.source_sha256 == statement.source.raw_sha256]
        expected_dates = {(n.start, n.end) for g in statement.date_groups for n in g.numbers}
        expected_money = {(e.amount.start, e.amount.end) for e in parsed}
        if (
            len({(n.start, n.end) for n in spans}) != len(spans)
            or {(n.start, n.end) for n in spans} != expected_dates | expected_money
            or any(n.sha256 not in qualifications for n in spans)
        ):
            raise ValueError("应收完整数字分类或冻结资格不完整")
        for entry, expected in zip(statement.entries, parsed, strict=True):
            amount = amounts.get(entry.fact_id)
            if amount is None or entry.fact_id in owned:
                raise ValueError("应收金额引用悬空或归属重复")
            period = AnalysisPeriod(
                kind="point_in_time",
                start=None,
                end=statement.date_groups[entry.date_group].ends[entry.date_index],
            )
            if (
                amount.sha256 != entry.amount_sha256
                or amount.source != statement.source
                or (amount.start, amount.end) != (expected.amount.start, expected.amount.end)
                or amount.metric_code != metric_for(entry.component)
                or amount.period != period
                or period not in target.periods
                or amount.per_share_basis is not None
                or amount.impact_measurement is not None
            ):
                raise ValueError("应收金额与语义、日期、原文或摘要不匹配")
            matches = [n for n in spans if (n.start, n.end) == (amount.start, amount.end)]
            if (
                len(matches) != 1
                or matches[0].kind != "financial"
                or matches[0].fact_id != amount.fact_id
            ):
                raise ValueError("应收财务数字未精确绑定金额")
            owned.add(amount.fact_id)
            owner[amount.fact_id] = statement
            if entry.component == "customer_net":
                customer.setdefault(period, set()).add(amount.fact_id)
        if any(n.kind != "date" for n in spans if (n.start, n.end) in expected_dates):
            raise ValueError("应收日期数字分类不正确")
    if len({s.period for s in selections}) != len(selections) or {
        s.period for s in selections
    } != set(customer):
        raise ValueError("客户选择的时点重复或遗漏")
    for selection in selections:
        ids = customer[selection.period]
        if (
            set(selection.candidate_fact_ids) != ids
            or set(selection.statement_hashes) != {owner[i].sha256 for i in ids}
            or selection.sha256 not in qualifications
        ):
            raise ValueError("客户候选、Statement 摘要或选择资格不完整")
        equal = len({Fraction(amounts[i].value) * amounts[i].scale for i in ids}) == 1
        comparable = all(owner[i].comparability == "verified" for i in ids)
        if (equal and comparable) != (selection.canonical_fact_id is not None):
            raise ValueError("客户主选未反映实际冲突或可比性")
    revenue_docs = {
        f.source.doc_id for f in inputs.target.snapshot.facts if f.metric_code == "net_sales"
    }
    if statements and not revenue_docs <= {s.source.doc_id for s in statements}:
        raise ValueError("收入文档缺少本期可得性登记")
    notes = inputs.customer_review_notes
    if len({n.period for n in notes}) != len(notes) or len({n.case_id for n in notes}) != len(
        notes
    ):
        raise ValueError("客户既有复核意见重复")
    for note in notes:
        if (
            note.period.kind != "duration"
            or note.period not in target.periods
            or note.review_file_sha256 not in {s.comparison_review_sha256 for s in statements}
            or note.sha256 not in qualifications
        ):
            raise ValueError("客户既有意见未绑定目标期间或登记复核依据")
    return owned
