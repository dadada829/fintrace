"""ADR-0069 B5.1：持有投资贷款与吸收存款的完整期末余额。"""

from __future__ import annotations

import calendar
import re
from typing import Any

from app.facts.note_regions import balance_header, row_dates, standalone_label
from app.ingest.models import TableData

BANKING_RULES = {
    "FinancingReceivableExcludingAccruedInterestBeforeAllowanceForCreditLoss": (
        "total_loans",
        "point_in_time",
    ),
    "Deposits": ("deposits", "point_in_time"),
}
BANKING_METRICS = frozenset(code for code, _ in BANKING_RULES.values())
_LOANS = (
    r"(?:total )?(?:ending )?(?:portfolio )?(?:gross )?loans?(?: and leases)?(?: receivable)?"
    r"(?: (?:hfi|held for investment|outstanding))?"
    r"(?:,? (?:gross|at amortized cost|before (?:the )?allowance for (?:credit|loan) losses|"
    r"net of (?:unearned income|(?:unamortized )?(?:deferred )?(?:loan |origination )?"
    r"(?:fees|costs)(?: and (?:fees|costs|discounts))?)))?(?: balance)?"
)
_DEPOSITS = r"(?:total )?(?:customer )?deposits"


def banking_text(label: str) -> str:
    label = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", label)
    label = re.sub(r"\bheld-for-investment\b", "held for investment", label, flags=re.I)
    label = re.sub(r"(?:\s*\([a-z0-9*, ]+\)|\s+\d{1,2})+\s*$", "", label, flags=re.I)
    return " ".join(label.casefold().split()).strip(" ,:.")


def banking_average_table(table: TableData) -> bool:
    """完整横跨表头的平均余额标题限定整表；不把单个平均列扩大到全表。"""
    return any(
        table.spans.get((row, 0), (1, 1))[1] == table.n_cols
        and re.match(r"average balance(?:s| sheets?)?\b", standalone_label(table, row), re.I)
        for row in range(min(table.header_rows, table.n_rows))
    )


def _header_view(table: TableData, start: int, end: int) -> TableData:
    # 弱表头会包含首个全宽贷款类别小标题；它不修饰每个金额列。
    if (
        end > start
        and standalone_label(table, end - 1)
        and not row_dates(standalone_label(table, end - 1))
        and table.spans.get((end - 1, 0), (1, 1))[1] == table.n_cols
    ):
        end -= 1
    return TableData(
        grid=table.grid[start:end],
        header_rows=end - start,
        spans={(r - start, c): span for (r, c), span in table.spans.items() if start <= r < end},
    )


def _header_proof(table: TableData) -> dict[str, Any] | None:
    evidence = table.inline_source_evidence
    proof: dict[str, Any] | None = (
        (evidence.scope_context or {}).get("banking_header") if evidence else None
    )
    if not proof:
        return None
    width = proof["n_cols"]
    if (
        width > table.n_cols
        or any(len(line) != width for line in proof["grid"])
        or any(c for line in table.grid for c in line[width:])
    ):
        return None
    return proof


def banking_header(table: TableData, row: int, col: int) -> str:
    evidence = table.inline_source_evidence
    money_rows = {r for r, _ in evidence.cells} if evidence else set()
    start = next(
        (
            r
            for r in range(row - 1, -1, -1)
            if r not in money_rows
            and re.fullmatch(
                r"(?:as of )?[a-z]+ \d{1,2},? (?:19|20)\d{2}", standalone_label(table, r), re.I
            )
            and len(row_dates(standalone_label(table, r))) == 1
        ),
        0,
    )
    end = min((r for r in money_rows if r > start), default=table.header_rows)
    view = _header_view(table, start, end)
    header = balance_header(view, col)
    proof = _header_proof(table)
    if not header.strip() and proof:
        original = TableData(
            grid=proof["grid"],
            header_rows=len(proof["grid"]),
            spans={tuple(at): tuple(span) for at, span in proof["spans"]},
        )
        header = balance_header(_header_view(original, 0, original.header_rows), col)
    if not re.search(r"\b(?:19|20)\d{2}\b", header):
        # 同区域唯一完整日期，或同一附注续表的原始引言；不借金额 context。
        dates = row_dates(" ".join(c for line in view.grid for c in line if c))
        if not dates and proof:
            dates = row_dates(
                " ".join(c for line in proof["grid"] for c in line if c)
                + " "
                + proof["introduction"]
            )
        if len(dates) == 1:
            header += " " + next(iter(dates)).strftime("%B %d, %Y")
    return header


def capture_banking_headers(parsed: Any) -> dict[int, dict[str, Any]]:
    """连续银行附注保留原始表头及引言；正文和其他表立即截断。"""
    tables = {t.ordinal: t for t in parsed.tables}
    previous = None
    introduction = ""
    section = ""
    result = {}
    for block in parsed.blocks:
        if block.block_type.value != "table":
            text = (block.text or "").strip()
            note = re.match(r"note\s+(\d+)\b", text, re.I)
            if note:
                same_section = note[1] == section
                section = note[1]
                if same_section and text.casefold().endswith("(continued)"):
                    continue
                previous, introduction = None, ""
            furniture = (
                not re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text).strip()
                or text.casefold() == "table of contents"
                or re.fullmatch(r"\d{1,3}|f-?\d{1,3}", text, re.I)
                or re.fullmatch(
                    r"(?:notes to (?:the )?)?consolidated financial statements", text, re.I
                )
                or re.fullmatch(r"\(?in (?:thousands|millions|billions)\)?", text, re.I)
                or (
                    text.isupper()
                    and re.search(r"\b(?:INC|CORPORATION|CORP|BANCORP|BANCSHARES)\b", text)
                )
            )
            if not furniture:
                previous = None
                introduction = text if re.search(r"\bloans?\b|\bdeposits\b", text, re.I) else ""
            continue
        table = tables.get(block.source_table_ordinal)
        if table is not None and not (
            table.inline_source_evidence and table.inline_source_evidence.cells
        ):
            title = " ".join(c.strip() for line in table.grid for c in line if c and c.strip())
            if re.fullmatch(
                r"notes to (?:the )?consolidated financial statements(?: \(continued\))?",
                title,
                re.I,
            ):
                continue
        if (
            table is None
            or table.inline_source_evidence is None
            or not any(c in BANKING_RULES for c in table.cell_concepts.values())
        ):
            previous, introduction = None, ""
            continue
        first = min((r for r, _ in table.inline_source_evidence.cells), default=table.header_rows)
        depth = min(first, table.header_rows)
        view = _header_view(table, 0, depth)
        columns = {c for (r, c), concept in table.cell_concepts.items() if concept in BANKING_RULES}
        if any(balance_header(view, c).strip() for c in columns):
            proof = {
                "ordinal": table.ordinal,
                "n_cols": table.n_cols,
                "grid": table.grid[:depth],
                "spans": [
                    [list(at), list(span)] for at, span in table.spans.items() if at[0] < depth
                ],
                "introduction": introduction,
            }
        elif previous and (
            previous["n_cols"] == table.n_cols
            or (
                previous["n_cols"] < table.n_cols
                and all(not c for line in table.grid for c in line[previous["n_cols"] :])
            )
        ):
            proof = previous
        else:
            proof = {
                "ordinal": table.ordinal,
                "n_cols": table.n_cols,
                "grid": [],
                "spans": [],
                "introduction": introduction,
            }
        result[table.ordinal] = proof
        previous = proof
    return result


def _full_column(header: str) -> bool:
    allowed = {
        "as",
        "of",
        "and",
        "for",
        "the",
        "year",
        "ended",
        "in",
        "dollars",
        "usd",
        "thousands",
        "millions",
        "total",
        "loans",
        "receivable",
        "loansreceivable",
        "leases",
        "portfolio",
        "hfi",
        "deposits",
        "customer",
        "carrying",
        "amount",
        "value",
        "balance",
        "amortized",
        "cost",
        "risk",
        "rating",
        *(calendar.month_name[m].casefold() for m in range(1, 13)),
        *(calendar.month_abbr[m].casefold() for m in range(1, 13)),
    }
    return set(re.findall(r"[a-z]+", header.casefold())) <= allowed


def banking_label_matches(
    table: TableData, row: int, col: int, concept: str, introduction: str
) -> bool:
    from app.facts.source_semantics import source_row_label

    label = banking_text(source_row_label(table, row))
    header = banking_header(table, row, col)
    if not _full_column(header):
        return False
    if concept == "Deposits":
        if re.fullmatch(_DEPOSITS, label):
            return True
    elif re.fullmatch(_LOANS, label):
        return True
    if label == "subtotal" and re.search(r"\btotal\b", header, re.I):
        region = next(
            (
                standalone_label(table, r)
                for r in range(row - 1, -1, -1)
                if standalone_label(table, r)
            ),
            "",
        )
        return banking_text(region) == (
            "total deposits" if concept == "Deposits" else "total loans"
        )
    if concept != "Deposits" and label == "portfolio loans and related acl":
        return bool(re.search(r"\bloans\b", header, re.I) and re.search(r"\btotal\b", header, re.I))
    if label in {"total", "totals"}:
        headings = " ".join(c for line in table.grid[: table.header_rows] for c in line if c)
        proof = _header_proof(table)
        if proof:
            headings += (
                " "
                + proof["introduction"]
                + " "
                + " ".join(c for line in proof["grid"] for c in line if c)
            )
        topic = r"\bdeposits\b" if concept == "Deposits" else r"\bloans?\b"
        return bool(re.search(topic, headings + " " + introduction + " " + header, re.I))
    return False


def banking_source_conflict(
    code: str, label: str, concept: str, context: dict[str, str] | None = None
) -> str | None:
    """共享主表及持久读侧只拒绝原文明确冲突，不推测历史缺失的元数据。"""
    if (context or {}).get("banking_period") == "average":
        return "平均余额分析表不能作为贷款或吸收存款的期末余额"
    concept = concept.rsplit(":", 1)[-1]
    text = banking_text(label)
    if code == "total_loans":
        if (
            text == "portfolio loans and related acl"
            and (context or {}).get("banking_boundary") == code
        ):
            return None
        if re.search(
            r"afterallowance|beforeallowanceforcreditlossandfee|netreported", concept, re.I
        ):
            return "扣准备后的贷款净额或未调整费用的余额不能作为登记的贷款余额"
        if re.fullmatch(_LOANS, text):
            return None
        if re.search(
            r"\b(?:net|allowance|acl|average|accrued|pledged|past due|nonaccrual|"
            r"non-accrual|held for sale|commercial|retail|related part(?:y|ies))\b",
            text,
        ):
            return "贷款净额、准备、平均余额及组成项不能作为完整持有投资贷款"
    if code == "deposits":
        if re.search(
            r"TimeDeposits|InterestBearingDeposit|NoninterestBearingDeposit|"
            r"DepositsSavings|DepositsMoneyMarket|DepositsFairValue|Brokered.*Deposits",
            concept,
        ):
            return "存款资产或负债组成概念不能作为吸收存款总额"
        if re.search(
            r"\b(?:time|interest|noninterest|brokered|uninsured|average|maturities|"
            r"savings|money market|in banks|held at|due from)\b",
            text,
        ):
            return "存款资产、平均余额及负债组成不能作为吸收存款总额"
    return None
