"""独立原页证明约束的核心标签修订；保留原包、固定分母并重新等待人工确认。"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
from app.facts.metric_dict import by_code
from scripts.p2_build_core_gold import human_review
from scripts.p2_gold_contract import GoldManifest, load_manifest, timestamp
from scripts.p2_prepare_core_data import digest, write_json
from scripts.p2_validate_legacy_labels import cell_text, compact, number

PARENT_SHA256 = "fff09536d195b1b9145bea32acf5cb92f72c0a359a86dfa6ac0c2ccd500f847b"
CASE_IDS = {
    "ashare-600031-2024-total_revenue-2024",
    "ashare-600031-2024-total_revenue-2023",
}


def revise(
    parent: GoldManifest, parent_hash: str, corrections: dict[str, Any], frozen_at: str
) -> GoldManifest:
    if parent_hash != PARENT_SHA256 or corrections["parent_manifest_sha256"] != parent_hash:
        raise ValueError("标签修订必须绑定原候审包的字节摘要")
    if corrections["schema_version"] != "p2-core-label-corrections-v2":
        raise ValueError("修订证明版本不支持")
    entries = corrections["corrections"]
    if len(entries) != 2 or {c["case_id"] for c in entries} != CASE_IDS:
        raise ValueError("只能更正两条已经独立核实的营业总收入身份")
    if timestamp(frozen_at) <= timestamp(parent.frozen_at):
        raise ValueError("修订冻结时间必须晚于原版")
    facts = {f.case_id: f for f in parent.facts}
    documents = {d.document_id: d for d in parent.documents}
    new_code = by_code("total_operating_revenue")
    if new_code is None or new_code.name_cn != "营业总收入":
        raise ValueError("现有指标词典的营业总收入身份改变")
    for change in entries:
        fact = facts[change["case_id"]]
        document = documents[fact.document_id]
        if (
            change["from_metric_code"] != "total_revenue"
            or change["to_metric_code"] != "total_operating_revenue"
            or fact.metric_code != change["from_metric_code"]
            or document.split != "development"
            or not document.previously_consumed
            or document.artifact.sha256 != change["source_artifact_sha256"]
            or fact.document_id != change["document_id"]
            or len(fact.sources) != 1
            or fact.sources[0].model_dump() != change["source"]
            or Decimal(str(fact.value)) != number(change["original_raw_amount"])
            or compact(change["original_label"]["text"]) != new_code.name_cn
            or new_code.period_type.value != fact.period_type
        ):
            raise ValueError("修订身份、原格或词典证据不一致")
    values = parent.model_dump()
    values["frozen_at"] = frozen_at
    for fact in values["facts"]:
        if fact["case_id"] in CASE_IDS:
            fact["metric_code"] = "total_operating_revenue"
    return GoldManifest.model_validate(values)


def verify_original(
    parent: GoldManifest, corrections: dict[str, Any], root: Path = ROOT
) -> list[dict[str, Any]]:
    documents = {d.document_id: d for d in parent.documents}
    proofs = []
    for change in corrections["corrections"]:
        document = documents[change["document_id"]]
        original = document.artifact.read(root)
        source = change["source"]
        label = change["original_label"]
        with pymupdf.open(stream=original, filetype="pdf") as pdf:
            page = pdf[source["page"] - 1]
            words = page.get_text("words")
            raw_amount = cell_text(words, source["bbox"])
            box = pymupdf.Rect(label["bbox"])
            observed = [
                list(w)
                for w in words
                if box.contains(pymupdf.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2))
            ]
            raw_label = "".join(w[4] for w in observed)
            rows = []
            for native in page.find_tables(strategy="lines").tables:
                for row in native.rows:
                    if any(
                        cell is not None
                        and all(
                            abs(a - b) < 0.01 for a, b in zip(cell, source["bbox"], strict=True)
                        )
                        for cell in row.cells
                    ):
                        rows.append(list(row.cells[0]))
            if (
                rows != [label["bbox"]]
                or observed != label["words"]
                or raw_label != label["text"]
                or compact(raw_label) != "营业总收入"
                or raw_amount != change["original_raw_amount"]
            ):
                raise ValueError("原 PDF 行名与金额不是修订证明指定的同一原生行")
        proofs.append(
            {
                "case_id": change["case_id"],
                "source_artifact_sha256": document.artifact.sha256,
                "source": source,
                "original_label": label,
                "original_raw_amount": raw_amount,
                "metric_code": "total_operating_revenue",
                "status": "original_identity_verified",
            }
        )
    return proofs


def write_review(
    path: Path, manifest: GoldManifest, manifest_path: Path, inputs: dict, official: list
) -> None:
    human_review(path, manifest, manifest_path, inputs, official)
    text = path.read_text(encoding="utf-8")
    text = text.replace(
        "# P2 完整核心事实候审清单",
        "# P2 完整核心事实候审清单（修订 2）",
        1,
    ).replace(
        "生产官方适配器和统一业务评测尚未运行。",
        "完整核心验收尚未运行；既有开发成员已用于修复和开发验收。",
    )
    text += (
        "\n## 本版修订范围\n\n"
        "仅三一 2024/2023 两条原格“营业总收入”的 metric_code 更正为 "
        "`total_operating_revenue`；其金额、口径、期间、单位、币种、来源及 case_id "
        "均保留。case_id 中的旧指标词保留用于版本追溯。\n\n"
        "原版事实、原始失败评测与 20 报告/781 事实分母不改写，四份未消费保留报告 "
        "继续封存。旧版确认不能覆盖新 SHA256，仍需对本版完整清单人工确认。\n"
    )
    path.write_text(text, encoding="utf-8", newline="\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", type=Path, required=True)
    parser.add_argument("--corrections", type=Path, required=True)
    parser.add_argument("--parent-audit", type=Path, required=True)
    parser.add_argument("--manifest-out", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.manifest_out.exists() or args.out_dir.exists():
        raise ValueError("禁止覆盖已冻结标签或候审证明")
    parent, parent_hash = load_manifest(args.parent)
    corrections = json.loads(args.corrections.read_bytes())
    manifest = revise(parent, parent_hash, corrections, datetime.now(UTC).isoformat())
    proofs = verify_original(parent, corrections)
    manifest.verify_artifacts(ROOT)
    old_audit = json.loads(args.parent_audit.read_bytes())
    if old_audit["manifest_sha256"] != parent_hash:
        raise ValueError("原版官方证明绑定错误")
    inputs = {
        p.resolve().relative_to(ROOT).as_posix(): digest(p)
        for p in (args.parent, args.corrections, args.parent_audit)
    }
    args.out_dir.mkdir(parents=True, exist_ok=False)
    with args.manifest_out.open("x", encoding="utf-8", newline="\n") as output:
        output.write(manifest.model_dump_json(indent=2) + "\n")
    result = {
        "schema_version": "p2-core-label-review-v2",
        "status": "pending_human_review",
        "manifest_sha256": digest(args.manifest_out),
        "parent_manifest_sha256": parent_hash,
        "inputs": inputs,
        "corrections": proofs,
        "official_original_audit": old_audit["official_original_audit"],
        "counts": {
            "documents": len(manifest.documents),
            "facts": len(manifest.facts),
            "changed_metric_identities": len(proofs),
            "per_document": dict(Counter(f.document_id for f in manifest.facts)),
            "per_market": dict(
                Counter(
                    next(d.market for d in manifest.documents if d.document_id == f.document_id)
                    for f in manifest.facts
                )
            ),
            "official_original_audit": dict(
                Counter(r["status"] for r in old_audit["official_original_audit"])
            ),
        },
        "readiness": manifest.readiness(approved=False),
    }
    write_json(args.out_dir / "audit.json", result)
    write_review(
        args.out_dir / "human-review.md",
        manifest,
        args.manifest_out,
        inputs,
        old_audit["official_original_audit"],
    )
    print(
        json.dumps(
            {k: result[k] for k in ("status", "manifest_sha256", "counts", "readiness")},
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
