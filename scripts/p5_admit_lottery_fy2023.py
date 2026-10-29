"""已签收后继保留意见的真实来源离线准入；不新增Gold。"""

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from app.diligence.analysis import analyze_diligence, render_diligence, verify_diligence
from app.diligence.contracts import FactsSnapshot, NarrativeSource, SnapshotArtifact
from app.diligence.inputs import DiligenceInputs, Disclosure, ReviewReceipt, TextNumber
from app.diligence.narrative import NUMBER
from app.grounding.text import reference_number_spans, verify_text_numbers
from app.runs.isolation import EnvironmentBinding

BASE = ROOT / "docs/review/2026-10-29-p5-r11-lottery-admission-evidence"
RUNTIME = ROOT / "docs/review/2026-10-29-p5-r11-lottery-runtime-evidence"
REVIEW = ROOT / "docs/review/2026-10-29-p5-r11-lottery-fy2023-review"


def main():
    actual = json.loads((RUNTIME / "readback.json").read_bytes())
    source = NarrativeSource.model_validate(actual["source"])
    decision_raw = (REVIEW / "user-decision.json").read_bytes()
    decision = json.loads(decision_raw)
    if (
        decision["source_sha256"] != source.file_sha256
        or decision["exact_answer"] != "签收为独立保留意见候选，仅开发"
    ):
        raise ValueError("签收原件或范围不符")
    binding = EnvironmentBinding.model_validate_json((RUNTIME / "reader-binding.json").read_bytes())
    template = (
        ROOT / "docs/review/2026-10-23-p5-r11-admission-evidence/ffie-2023/before-inputs.json"
    )
    data = json.loads(template.read_bytes())
    snap = data["target"]["snapshot"]
    period = {"kind": "duration", "start": "2023-01-01", "end": "2023-12-31"}
    implementation = sorted((ROOT / "backend/app/ingest").glob("*.py"))
    versions = {
        str(p.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in implementation
    }
    parser_version = (
        "p5-lottery-source-"
        + hashlib.sha256(json.dumps(versions, sort_keys=True).encode()).hexdigest()[:16]
    )
    snap["analysis"].update(
        entity_id=actual["entity_id"],
        periods=[period],
        documents=[
            {
                "doc_id": str(source.doc_id),
                "file_sha256": source.file_sha256,
                "version": 1,
                "source_kind": "html_filing",
                "original_bytes": 1983073,
                "parser_version": parser_version,
            }
        ],
    )
    snap["environment"].update(
        binding_sha256=binding.fingerprint,
        schema_sha256=binding.schema_sha256,
        migration_revisions=list(binding.migration_revisions),
    )
    snap["facts"] = []
    frozen = FactsSnapshot.model_validate(snap)
    data["target"] = SnapshotArtifact(snapshot_sha256=frozen.sha256, snapshot=frozen).model_dump(
        mode="json"
    )
    payload = {
        "entity_id": frozen.analysis.entity_id,
        "period": frozen.analysis.periods[0],
        "rule_code": "R11",
        "source": source,
        "classification": "qualified",
        "material": None,
    }
    receipt = ReviewReceipt(
        source_sha256=source.raw_sha256,
        proposition_sha256=Disclosure.model_construct(**payload).proposition_sha256,
        actor="user",
        mode="human_verified",
        version="lottery-fy2023-independent-review-v1",
        reason="签收为独立保留意见候选，仅开发；原答复SHA="
        + hashlib.sha256(decision_raw).hexdigest(),
    )
    disclosure = Disclosure(**payload, receipt=receipt)
    numbers = []
    refs = reference_number_spans(source.raw_text)
    for match in NUMBER.finditer(source.raw_text):
        token = match.group()
        if match.span() in refs:
            kind = "reference"
        elif token in ("31", "2023", "2022"):
            # 本完整原段落仅有明确报表日期与税务年度；不把新金额默认当日期。
            kind = "date"
        else:
            raise ValueError("新数字未核验")
        numbers.append(
            TextNumber(
                source_sha256=source.raw_sha256, start=match.start(), end=match.end(), kind=kind
            )
        )
    data["disclosures"] = [disclosure.model_dump(mode="json")]
    data["text_numbers"] = [n.model_dump(mode="json") for n in numbers]
    data["policy"].update(
        qualification_hashes=[receipt.sha256, *[n.sha256 for n in numbers]],
        information_cutoff="2026-10-18",
        threshold_basis="仅已签收后继保留意见，其他政策未扩签",
    )
    data["resources"].update(
        max_original_bytes=1983073,
        max_text_bytes=len(source.raw_text.encode()),
        profile="lottery-fy2023-qualified-opinion",
    )
    value = DiligenceInputs.model_validate(data)
    verify_text_numbers(source, value)
    report = analyze_diligence(value)
    verify_diligence(report, value)
    r11 = [r for r in report.rules if r.code == "R11"]
    if len(r11) != 1 or r11[0].outcome.value != "triggered":
        raise ValueError("真实后继意见未产生预期R11观察")
    BASE.mkdir(exist_ok=True)
    outputs = {
        "inputs.json": value.model_dump(mode="json"),
        "disclosure.json": disclosure.model_dump(mode="json"),
        "report.json": report.model_dump(mode="json"),
        "implementation.json": versions,
        "summary.json": {
            "input_sha256": value.sha256,
            "r11_outcome": "triggered",
            "text_numbers": len(numbers),
            "references": len(refs),
            "new_gold": 0,
            "model_calls": 0,
            "old_image_case_changed": False,
        },
    }
    for name, content in outputs.items():
        raw = (json.dumps(content, ensure_ascii=False, indent=2) + "\n").encode()
        path = BASE / name
        if path.exists() and path.read_bytes() != raw:
            raise ValueError("不得覆盖冻结准入输入")
        path.write_bytes(raw)
    (BASE / "report.md").write_text(render_diligence(report).markdown, encoding="utf-8")
    print(json.dumps(outputs["summary.json"]))


if __name__ == "__main__":
    main()
