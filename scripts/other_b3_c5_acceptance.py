"""B3 C5：只读真实原库，冻结可供现有工作流消费的费用来源输入。"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models.fact_jobs import FactProductionJob
from app.db.models.ingest import Document
from app.diligence.analysis import analyze_diligence
from app.diligence.contracts import AnalysisScope, SnapshotArtifact
from app.diligence.inputs import (
    AnnualInterestExpenseReview,
    BusinessPolicy,
    DiligenceInputs,
)
from app.diligence.protocol import ResourcePolicy
from app.diligence.snapshot import read_snapshot
from app.facts.production import producer_digest
from app.runs.isolation import EnvironmentBinding, snapshot_environment


def save(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def ui_fixture(private: Path) -> None:
    """仅生成浏览器路由夹具，不登记输入、不创建运行、不写发布产物。"""
    from app.diligence.report_reader import (
        _citation_ids_by_claim,
        _citation_ids_by_source,
        _claim_view,
    )

    inputs = DiligenceInputs.model_validate_json((private / "inputs.json").read_bytes())
    fact = next(f for f in inputs.target.snapshot.facts if f.source.normalization_proof)
    report = analyze_diligence(inputs).model_dump(mode="json")
    run_id, direct_id, calculation_id, citation_id, artifact_id = [
        str(uuid.uuid4()) for _ in range(5)
    ]
    direct = {
        "claim_id": direct_id,
        "snapshot_sha256": inputs.sha256,
        "value": str(fact.value),
        "unit": fact.unit,
        "scale": fact.scale,
        "currency": fact.currency,
        "entity_id": str(fact.entity_id),
        "scope": fact.scope,
        "period": fact.period.model_dump(mode="json"),
        "source_kind": "fact",
        "source_id": str(fact.fact_id),
        "formula_id": None,
        "formula_version": None,
        "inputs": [],
    }
    calculation = {
        **direct,
        "claim_id": calculation_id,
        "value": "0",
        "scale": 1,
        "unit": "currency",
        "source_kind": "calculation",
        "source_id": None,
        "formula_id": "isolated-b3-c5-ui-fixture-only",
        "formula_version": "test-only",
        "inputs": [{"role": "fixture_input", "fact_id": str(fact.fact_id)}],
    }
    report["claims"] = [direct, calculation]
    report["citations"] = [
        {
            "citation_id": citation_id,
            "source": fact.source.model_dump(mode="json"),
            "claim_ids": [direct_id, calculation_id],
            "supports": "隔离费用展示夹具：仅核验页面，不是实际发布报告或财务计算结果",
        }
    ]
    facts = inputs.facts()
    claims = {
        claim["claim_id"]: {
            "schema_version": "p7-claim-read-v1",
            "run_id": run_id,
            "report_sha256": inputs.sha256,
            "claim": _claim_view(
                claim,
                facts,
                _citation_ids_by_claim(report),
                _citation_ids_by_source(report, facts),
            ).model_dump(mode="json"),
        }
        for claim in report["claims"]
    }
    document = {
        "schema_version": "p7-report-read-v1",
        "source_run_id": run_id,
        "report_key": "isolated-b3-c5-ui-fixture-only",
        "artifact_id": artifact_id,
        "published_sha256": inputs.sha256,
        "bytes_sha256": inputs.sha256,
        "byte_size": len(json.dumps(report).encode()),
        "version": 1,
        "decision_id": None,
        "payload": {"report": report},
        "claim_metrics": [
            {
                "claim_id": direct_id,
                "metric_code": fact.metric_code,
                "metric_name": claims[direct_id]["claim"]["metric_name"],
            }
        ],
        "document_names": [{"doc_id": str(fact.source.doc_id), "filename": "orcl-2024.htm"}],
    }
    save(
        private / "isolated-ui-fixture.json",
        {
            "evidence_kind": "isolated browser response fixture, never persisted or published",
            "run_id": run_id,
            "report": document,
            "claims": claims,
            "expected_source": claims[direct_id]["claim"]["source"],
            "source_input_sha256": inputs.sha256,
        },
    )
    print("Saved explicitly isolated browser fixture; no database or provider calls")


async def freeze(args: argparse.Namespace) -> None:
    evidence = args.evidence.resolve()
    private = args.private.resolve()
    if (private / "inputs.json").exists() or (evidence / "snapshot.json").exists():
        raise ValueError("保留已有收据，请为新候选使用新的输出目录")
    base = ROOT / "docs/implementation/2026-11-04-other-b3-evidence/review/database-v1"
    plan = json.loads((base / "documents.json").read_bytes())
    spec = next(d for d in plan["documents"] if d["document_id"] == "orcl-2024")
    uploads = json.loads((base.parent / "database-v1-resumed/uploads.json").read_bytes())
    upload = next(d for d in uploads if d["document_id"] == spec["document_id"])
    resources = json.loads(args.resources.read_bytes())
    if resources["database"] != "fintrace_pdf_e54b466c4c1c":
        raise ValueError("本探针只接受已登记的 B3 原 QA 库")
    engine = create_async_engine(resources["reader_url"], hide_parameters=True)
    factory = async_sessionmaker(engine)
    business_policy = BusinessPolicy.model_validate_json(
        (ROOT / "docs/evaluation/p5/business-policy-v1.json").read_bytes()
    )
    code = producer_digest()
    try:
        frozen = await snapshot_environment(
            factory,
            schema_name="public",
            forbidden_databases=["fintrace", "fintrace_eval"],
            max_rows_per_table=1000000,
        )
        if (frozen["database"], frozen["role"]) != (
            resources["database"],
            resources["reader_role"],
        ):
            raise ValueError("真实只读身份与登记不符")
        binding = EnvironmentBinding(
            **frozen,
            forbidden_databases=["fintrace", "fintrace_eval"],
            max_rows_per_table=1000000,
        )
        async with factory() as session:
            job = await session.get(
                FactProductionJob,
                uuid.UUID(upload["processing"]["facts"]["job_id"]),
            )
            if job is None:
                raise ValueError("缺少登记的事实作业")
            doc = await session.get(Document, job.doc_id)
            if doc is None:
                raise ValueError("缺少登记的原件")
            refs = [r for r in spec["references"] if r["expected_qualified"]]
            periods = sorted({(r["period_start"], r["period_end"]) for r in refs})
            analysis = AnalysisScope.model_validate(
                {
                    "entity_id": job.entity_id,
                    "scope": "consolidated",
                    "currency": refs[0]["currency"],
                    "periods": [{"kind": "duration", "start": s, "end": e} for s, e in periods],
                    "documents": [
                        {
                            "doc_id": doc.doc_id,
                            "file_sha256": doc.file_hash,
                            "version": doc.version,
                            "source_kind": str(doc.source_kind),
                            "original_bytes": doc.byte_size,
                            "parser_version": "registered-qa-original",
                        }
                    ],
                }
            )
            policy = ResourcePolicy(
                profile="bounded-b3-c5-qa-v1",
                basis=(
                    (
                        "Existing QA original; bounded 32 MiB snapshot, 1 MiB report "
                        "and 300s compute; not production capacity."
                    ),
                ),
                max_documents=1,
                max_peer_documents=0,
                max_facts=4096,
                max_original_bytes=doc.byte_size,
                max_text_bytes=1024 * 1024,
                max_snapshot_bytes=32 * 1024 * 1024,
                max_report_bytes=1024 * 1024,
                max_hypotheses=128,
                max_states=32,
                max_actions=128,
                max_repairs=2,
                sql_timeout_ms=60000,
                compute_timeout_ms=300000,
                cancellation_batch=1,
            )
        result = await read_snapshot(
            factory,
            binding=binding,
            analysis=analysis,
            parser_version="registered-qa-original",
            decimal_policy=business_policy.equations.decimal,
            resources=policy,
            proof_version=args.proof_version,
        )
        replay = SnapshotArtifact.model_validate_json(result.artifact.model_dump_json())
        if replay != result.artifact:
            raise ValueError("真实快照完整回放不一致")
        save(private / "snapshot.json", replay.model_dump(mode="json"))
        checks = []
        for ref in refs:
            matches = [
                f
                for f in replay.snapshot.facts
                if (
                    f.metric_code,
                    str(f.value),
                    f.period.start.isoformat(),
                    f.period.end.isoformat(),
                    f.unit,
                    f.scale,
                    f.currency,
                )
                == (
                    ref["metric_code"],
                    ref["value"],
                    ref["period_start"],
                    ref["period_end"],
                    ref["unit"],
                    ref["scale"],
                    ref["currency"],
                )
            ]
            checks.append({"reference": ref, "correct": len(matches) == 1})
        if not all(c["correct"] for c in checks) or replay.snapshot.gaps:
            save(
                evidence / "snapshot-failure.json",
                {
                    "checks": checks,
                    "gaps": [g.model_dump(mode="json") for g in replay.snapshot.gaps],
                },
            )
            raise ValueError("原冻结 B3 参考或来源存在缺口")
        expense_review = None
        if args.interest_expense_review:
            annual_periods = tuple(
                sorted(
                    {
                        f.period
                        for f in replay.snapshot.facts
                        if f.metric_code == "interest_expense"
                    },
                    key=lambda p: p.end,
                )
            )
            # 此开发样例的年度资格沿真实 B3 原始证明离线重放，不从日期长度推断。
            for fact in replay.snapshot.facts:
                if (
                    fact.metric_code == "interest_expense"
                    and fact.source.qualified_note_value() is None
                ):
                    raise ValueError("本次 Oracle 年度登记缺少原始 B3 年度证明")
            expense_review = AnnualInterestExpenseReview(
                annual_periods=annual_periods,
                max_period_day_difference=7,
                basis="原冻结 Oracle B3 年度原表资格；允许 52/53 周年度的天数差，不按天数推断年度",
            )
        inputs = DiligenceInputs(
            target=replay,
            resources=policy,
            policy=business_policy,
            interest_expense_review=expense_review,
        )
        report = analyze_diligence(inputs)
        normalized = [f for f in replay.snapshot.facts if f.source.normalization_proof is not None]
        used = {c.source_id for c in report.claims if c.source_kind == "fact"}
        if producer_digest() != code:
            raise ValueError("运行期间产品代码发生变化")
        save(private / "inputs.json", inputs.model_dump(mode="json"))
        receipt = {
            "app_sha256": code,
            "reader_identity": [frozen["database"], frozen["role"], "on"],
            "original_database_unchanged": True,
            "binding_sha256": binding.fingerprint,
            "input_sha256": inputs.sha256,
            "snapshot_sha256": replay.snapshot_sha256,
            "snapshot_bytes": len(replay.model_dump_json().encode()),
            "qualified_facts": len(replay.snapshot.facts),
            "gaps": 0,
            "B3_references": len(checks),
            "B3_correct": sum(c["correct"] for c in checks),
            "normalized_facts": len(normalized),
            "checks": checks,
            "normalized_facts_used_by_existing_rules": sum(f.fact_id in used for f in normalized),
            "existing_rule_report_claims": len(report.claims),
            "existing_rule_report_citations": len(report.citations),
            "normalized_sources": [
                {
                    "fact_id": str(f.fact_id),
                    "metric_code": f.metric_code,
                    "source_value": str(f.source.cell_value),
                    "qualified_value": str(f.value),
                    "source": {
                        k: v
                        for k, v in f.source.model_dump(mode="json").items()
                        if k != "normalization_proof"
                    },
                    "proof_sha256": f.source.normalization_proof.payload_sha256,
                }
                for f in normalized
            ],
            "actual_report_publication_and_browser": False,
        }
        save(evidence / "snapshot.json", receipt)
        print(
            {k: v for k, v in receipt.items() if k not in {"normalized_sources", "checks"}},
            flush=True,
        )
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--resources",
        required=False,
        type=Path,
        help="已登记原库私有凭据文件；不输出内容",
    )
    parser.add_argument("--private", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--ui-fixture-only", action="store_true")
    parser.add_argument(
        "--proof-version",
        choices=("p5-b3-note-value-v1", "p5-b3-note-value-v2"),
        default="p5-b3-note-value-v1",
    )
    parser.add_argument("--interest-expense-review", action="store_true")
    args = parser.parse_args()
    if args.ui_fixture_only:
        ui_fixture(args.private)
    else:
        if args.resources is None:
            parser.error("freeze requires --resources")
        asyncio.run(freeze(args))


if __name__ == "__main__":
    main()
