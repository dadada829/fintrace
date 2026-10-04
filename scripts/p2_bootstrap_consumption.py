"""从既有真实消费证据重建 F-02 历史基线；不调用生产解析或改写旧记录。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
from scripts.p2_consumption import Baseline, HistoricalReport, Report, entity_key
from scripts.p2_gold_contract import load_manifest

INVENTORY = "docs/reviews/p2-data-v1/inventory.json"
FIRST = "docs/reviews/p2-core-revision2-first-run/consumption-start.json"
V3 = "docs/reviews/p2-core-labels-v3/manifest.json"
RUNS = (
    "backend/var/p2-eval/p2-gold-v3-formal-acceptance-ocr",
    "backend/var/p2-eval/p2-gold-v3-formal-acceptance-2",
)


def read(path: str) -> dict:
    return dict(json.loads((ROOT / path).read_bytes()))


def evidence(path: str) -> str:
    return path + "@sha256:" + hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def capture() -> tuple[Baseline, dict]:
    history: dict[tuple, HistoricalReport] = {}
    for row in read(INVENTORY)["records"]:
        if not row["previously_consumed"]:
            raise ValueError("归档未证明生产消费，不能自动记为已消费")
        report = Report(
            document_id=Path(row["path"]).stem,
            market=row["market"],
            entity_key=entity_key(row["market"], row["entity_key"]),
            report_year=int(row["report_end"][:4]),
            report_type="annual",
            sha256=row["sha256"],
        )
        history[(*report.identity, report.sha256)] = HistoricalReport(
            report=report,
            first_consumed_at=row.get("first_consumed_at"),
            evidence=evidence(INVENTORY),
        )
    first = read(FIRST)
    for row in first["first_consumed_holdout"]:
        from scripts.p2_gold_contract import GoldDocument

        report = Report.from_document(GoldDocument.model_validate(row))
        history[(*report.identity, report.sha256)] = HistoricalReport(
            report=report, first_consumed_at=first["started_at"], evidence=evidence(FIRST)
        )
    manifest, digest = load_manifest(ROOT / V3)
    documents = {d.document_id: d for d in manifest.documents}
    runs = []
    for run in RUNS:
        summary, detail = read(run + "/summary.json"), read(run + "/details.json")
        if summary["environment"]["manifest_sha256"] != digest:
            raise ValueError("历史生产运行不属于冻结 v3")
        if {d["document_id"] for d in detail["documents"]} != set(documents):
            raise ValueError("历史运行未完整消费冻结成员")
        for row in detail["documents"]:
            report = Report.from_document(documents[row["document_id"]])
            if row["sha256"] != report.sha256:
                raise ValueError("历史生产消费原文与冻结字节不同")
            key = (*report.identity, report.sha256)
            if key not in history:
                history[key] = HistoricalReport(
                    report=report,
                    first_consumed_at=summary["environment"]["started_at"],
                    evidence=evidence(run + "/details.json"),
                )
        runs.append(
            {
                "summary": summary,
                "source_summary": evidence(run + "/summary.json"),
                "source_details": evidence(run + "/details.json"),
                "documents": [
                    {k: d[k] for k in ("document_id", "sha256", "active_facts")}
                    for d in detail["documents"]
                ],
                "case_counts": dict(Counter(c["status"] for c in detail["cases"])),
            }
        )
    return (
        Baseline(
            schema_version="p2-consumption-baseline-v1",
            reports=[history[k] for k in sorted(history)],
        ),
        {"manifest": evidence(V3), "runs": runs},
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=False)
    baseline, proof = capture()
    for name, payload in (("baseline", baseline.model_dump()), ("historical-runs", proof)):
        (args.out_dir / (name + ".json")).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
    print(json.dumps({"historical_documents": len(baseline.reports), "runs": len(proof["runs"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
