"""从实际只读来源生成SAP R01快照与报告，逐项核对已签收标签。"""

import asyncio
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.diligence.analysis import analyze_diligence, render_diligence, verify_diligence
from app.diligence.contracts import AnalysisScope, DecimalPolicy
from app.diligence.inputs import BusinessPolicy, DiligenceInputs
from app.diligence.protocol import ResourcePolicy
from app.diligence.snapshot import read_snapshot
from app.runs.isolation import EnvironmentBinding
from scripts.p5_probe_sap_signed_fact_readiness import reviewed_cases
from scripts.p5_register_lottery_fy2023_source import helper

BASE = ROOT / "docs/review/2026-10-29-p5-sap-r01-admission-evidence"
RUNTIME = ROOT / "docs/review/2026-10-29-p5-sap-r01-runtime-evidence"
SOURCE = ROOT / "docs/review/2026-10-28-p5-subtotal-source-evidence"


def save(path, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    if path.exists() and path.read_bytes() != raw:
        raise ValueError("不得覆盖已冻结候选")
    path.write_bytes(raw)


async def main():
    BASE.mkdir(exist_ok=True)
    reviewed, decision, decision_sha = reviewed_cases()
    cases = [
        {
            **case,
            "source_key": case["cells"][0]["source_key"],
            "period_end": case["period_end_start"][0],
        }
        for case in reviewed
        if case.get("rule") == "R01"
    ]
    results = []
    implementation = {
        str(p.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted((ROOT / "backend/app/ingest").glob("*.py"))
    }
    version = (
        "sap-native-ingest-"
        + hashlib.sha256(json.dumps(implementation, sort_keys=True).encode()).hexdigest()[:16]
    )
    for spec in json.loads((SOURCE / "sources.json").read_bytes()):
        key = spec["key"]
        record = json.loads((RUNTIME / key / "ingestion.json").read_bytes())
        out = BASE / key
        out.mkdir(exist_ok=True)
        binding = EnvironmentBinding.model_validate_json(
            (RUNTIME / key / "reader-binding.json").read_bytes()
        )
        helpers = helper()
        helpers.PRIVATE = ROOT / ("backend/var/p5-sap-r01-20261029/" + key)
        engine = create_async_engine(
            helpers.reader_url(),
            connect_args={
                "server_settings": {
                    "search_path": "public,fts",
                    "default_transaction_read_only": "on",
                }
            },
        )
        source_cases = [c for c in cases if c["source_key"] == key]
        scope = AnalysisScope.model_validate(
            {
                "entity_id": record["entity_id"],
                "scope": "consolidated",
                "currency": "EUR",
                "periods": [
                    {"kind": "point_in_time", "start": None, "end": p}
                    for p in sorted({c["period_end"] for c in source_cases})
                ],
                "documents": [
                    {
                        "doc_id": record["doc_id"],
                        "file_sha256": spec["sha256"],
                        "version": 1,
                        "source_kind": "html_filing",
                        "original_bytes": spec["bytes"],
                        "parser_version": version,
                    }
                ],
            }
        )
        resources = json.loads((ROOT / "docs/evaluation/p5/aapl-2025-resources.json").read_bytes())
        resources.update(
            profile="sap-r01-native-readonly", max_original_bytes=spec["bytes"], max_facts=6
        )
        resources = ResourcePolicy.model_validate(resources)
        try:
            read = await read_snapshot(
                async_sessionmaker(engine),
                binding=binding,
                analysis=scope,
                parser_version=version,
                decimal_policy=DecimalPolicy(
                    precision=28,
                    rounding="ROUND_HALF_EVEN",
                    version="p5-decimal-v1-p2-default-context",
                ),
                resources=resources,
            )
        finally:
            await engine.dispose()
        if len(read.artifact.snapshot.facts) != 6 or read.artifact.snapshot.gaps:
            raise ValueError("原生快照资格不完整")
        policy = json.loads((ROOT / "docs/evaluation/p5/business-policy-v1.json").read_bytes())
        policy.update(
            information_cutoff="2026-10-18",
            qualification_hashes=[],
            revenue_metric=None,
            threshold_basis="SAP已签收R01标签，沿用原容差并保留舍入限定；不认定财务错误",
        )
        value = DiligenceInputs(
            schema_version="p5-diligence-inputs-v2",
            target=read.artifact,
            policy=BusinessPolicy.model_validate(policy),
            resources=resources,
        )
        report = analyze_diligence(value)
        verify_diligence(report, value)
        for case in source_cases:
            rule = next(
                r
                for r in report.rules
                if r.code == case["rule"] and r.period.end.isoformat() == case["period_end"]
            )
            label = next(x for x in decision["labels"] if x["case_id"] == case["case_id"])
            expected = "clear" if label["label"] == "clear" else "triggered"
            if rule.outcome.value != expected:
                raise ValueError("原生结果与独立标签不一致")
            results.append(
                {
                    "case_id": case["case_id"],
                    "outcome": rule.outcome.value,
                    "input_sha256": value.sha256,
                    "rounding_caveat": spec["rounding_notice"]["exact"],
                    "dependency_group": case["dependency_group"],
                }
            )
        save(out / "snapshot.json", read.artifact.model_dump(mode="json"))
        save(out / "inputs.json", value.model_dump(mode="json"))
        save(out / "report.json", report.model_dump(mode="json"))
        (out / "report.md").write_text(render_diligence(report).markdown, encoding="utf-8")
        note = (
            "# R01复核限定\n\n"
            + "本报告的R01结果只表示原容差下的勾稽信号。负责人签收范围为开发候选，"
            + "不认定财务错误；原生报告没有裁定差异成因。\n\n"
            + "该原件明确提示："
            + spec["rounding_notice"]["exact"]
            + "\n\n"
            + "保留原件舍入限定；不把另一版本比较列拼入本报告，不修改事实原值或容差。\n\n"
            + "原件："
            + spec["url"]
            + "\n"
        )
        (out / "review-notes.md").write_text(note, encoding="utf-8")
    save(BASE / "implementation.json", implementation)
    summary = {
        "results": results,
        "views": len(results),
        "clear": sum(r["outcome"] == "clear" for r in results),
        "triggered": sum(r["outcome"] == "triggered" for r in results),
        "qualified_facts": 12,
        "new_gold": 0,
        "decision_sha256": decision_sha,
        "model_calls": 0,
    }
    save(BASE / "summary.json", summary)
    print(json.dumps({k: v for k, v in summary.items() if k != "results"}))


if __name__ == "__main__":
    asyncio.run(main())
