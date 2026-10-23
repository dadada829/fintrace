"""真实来源的客户分项资格、完整离线输入与报告；不设业务阈值。"""

from __future__ import annotations

import argparse
import asyncio
import json
import socket
import sys
from datetime import date
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source import OUT, PACKET, REVIEW, ROOT, json_bytes, load, sha, write_new

from app.diligence.analysis import analyze_diligence, render_diligence, verify_diligence
from app.diligence.contracts import AnalysisPeriod, NarrativeSource, SnapshotArtifact
from app.diligence.inputs import (
    BusinessPolicy,
    DiligenceInputs,
    ReceivableReviewNote,
    ReceivableStatement,
    ReviewReceipt,
    TextNumber,
)
from app.diligence.narrative import SUFFIX, NarrativeAmount
from app.diligence.protocol import ResourcePolicy
from app.diligence.receivables import (
    VALIDATOR_ACTOR,
    VALIDATOR_VERSION,
    CustomerBalanceSelection,
    ReceivableEntry,
    metric_for,
    parse_receivables,
)
from app.diligence.receivables_source import (
    ReceivableSourceContext,
    observation_sha256,
    verify_receivable_sources,
)
from app.ingest.normalize import parse_number
from app.runs.canonical import canonical_args_sha256
from app.runs.isolation import EnvironmentBinding


async def actual_sources():
    import psycopg
    from psycopg.rows import dict_row
    from run import reader_url

    url = reader_url().set(drivername="postgresql").render_as_string(hide_password=False)
    originals = json.loads((OUT / "ingestion.json").read_bytes())
    census = json.loads(
        (ROOT / "docs/review/2026-10-23-p5-r07-proposal-evidence/table-census.json").read_bytes()
    )
    result = []
    with psycopg.connect(
        url,
        row_factory=dict_row,
        options="-c default_transaction_read_only=on -c statement_timeout=60000",
    ) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        for original in originals:
            expected = next(
                r["paragraph"] for r in census if r["source_id"] == original["source_id"]
            )
            block = conn.execute(
                "SELECT block_id,text,source_anchor FROM blocks WHERE doc_id=%s AND order_index=%s",
                (original["doc_id"], expected["block_ordinal"]),
            ).fetchone()
            if not block or (block["text"], block["source_anchor"]) != (
                expected["text"],
                expected["source_anchor"],
            ):
                raise ValueError("实际完整块与已复核来源不同")
            chunks = conn.execute(
                "SELECT chunk_id,text FROM chunks WHERE doc_id=%s AND chunk_type='text' "
                "AND min_block_order<=%s AND max_block_order>=%s",
                (original["doc_id"], expected["block_ordinal"], expected["block_ordinal"]),
            ).fetchall()
            matches = [c for c in chunks if block["text"] in c["text"]]
            if len(matches) != 1:
                raise ValueError("完整块没有唯一实际文本切片")
            source = NarrativeSource(
                doc_id=original["doc_id"],
                file_sha256=original["source_sha256"],
                chunk_id=matches[0]["chunk_id"],
                block_ids=(block["block_id"],),
                start=0,
                end=len(block["text"]),
                raw_text=block["text"],
                raw_sha256=sha(block["text"].encode()),
                source_anchor=block["source_anchor"],
            )
            result.append(
                {
                    "source_id": original["source_id"],
                    "source": source.model_dump(mode="json"),
                    "block_ordinal": expected["block_ordinal"],
                    "chunk_sha256": sha(matches[0]["text"].encode()),
                }
            )
    return result


def build(records):
    cases, _, _ = load()
    reviews = {r["case_id"]: r for r in json.loads((REVIEW / "review.json").read_bytes())}
    for case in cases:
        review = reviews[case["case_id"]]
        if (
            review["review_actor"] != "user"
            or review["source_consistency"] != "consistent"
            or review["period_scope_consistency"] != "accepted_by_user"
            or review["packet_case_sha256"] != sha(json_bytes(case))
        ):
            raise ValueError("不重作既有本人意见，也不能冒用其他材料复核")
    snapshot = SnapshotArtifact.model_validate_json((OUT / "amzn-2025/snapshot.json").read_bytes())
    binding = EnvironmentBinding.model_validate_json((OUT / "reader-binding.json").read_bytes())
    review_sha = sha((REVIEW / "review.json").read_bytes())
    notes = tuple(
        ReceivableReviewNote(
            case_id=case["case_id"],
            period=AnalysisPeriod.model_validate(case["period"]),
            review_actor=reviews[case["case_id"]]["review_actor"],
            notice_judgment=reviews[case["case_id"]]["notice_judgment"],
            exact_answer=reviews[case["case_id"]]["responses"][0]["exact_answer"],
            rule_gold_label=reviews[case["case_id"]]["review_label"],
            review_file_sha256=review_sha,
            review_record_sha256=canonical_args_sha256(reviews[case["case_id"]]),
        )
        for case in cases
    )
    amounts, numbers, statements = [], [], []
    source_ids = {}
    for record in records:
        source = NarrativeSource.model_validate(record["source"])
        groups, parsed = parse_receivables(source.raw_text)
        entries = []
        for item in parsed:
            suffix = SUFFIX.match(source.raw_text, item.amount.end)
            if suffix is None:
                raise ValueError("金额量级缺失")
            magnitude = suffix["magnitude"]
            amount = NarrativeAmount(
                fact_id=uuid5(NAMESPACE_URL, f"p5-rcv-v1:{source.sha256}:{item.amount.start}"),
                entity_id=snapshot.snapshot.analysis.entity_id,
                metric_code=metric_for(item.component),
                scope="consolidated",
                period=AnalysisPeriod(
                    kind="point_in_time",
                    start=None,
                    end=groups[item.date_group].ends[item.date_index],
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
            source_ids[amount.fact_id] = record["source_id"]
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
            numbers.append(
                TextNumber(
                    source_sha256=source.raw_sha256,
                    start=amount.start,
                    end=amount.end,
                    kind="financial",
                    fact_id=amount.fact_id,
                )
            )
        numbers.extend(
            TextNumber(source_sha256=source.raw_sha256, start=n.start, end=n.end, kind="date")
            for group in groups
            for n in group.numbers
        )
        fields = {
            "entity_id": snapshot.snapshot.analysis.entity_id,
            "scope": snapshot.snapshot.analysis.scope,
            "currency": "USD",
            "source": source,
            "available_by": date(2026, 10, 23),
            "availability_evidence_sha256": "0" * 64,
            "comparison_basis": "customer_receivables_net_only",
            "comparison_review_sha256": review_sha,
            "comparability": "verified",
            "date_groups": groups,
            "entries": tuple(entries),
        }
        fields["availability_evidence_sha256"] = observation_sha256(
            ReceivableStatement.model_construct(**fields), binding
        )
        receipt = ReviewReceipt(
            source_sha256=source.raw_sha256,
            proposition_sha256=ReceivableStatement.model_construct(**fields).proposition_sha256,
            actor=VALIDATOR_ACTOR,
            version=VALIDATOR_VERSION,
            mode="qualified_automatic",
            reason="核对已曝光原件完整段落、并列日期/金额/限定词，绑定原本人复核材料与本期观察；不新增风险标签。",
        )
        statements.append(ReceivableStatement(**fields, receipt=receipt))
    originals = json.loads((PACKET / "customer-receivables.json").read_bytes())["balances"]
    selections = []
    for end, preferred in sorted(originals.items()):
        candidates = [
            a
            for a in amounts
            if a.metric_code == "customer_receivables_net" and a.period.end.isoformat() == end
        ]
        main = [
            a
            for a in candidates
            if source_ids[a.fact_id] == preferred["source"]["source_id"]
            and a.start == preferred["number_start"]
        ]
        if len(main) != 1 or any(
            a.value != Decimal(preferred["reported_value"]) for a in candidates
        ):
            raise ValueError("主选映射或重叠客户余额变化")
        selections.append(
            CustomerBalanceSelection(
                period=main[0].period,
                candidate_fact_ids=tuple(sorted((a.fact_id for a in candidates), key=str)),
                canonical_fact_id=main[0].fact_id,
                statement_hashes=tuple(
                    sorted(
                        s.sha256
                        for s in statements
                        if any(e.fact_id in {a.fact_id for a in candidates} for e in s.entries)
                    )
                ),
            )
        )
    policy = json.loads((ROOT / "docs/evaluation/p5/business-policy-v1.json").read_bytes())
    policy.update(
        receivable_basis="qualified_customer_receivables_v1",
        revenue_metric="net_sales",
        max_period_day_difference=1,
        information_cutoff="2026-10-23",
        qualification_hashes=[
            *(s.receipt.sha256 for s in statements),
            *(a.sha256 for a in amounts),
            *(n.sha256 for n in numbers),
            *(s.sha256 for s in selections),
            *(n.sha256 for n in notes),
        ],
        threshold_basis="ADR-0062：按2026-10-23可得资料回顾客户余额/总收入周转，阈值未配置；技术资格和本人提醒标签分开。",
    )
    if any(
        policy.get(k) is not None
        for k in [
            "divergence_threshold",
            "receivable_days_increase",
            "inventory_days_increase",
            "goodwill_equity_threshold",
        ]
    ):
        raise ValueError("禁止顺带冻结业务阈值")
    resources = json.loads((OUT / "amzn-2025/resources.json").read_bytes())
    text_bytes = (
        sum(len(f.source.raw_text.encode()) for f in snapshot.snapshot.facts)
        + sum(len(a.source.raw_text.encode()) for a in amounts)
        + sum(len(s.source.raw_text.encode()) for s in statements)
    )
    resources.update(
        profile="p5-customer-receivables-development-v1",
        max_facts=len(snapshot.snapshot.facts) + len(amounts),
        max_text_bytes=text_bytes,
        basis=[
            "四份原件、四条表格收入、三十二条段落金额；完整段落每次承载均计文本，输入/报告不超过既有1MiB工程界。"
        ],
    )
    inputs = DiligenceInputs(
        target=snapshot,
        narrative_amounts=tuple(amounts),
        text_numbers=tuple(numbers),
        receivable_statements=tuple(statements),
        customer_balances=tuple(selections),
        customer_review_notes=notes,
        policy=BusinessPolicy.model_validate(policy),
        resources=ResourcePolicy.model_validate(resources),
    )
    report = analyze_diligence(inputs)
    verify_diligence(report, inputs)
    rendered = render_diligence(report)
    calculations = []
    for case in cases:
        result = next(
            r
            for r in report.rules
            if r.code == "R07" and r.period.model_dump(mode="json") == case["period"]
        )
        if (
            len(result.measures) != 3
            or result.version != "3"
            or result.outcome != "unassessed"
            or result.reason != "policy_unconfigured"
        ):
            raise ValueError("空阈值新规则未保留完整算式或被误判")
        fractions = {}
        for prefix in ["current", "prior"]:
            balances = {
                k: Fraction(Decimal(v["reported_value"])) * v["scale"]
                for k, v in case["customer_receivables"].items()
            }
            a, b = (
                ("shared_balance", "current_closing")
                if prefix == "current"
                else ("prior_opening", "shared_balance")
            )
            p = case["period"] if prefix == "current" else case["prior_period"]
            days = (date.fromisoformat(p["end"]) - date.fromisoformat(p["start"])).days + 1
            revenue = case["source_cells"][prefix + "_amount"]
            fractions[prefix + "_days"] = (
                (balances[a] + balances[b])
                / 2
                / (Fraction(Decimal(revenue["value"])) * revenue["scale"])
                * days
            )
        fractions["days_increase"] = fractions["current_days"] - fractions["prior_days"]
        with localcontext() as ctx:
            ctx.prec = 80
            if any(
                abs(
                    Decimal(fractions[m.name].numerator) / Decimal(fractions[m.name].denominator)
                    - m.value
                )
                > Decimal("1e-24")
                for m in result.measures
            ):
                raise ValueError("独立有理数计算不一致")
        calculations.append(
            {
                "case_id": case["case_id"],
                "result": result.model_dump(mode="json"),
                "independent_fractions": {
                    k: {"numerator": v.numerator, "denominator": v.denominator}
                    for k, v in fractions.items()
                },
            }
        )
    summary = {
        "originals": len(records),
        "table_revenues": len(snapshot.snapshot.facts),
        "narrative_amounts": len(amounts),
        "customer_observations": sum(a.metric_code == "customer_receivables_net" for a in amounts),
        "customer_balance_dates": len(selections),
        "date_tokens": sum(n.kind == "date" for n in numbers),
        "rules": len(report.rules),
        "unassessed": sum(r.outcome == "unassessed" for r in report.rules),
        "r07_results": sum(r.code == "R07" for r in report.rules),
        "r07_computations": len(calculations),
        "claims": len(report.claims),
        "numeric_occurrences": len(rendered.occurrences),
        "unbound_numeric_occurrences": rendered.unbound_occurrences,
        "model_send_attempts": 0,
        "new_independent_labels": 0,
        "text_bytes": text_bytes,
    }
    return inputs, {
        "inputs.json": inputs.model_dump_json().encode(),
        "report.json": report.model_dump_json().encode(),
        "report.md": rendered.markdown.encode(),
        "calculations.json": json_bytes(calculations),
        "summary.json": json_bytes(summary),
    }


async def check_actual(inputs):
    from run import reader_url
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    engine = create_async_engine(
        reader_url(),
        connect_args={
            "server_settings": {"search_path": "public,fts", "default_transaction_read_only": "on"}
        },
    )
    try:
        context = ReceivableSourceContext(
            async_sessionmaker(engine, expire_on_commit=False),
            EnvironmentBinding.model_validate_json((OUT / "reader-binding.json").read_bytes()),
            frozenset({sha((REVIEW / "review.json").read_bytes())}),
            {sha((REVIEW / "review.json").read_bytes()): (REVIEW / "review.json").read_bytes()},
        )
        await verify_receivable_sources(inputs, context)
    finally:
        await engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    records = (
        asyncio.run(actual_sources())
        if args.build
        else json.loads((OUT / "actual-sources.json").read_bytes())
    )
    with patch.object(socket.socket, "connect", side_effect=AssertionError("离线组装禁止网络")):
        inputs, payloads = build(records)
    if args.build:
        asyncio.run(check_actual(inputs))
    payloads["actual-sources.json"] = json_bytes(records)
    for name, raw in payloads.items():
        if args.check:
            if (OUT / name).read_bytes() != raw:
                raise ValueError("无法逐字重放: " + name)
        else:
            write_new(OUT / name, raw)
    sys.stdout.write(payloads["summary.json"].decode() + "\n")


if __name__ == "__main__":
    main()
