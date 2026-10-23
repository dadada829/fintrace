"""既有真实 FY2025 来源的工程夹具；不新增风险标签或库内事实。"""

import hashlib
import json
from datetime import date
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from app.diligence.contracts import AnalysisPeriod, NarrativeSource
from app.diligence.inputs import (
    DiligenceInputs,
    ReceivableReviewNote,
    ReceivableStatement,
    ReviewReceipt,
    TextNumber,
)
from app.diligence.narrative import SUFFIX, NarrativeAmount
from app.diligence.receivables import (
    VALIDATOR_ACTOR,
    VALIDATOR_VERSION,
    CustomerBalanceSelection,
    ReceivableEntry,
    metric_for,
    parse_receivables,
)
from app.ingest.normalize import parse_number
from app.runs.canonical import canonical_args_sha256

ROOT = Path(__file__).resolve().parents[2]


def contract_parts():
    evidence = ROOT / "docs/review/2026-10-23-p5-r07-proposal-evidence/actual-source.json"
    source = NarrativeSource.model_validate(json.loads(evidence.read_bytes())["source"])
    base = json.loads(
        (
            ROOT
            / "docs/review/2026-10-18-p5-development-expansion"
            / "r12-admission-v1/amzn-2025/inputs.json"
        ).read_bytes()
    )
    groups, parsed = parse_receivables(source.raw_text)
    amounts, numbers, entries = [], [], []
    for item in parsed:
        suffix = SUFFIX.match(source.raw_text, item.amount.end)
        assert suffix is not None
        magnitude = suffix["magnitude"]
        amount = NarrativeAmount(
            fact_id=uuid5(NAMESPACE_URL, f"p5-rcv-v1:{source.sha256}:{item.amount.start}"),
            entity_id=base["target"]["snapshot"]["analysis"]["entity_id"],
            metric_code=metric_for(item.component),
            scope="consolidated",
            period=AnalysisPeriod(
                kind="point_in_time", start=None, end=groups[item.date_group].ends[item.date_index]
            ),
            value=parse_number(source.raw_text[item.amount.start : item.amount.end]),
            unit=f"{magnitude} USD",
            scale={"billion": 10**9, "million": 10**6, "thousand": 1000}[magnitude],
            source=source,
            start=item.amount.start,
            end=item.amount.end,
            annotation_actor=VALIDATOR_ACTOR,
            annotation_version=VALIDATOR_VERSION,
        )
        amounts.append(amount)
        numbers.append(
            TextNumber(
                source_sha256=source.raw_sha256,
                start=amount.start,
                end=amount.end,
                kind="financial",
                fact_id=amount.fact_id,
            )
        )
        entries.append(
            ReceivableEntry(
                fact_id=amount.fact_id,
                amount_sha256=amount.sha256,
                component=item.component,
                qualifier=item.qualifier,
                date_group=item.date_group,
                date_index=item.date_index,
            )
        )
    numbers.extend(
        TextNumber(source_sha256=source.raw_sha256, start=n.start, end=n.end, kind="date")
        for group in groups
        for n in group.numbers
    )
    fields = {
        "entity_id": amounts[0].entity_id,
        "scope": amounts[0].scope,
        "currency": "USD",
        "source": source,
        "available_by": date(2026, 10, 23),
        "availability_evidence_sha256": hashlib.sha256(evidence.read_bytes()).hexdigest(),
        "comparison_basis": "customer_receivables_net_only",
        "comparability": "verified",
        "comparison_review_sha256": hashlib.sha256(
            (ROOT / "docs/review/2026-10-23-p5-balance-scope-evidence/review.json").read_bytes()
        ).hexdigest(),
        "date_groups": groups,
        "entries": tuple(entries),
    }
    receipt = ReviewReceipt(
        source_sha256=source.raw_sha256,
        proposition_sha256=ReceivableStatement.model_construct(**fields).proposition_sha256,
        actor=VALIDATOR_ACTOR,
        version=VALIDATOR_VERSION,
        mode="qualified_automatic",
        reason="真实已曝光来源的工程契约夹具，不产生独立风险判断",
    )
    statement = ReceivableStatement(**fields, receipt=receipt)
    selections = tuple(
        CustomerBalanceSelection(
            period=a.period,
            candidate_fact_ids=(a.fact_id,),
            statement_hashes=(statement.sha256,),
            canonical_fact_id=a.fact_id,
        )
        for a in amounts
        if a.metric_code == "customer_receivables_net"
    )
    return base, statement, tuple(amounts), tuple(numbers), selections


def inputs():
    data, statement, amounts, numbers, selections = contract_parts()
    data.update(
        disclosures=[],
        cash_compositions=[],
        narrative_amounts=[a.model_dump(mode="json") for a in amounts],
        text_numbers=[n.model_dump(mode="json") for n in numbers],
        receivable_statements=[statement.model_dump(mode="json")],
        customer_balances=[s.model_dump(mode="json") for s in selections],
    )
    data["policy"].update(
        receivable_basis="qualified_customer_receivables_v1",
        revenue_metric="net_sales",
        information_cutoff="2026-10-23",
        max_period_day_difference=1,
        qualification_hashes=[
            statement.receipt.sha256,
            *(a.sha256 for a in amounts),
            *(n.sha256 for n in numbers),
            *(s.sha256 for s in selections),
        ],
    )
    data["resources"].update(max_facts=1000, max_text_bytes=1048576)
    return DiligenceInputs.model_validate(data)


def rehash(data):
    """攻击者同步更新摘要后，语义约束仍须成立；此函数只用于工程变异。"""
    amounts = {a["fact_id"]: NarrativeAmount.model_validate(a) for a in data["narrative_amounts"]}
    statements = []
    owner = {}
    for raw in data["receivable_statements"]:
        for entry in raw["entries"]:
            if entry["fact_id"] in amounts:
                entry["amount_sha256"] = amounts[entry["fact_id"]].sha256
        raw["receipt"]["proposition_sha256"] = canonical_args_sha256(
            {k: v for k, v in raw.items() if k != "receipt"}
        )
        statement = ReceivableStatement.model_validate(raw)
        statements.append(statement)
        owner.update({str(e.fact_id): statement.sha256 for e in statement.entries})
    for selection in data["customer_balances"]:
        selection["statement_hashes"] = sorted(
            {owner[i] for i in selection["candidate_fact_ids"] if i in owner}
        ) or [statements[0].sha256]
    data["policy"]["qualification_hashes"] = list(
        dict.fromkeys(
            [
                *(a.sha256 for a in amounts.values()),
                *(TextNumber.model_validate(n).sha256 for n in data["text_numbers"]),
                *(s.receipt.sha256 for s in statements),
                *(canonical_args_sha256(s) for s in data["customer_balances"]),
                *(
                    ReceivableReviewNote.model_validate(n).sha256
                    for n in data.get("customer_review_notes", ())
                ),
            ]
        )
    )
    return data
