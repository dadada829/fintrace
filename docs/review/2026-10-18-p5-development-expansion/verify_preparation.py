"""只读核验已生成的开发包；复用已完成的规则运行，不访问数据库或模型。"""

import hashlib
import json
import socket
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))

from app.diligence.analysis import DiligenceAnalysis, render_diligence, verify_diligence
from app.diligence.inputs import DiligenceInputs


def main():
    base = Path(__file__).parent
    proof = json.loads((base / "verification.json").read_bytes())
    all_facts = {}
    with patch.object(socket.socket, "connect", side_effect=AssertionError("Offline TCP forbidden")):
        for expected in proof["sources"]:
            key = expected["source"]
            folder = (
                ROOT / "docs/review/2026-10-18-p5-completion/accepted/offline"
                if key == "aapl-2025" else
                base / "offline" / ("wmt-2025-net-sales" if key == "wmt-2025" else key)
            )
            inputs = DiligenceInputs.model_validate_json((folder / "inputs.json").read_bytes())
            report = DiligenceAnalysis.model_validate_json((folder / "report.json").read_bytes())
            if inputs.sha256 != expected["input_sha256"] or report.sha256 != expected["report_sha256"]:
                raise ValueError("Previously executed input/report identity differs")
            verify_diligence(report, inputs)
            rendered = render_diligence(report)
            if rendered.markdown != (folder / "report.md").read_text(encoding="utf-8"):
                raise ValueError("Markdown differs")
            if rendered.unbound_occurrences:
                raise ValueError("Financial occurrences are unbound")
            all_facts.update({str(f.fact_id): f.model_dump(mode="json") for f in inputs.target.snapshot.facts})
        packet = ROOT / "docs/evaluation/p5/development-expansion-v3"
        manifest = json.loads((packet / "manifest.json").read_bytes())
        for name, digest in manifest["files"].items():
            if hashlib.sha256((packet / name).read_bytes()).hexdigest() != digest:
                raise ValueError(f"Review packet changed: {name}")
        cases = [json.loads(line) for line in (packet / "candidates.jsonl").read_bytes().splitlines()]
        if len(cases) != 192 or len({c["case_id"] for c in cases}) != 192:
            raise ValueError("Candidate count/identity differs")
        for case in cases:
            if case["review_actor"] or case["review_label"] is not None or case["proposal_is_gold"]:
                raise ValueError("This preparation proof cannot claim reviewed gold")
            for fact in case["facts"]:
                if fact != all_facts.get(fact["fact_id"]):
                    raise ValueError("Candidate fact differs from its frozen source")
            for quote in case["narrative_candidates"]:
                if hashlib.sha256(quote["quote"].encode()).hexdigest() != quote["quote_sha256"]:
                    raise ValueError("Quote bytes differ")
                if quote["end"] - quote["start"] != len(quote["quote"]):
                    raise ValueError("Quote interval differs")
        rejected = DiligenceAnalysis.model_validate_json(
            (base / "offline/wmt-2025/report.json").read_bytes()
        )
        corrected = DiligenceAnalysis.model_validate_json(
            (base / "offline/wmt-2025-net-sales/report.json").read_bytes()
        )
        if sum(r.code == "R04" and str(r.outcome) == "triggered" for r in rejected.rules) != 3:
            raise ValueError("Original incompatible-revenue trial was rewritten")
        if sum(r.code == "R04" and str(r.outcome) == "clear" for r in corrected.rules) != 3:
            raise ValueError("Corrected revenue trial differs")
    print(json.dumps({
        "verified_reports": len(proof["sources"]), "candidate_cases": len(cases),
        "target_facts": proof["targets"]["qualified_facts"], "unbound_occurrences": 0,
        "reviewed_gold": 0, "model_send_attempts": 0,
    }))


if __name__ == "__main__":
    main()
