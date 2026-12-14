"""仅在合并利润表标题、单位和年度均明确时交叉核对人民币证据。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from itertools import pairwise
from typing import Any

from app.ingest.models import BBox
from app.ingest.normalize import parse_number
from app.ingest.pdf_context import CurrencyNote, text_lines

AUDIT_SCOPE = re.compile(
    r"我们审计了(?P<issuer>[\u3400-\u9fff]{3,40}有限公司)"
    r"(?:\(以下简称(?P<quote>\"?)(?P<alias>[\u3400-\u9fff]{2,20})(?P=quote)\))?(?:的)?"
    r"财务报表[,，]包括(?P<year>(?:19|20)\d{2})年12月31日的合并及(?:母)?公司资产负债表[,，]"
    r"(?P=year)年度的(?:合并及母公司利润表、合并及母公司现金流量表、"
    r"合并及母公司(?:所有者|股东)权益变动表|合并及公司利润表、股东权益变动表和现金流量表)"
    r"[,，]?以及相关财务报表附注[。.]"
)
MONEY = re.compile(
    r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?\)"
)
_FX_RATE = re.compile(r"[0-9]+\.[0-9]{3,8}")


def fx_conversion_reconciles(amount_text: str, rate_text: str, converted_text: str) -> bool:
    if (
        not MONEY.fullmatch(amount_text)
        or not MONEY.fullmatch(converted_text)
        or not amount_text[:-2].endswith(".")
        or not converted_text[:-2].endswith(".")
        or not _FX_RATE.fullmatch(rate_text)
    ):
        return False
    amount, rate, converted = (parse_number(t) for t in (amount_text, rate_text, converted_text))
    if amount is None or rate is None or converted is None or min(amount, rate, converted) <= 0:
        return False
    # Each printed amount can differ from its unrounded value by half a cent.
    half_cent = Decimal("0.005")
    return (amount - half_cent) * rate <= converted + half_cent and (
        (amount + half_cent) * rate >= converted - half_cent
    )


@dataclass(frozen=True)
class Witness:
    page: int
    box: BBox
    text: str

    @property
    def compact(self) -> str:
        return "".join(self.text.split()).replace("（", "(").replace("）", ")")


@dataclass(frozen=True)
class IncomeProof:
    page: int
    year: int
    sources: tuple[Witness, ...]
    cash_sources: tuple[Witness, ...] = ()


_REVENUE = re.compile(
    r"(?P<year>\d{4})年度[,，]?(?P<issuer>[\u3400-\u9fff]{2,40})营业收入金额为"
    r"(?P<currency>人民币|美元|港币|港元|欧元)(?P<amount>[\d,]+\.\d{2})(?P<unit>万?元)(?:[。.]|[,，]其中)"
)
_SECTION = re.compile(r"[一二三四五六七八九十]+[、.][\u3400-\u9fff]{2,30}")
_GROUP = re.compile(r"[一二三四五六七八九十]+[、.]合并财务报表项目注释")
_FX_HEADER = ["项目", "期末外币余额", "折算汇率", "期末折算人民币余额"]


def _region(lines: list[Witness]) -> Witness:
    box = BBox(
        min(w.box.x0 for w in lines),
        min(w.box.y0 for w in lines),
        max(w.box.x1 for w in lines),
        max(w.box.y1 for w in lines),
    )
    return Witness(lines[0].page, box, "\n".join(w.text for w in lines))


def _audited_amount(
    lines: list[Witness], scope: re.Match[str], amount: Decimal
) -> tuple[Witness, ...]:
    text = "".join(line.compact for line in lines)
    matches = list(_REVENUE.finditer(text))
    if len(matches) != 1:
        return ()
    match = matches[0]
    if (
        match["issuer"] not in {scope["issuer"], scope["alias"]}
        or match["year"] != scope["year"]
        or match["currency"] != "人民币"
        or not MONEY.fullmatch(match["amount"])
        or "收入确认" not in text[scope.end() : match.start()]
    ):
        return ()
    scale = 10000 if match["unit"] == "万元" else 1
    if (amount / scale).quantize(Decimal(".01"), rounding=ROUND_HALF_UP) != parse_number(
        match["amount"]
    ):
        return ()
    result = []
    for part in (scope, match):
        offset = 0
        selected = []
        for line in lines:
            end = offset + len(line.compact)
            if end > part.start() and offset < part.end():
                selected.append(line)
            offset = end
        if any(
            a.page != b.page or not -2 <= b.box.y0 - a.box.y1 <= 18 or abs(a.box.x0 - b.box.x0) > 32
            for a, b in pairwise(selected)
        ):
            return ()
        result.append(_region(selected))
    return tuple(result)


def _fx_rows(lines: list[Witness], running_title: str) -> tuple[Witness, ...]:
    for i, line in enumerate(lines):
        if not re.fullmatch(r"\d+[、.]外币货币性项目", line.compact):
            continue
        group = next((w for w in reversed(lines[:i]) if _GROUP.fullmatch(w.compact)), None)
        if not group or any(
            _SECTION.fullmatch(w.compact)
            and w != group
            and (w.page, w.box.y0) > (group.page, group.box.y0)
            and abs(group.box.x0 - w.box.x0) <= 4
            and w.box.y1 - w.box.y0 >= (group.box.y1 - group.box.y0) * 0.9
            for w in lines[:i]
        ):
            continue
        header = lines[i + 3 : i + 7]
        if (
            [h.compact for h in header] != _FX_HEADER
            or header[-1].page != line.page
            or not re.fullmatch(r"\(\d+\)外币货币性项目", lines[i + 1].compact)
            or lines[i + 2].compact not in {"单位:元", "单位：元"}
            or not 0 < header[0].box.y0 - line.box.y1 < 90
        ):
            continue
        rest = lines[i + 7 :]
        if rest and rest[0].page == line.page + 1:
            if (
                len(rest) < 2
                or rest[0].compact != running_title
                or rest[1].compact != str(line.page + 1)
            ):
                continue
            rest = rest[2:]
        if len(rest) < 5 or rest[0].compact != "货币资金":
            continue
        # Some tables print the RMB subtotal on the cash heading itself.
        start = 1
        if (
            MONEY.fullmatch(rest[1].compact)
            and abs(rest[1].box.y0 - rest[0].box.y0) <= 3
            and rest[1].box.x0 > header[2].box.x1
        ):
            start = 2
        row = rest[start : start + 4]
        if len(row) != 4:
            continue
        if (
            not re.fullmatch(r"其中[:：](?:美元|欧元|港币|港元|日元|英镑)", row[0].compact)
            or row[-1].page != rest[0].page
            or row[0].page not in {line.page, line.page + 1}
            or not 0 < row[0].box.y0 - rest[0].box.y1 < 25
            or (row[0].page != line.page and rest[0].box.y0 > 120)
            or (row[0].page == line.page and not 0 < rest[0].box.y0 - header[0].box.y1 < 25)
            or any(abs(w.box.y0 - cells[0].box.y0) > 3 for cells in (header, row) for w in cells)
            or any(a.box.x1 >= b.box.x0 for cells in (header, row) for a, b in pairwise(cells))
            or any(
                not a.box.x1 < b.box.x0 or b.box.x0 > c.box.x1 + 25
                for a, b, c in zip(header, row[1:], header[1:], strict=False)
            )
            or not fx_conversion_reconciles(row[1].compact, row[2].compact, row[3].compact)
        ):
            continue
        return (group, line, _region(header), _region(row))
    return ()


class IncomeCurrency:
    """Keep only native pages needed for statement-specific corroboration."""

    def __init__(self) -> None:
        self.audit: list[list[Witness]] = []
        self.income: list[list[Witness]] = []
        self.notes: list[Witness] = []
        self.follow = 0
        self.policy_break = 0
        self.cash: list[tuple[Witness, Witness]] = []

    def observe(self, page: Any, text: str) -> None:
        audit = "我们审计了" in text
        if not audit and not self.audit:
            return
        number = page.number + 1
        audit_next = bool(
            self.audit
            and self.audit[-1]
            and self.audit[-1][0].page + 1 == number
            and "收入确认" in text
        )
        income = "合并利润表" in text and "营业总收入" in text
        cash = "合并现金流量表" in text
        fx = "折算人民币余额" in text
        if not (
            audit
            or audit_next
            or income
            or fx
            or cash
            or self.policy_break == number
            or self.follow == number
            or "外币业务和外币报表折算" in text
            or (self.income and _SECTION.search(text))
        ):
            return
        import pymupdf

        lines = [
            Witness(number, box, s)
            for s, box in text_lines(page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT))
        ]
        if cash:
            self.cash.extend(
                (lines[0], w)
                for w in lines
                if re.fullmatch(r"(?:\d+[、.])?合并现金流量表", w.compact)
            )
        if fx or self.follow == number:
            # MuPDF may place the amount and the exchange rate in one line.
            for idx, w in enumerate(lines):
                if not re.fullmatch(r"[\d,]+\.\d{2}\s+\d+\.\d{3,8}", w.text):
                    continue
                words = [
                    Witness(number, BBox(*word[:4]), word[4])
                    for word in page.get_text(
                        "words",
                        clip=pymupdf.Rect(
                            w.box.x0 - 0.1, w.box.y0 - 0.1, w.box.x1 + 0.1, w.box.y1 + 0.1
                        ),
                    )
                ]
                if len(words) == 2 and [v.text for v in words] == w.text.split():
                    lines[idx : idx + 1] = words
        if audit:
            self.audit.append(lines)
        elif (
            audit_next
            and len(lines) > 2
            and lines[0].compact == self.audit[-1][0].compact
            and lines[1].compact == str(number)
            and "关键审计事项" in "".join(w.compact for w in self.audit[-1])
        ):
            self.audit[-1].extend(lines)
        if income:
            self.income.append(lines)
        if (
            len(lines) >= 2
            and re.fullmatch(r"\d+[、.]外币业务和外币报表折算", lines[-2].compact)
            and lines[-2].box.y0 > page.rect.height * 0.75
        ):
            self.policy_break = number + 1
        if (
            number == self.policy_break
            and len(lines) >= 3
            and self.income
            and lines[0].compact == self.income[0][0].compact
            and lines[1].compact == str(number)
            and lines[2].box.y0 < page.rect.height * 0.2
        ):
            self.notes.append(lines[2])
        elif number == self.policy_break:
            self.policy_break = 0
        if fx or self.follow == number or "外币业务和外币报表折算" in text:
            self.notes.extend(lines)
        else:
            self.notes.extend(line for line in lines if _SECTION.fullmatch(line.compact))
        if fx:
            self.follow = number + 1

    def resolve(self, notes: list[CurrencyNote]) -> IncomeProof | None:
        if (
            len(self.audit) != 1
            or len(self.income) != 1
            or len(notes) != 1
            or notes[0].translation
            or notes[0].currency != "CNY"
        ):
            return None
        audit = self.audit[0]
        scopes = list(AUDIT_SCOPE.finditer("".join(w.compact for w in audit)))
        if len(scopes) != 1:
            return None
        scope = scopes[0]
        year = int(scope["year"])
        lines = self.income[0]
        if (
            not lines
            or audit[0].compact != lines[0].compact
            or lines[0].compact != f"{scope['issuer']}{year}年年度报告全文"
        ):
            return None
        titles = [
            i for i, w in enumerate(lines) if re.fullmatch(r"(?:\d+[、.])?合并利润表", w.compact)
        ]
        if len(titles) != 1:
            return None
        i = titles[0]
        opening = lines[i : i + 11]
        fields = [w.compact for w in opening]
        if (
            len(fields) != 11
            or any(
                abs(w.box.y0 - row[0].box.y0) > 3
                for row in (opening[2:5], opening[5:8], opening[8:11])
                for w in row
            )
            or any(
                a.box.x1 >= b.box.x0
                for row in (opening[2:5], opening[5:8], opening[8:11])
                for a, b in pairwise(row)
            )
            or not opening[0].box.y1
            <= opening[1].box.y0
            < opening[2].box.y0
            < opening[5].box.y0
            < opening[8].box.y0
            or fields[1] not in {"单位：元", "单位:元"}
            or fields[2:6] != ["项目", f"{year}年度", f"{year - 1}年度", "一、营业总收入"]
            or fields[8] not in {"其中：营业收入", "其中:营业收入"}
            or fields[6:8] != fields[9:11]
            or not all(MONEY.fullmatch(v) for v in fields[6:8])
        ):
            return None
        note = notes[0]
        page = opening[0].page
        amount = parse_number(fields[6])
        if not audit[0].page < page < note.page_no or not amount or amount <= 0 or amount >= 10**22:
            return None
        support = _audited_amount(audit, scope, amount)
        cash_sources: tuple[Witness, ...] = ()
        functional = Witness(note.page_no, note.bbox, note.text)
        if not support:
            if _REVENUE.search("".join(w.compact for w in audit)):
                return None
            policies = [
                self.notes[i : i + 3]
                for i, w in enumerate(self.notes)
                if re.fullmatch(r"\d+[、.]外币业务和外币报表折算", w.compact)
            ]
            if len(policies) != 1:
                return None
            policy = policies[0]
            fx = _fx_rows(self.notes, lines[0].compact)
            if (
                len(policy) != 3
                or not fx
                or not note.page_no <= policy[0].page <= policy[2].page < fx[0].page
                or policy[0].page != policy[1].page
                or (policy[2].page != policy[0].page and policy[2].page != self.policy_break)
                or not re.fullmatch(
                    r"(?:\d+[.、]|\(\d+\))?外币(?:交易|业务)[:：]?", policy[1].compact
                )
                or not policy[2].compact.startswith(
                    (
                        f"{note.subject}外币交易按交易发生日的即期汇率将外币金额折算为人民币金额。",
                        "外币业务采用交易发生日的即期汇率作为折算汇率将外币金额折合成人民币记账。",
                    )
                )
            ):
                return None
            support = (_region(policy[:2]), policy[2], *fx)
            if len(self.cash) == 1:
                running, heading = self.cash[0]
                if page < heading.page < note.page_no and running.compact == lines[0].compact:
                    cash_sources = (heading, running, functional, *support)
        return IncomeProof(
            page,
            year,
            (opening[0], lines[0], functional, *support, _region(opening[5:])),
            cash_sources,
        )
