"""汇总独立原文标签、固定核心成员，输出绑定字节摘要的完整人工候审包。"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from io import TextIOWrapper
from pathlib import Path
from typing import cast

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
from scripts.p2_gold_contract import Approval, GoldFact, GoldManifest, load_manifest
from scripts.p2_prepare_core_data import digest, verify_roster, write_json


def official_audit(sec: dict) -> list[dict]:
    documents = {d["document_id"]: d for d in sec["documents"]}
    payloads = {
        k: json.loads((ROOT / d["references"][0]["path"]).read_bytes(), parse_float=Decimal)
        for k, d in documents.items()
    }
    proofs: dict[str, list[dict]] = {}
    for proof in sec["original_proofs"]:
        proofs.setdefault(proof["case_id"], []).append(proof)
    result = []
    for fact in sec["facts"]:
        doc = documents[fact["document_id"]]
        observed = set()
        unit = "USD/shares" if fact["unit"] == "per_share" else "USD"
        for proof in proofs[fact["case_id"]]:
            namespace, concept = proof["concept"].split(":")
            units = (
                payloads[fact["document_id"]]
                .get("facts", {})
                .get(namespace, {})
                .get(concept, {})
                .get("units", {})
            )
            for row in units.get(unit, []):
                if (
                    row.get("accn") == doc["references"][0]["accession"]
                    and row.get("start") == fact["period_start"]
                    and row["end"] == fact["period_end"]
                ):
                    observed.add(Decimal(str(row["val"])))
        expected = Decimal(fact["value"]) * fact["scale"]
        status = "absent" if not observed else "match" if observed == {expected} else "mismatch"
        result.append(
            {
                "case_id": fact["case_id"],
                "status": status,
                "expected_normalized": str(expected),
                "official_values": sorted(map(str, observed)),
                "reference": doc["references"][0],
            }
        )
    return result


def preserve_labels(facts: list[dict], documents: list[dict], baseline: GoldManifest) -> list[dict]:
    """沿用获批旧报告标签；新标注只能重现真值，不能静默修订身份、值或来源。"""
    selected = {d["document_id"]: d for d in documents}
    retained = {d.document_id for d in baseline.documents if d.document_id in selected}
    for document in baseline.documents:
        if document.document_id not in retained:
            continue
        if document.model_dump() != selected[document.document_id]:
            raise ValueError("获批旧报告的冻结身份、原文或参考缓存发生变化")
    expected = {f.identity: f.model_dump() for f in baseline.facts if f.document_id in retained}
    remaining = set(expected)
    result = []
    for fact in facts:
        if fact["document_id"] not in retained:
            result.append(fact)
            continue
        identity = GoldFact.model_validate(fact).identity
        previous = expected.get(identity)
        if previous is None or identity not in remaining:
            raise ValueError("获批旧报告事实新增、重复或完整身份改变")
        if any(fact[k] != previous[k] for k in previous if k != "case_id"):
            raise ValueError("获批旧事实的真值、来源或标注依据改变，须重新人工修订")
        # 标注器按指标生成 ID；人工修订过指标的原格保留已获批的稳定 case_id。
        result.append({**fact, "case_id": previous["case_id"]})
        remaining.remove(identity)
    if remaining:
        raise ValueError("获批旧报告事实缺失")
    return result


def proof_bindings(manifest: GoldManifest, sec: dict, pdf: dict) -> list[dict]:
    """按原格唯一绑定证明；人工沿用的 case_id 与原标注 ID 都保留。"""
    generated = {f["document_id"] for f in [*sec["facts"], *pdf["facts"]]}
    coordinates: dict[tuple[str, str], str] = {}
    for fact in manifest.facts:
        if fact.document_id not in generated:
            continue
        for source in fact.sources:
            key = fact.document_id, json.dumps(source.model_dump(), sort_keys=True)
            if key in coordinates and coordinates[key] != fact.case_id:
                raise ValueError("独立原格证明不能唯一绑定一个事实")
            coordinates[key] = fact.case_id
    remaining = set(coordinates)
    bindings = []
    for market, labels in (("SEC", sec), ("A_SHARE", pdf)):
        documents = {f["document_id"] for f in labels["facts"]}
        for index, proof in enumerate(labels["original_proofs"]):
            members = [d for d in documents if proof["case_id"].startswith(d + "-")]
            if len(members) != 1:
                raise ValueError("独立原格证明缺少唯一报告身份")
            key = members[0], json.dumps(proof["source"], sort_keys=True)
            case_id = coordinates.get(key)
            if case_id is None:
                raise ValueError("独立原格证明指向未标注原格")
            bindings.append(
                {
                    "case_id": case_id,
                    "annotation_case_id": proof["case_id"],
                    "market": market,
                    "proof_index": index,
                    "source": proof["source"],
                }
            )
            remaining.discard(key)
    if remaining:
        raise ValueError("独立标签来源缺少原格证明")
    return bindings


def build(
    roster: dict,
    sec: dict,
    pdf: dict,
    old: dict,
    *,
    baseline: GoldManifest | None = None,
    frozen_at: str | None = None,
) -> GoldManifest:
    if sec["roster_sha256"] != pdf["roster_sha256"]:
        raise ValueError("两市场标注不属于同一冻结原文成员")
    official_docs = {d["document_id"]: d for d in sec["documents"]}
    documents = [official_docs.get(d["document_id"], d) for d in roster["documents"]]
    by_hash = {d["artifact"]["sha256"]: d for d in roster["documents"]}
    old_docs = {d["document_id"]: d for d in old["documents"]}
    preserved = []
    for fact in old["facts"]:
        original = old_docs[fact["document_id"]]
        selected = by_hash.get(original["artifact"]["sha256"])
        if selected is None:
            raise ValueError("已有候审事实的原报告不在冻结成员中")
        if original["market"] == "A_SHARE":
            preserved.append({**fact, "document_id": selected["document_id"]})
        else:
            same = [
                f
                for f in sec["facts"]
                if all(
                    f[k] == fact[k]
                    for k in (
                        "document_id",
                        "metric_code",
                        "scope",
                        "period_type",
                        "period_start",
                        "period_end",
                        "unit",
                        "scale",
                        "currency",
                        "value",
                    )
                )
            ]
            if len(same) != 1:
                raise ValueError("既有 SEC 原格标签与新独立标注不同或缺失")
    facts = [*sec["facts"], *preserved, *pdf["facts"]]
    if baseline is not None:
        facts = preserve_labels(facts, documents, baseline)
    manifest = GoldManifest.model_validate(
        {
            "schema_version": "p2-gold-v1",
            "dataset_id": "p2-gold-v1",
            "purpose": "core",
            "frozen_at": frozen_at or datetime.now(UTC).isoformat(),
            "documents": documents,
            "facts": facts,
        }
    )
    selected = {d["document_id"]: d for d in roster["documents"]}
    for doc in manifest.documents:
        original = selected[doc.document_id]
        for field in (
            "entity_key",
            "market",
            "industry",
            "report_year",
            "report_type",
            "split",
            "previously_consumed",
            "source_kind",
            "artifact",
        ):
            if doc.model_dump()[field] != original[field]:
                raise ValueError("核心事实包更换了冻结成员身份或集合")
    return manifest


def human_review(
    path: Path, manifest: GoldManifest, manifest_path: Path, inputs: dict, audit: list
) -> None:
    official = {r["case_id"]: r for r in audit}
    lines = [
        "# P2 完整核心事实候审清单",
        "",
        "状态：待真实人工确认。此文件不创建审批。",
        "",
        f"完整 manifest SHA256：`{digest(manifest_path)}`。",
        "",
        f"事实冻结时间：`{manifest.frozen_at}`。",
        "",
        "审核人需对原报告逐条检查主体/口径、期间、原格数字、单位倍率、币种及所有来源，",
        "确认后由单独审批文件绑定整个 manifest 的字节摘要。这里的工具核对不等于人工事实确认。",
        "",
        "## 报告与来源",
        "",
        "| 原报告 | 市场/集合 | 主体 | 行业/年度 | 原文 SHA256 | 官方原文 |",
        "|---|---|---|---|---|---|",
    ]
    for doc in manifest.documents:
        lines.append(
            f"| {doc.document_id} | {doc.market}/{doc.split} | {doc.entity_key} | "
            f"{doc.industry}/{doc.report_year} | `{doc.artifact.sha256}` | "
            f"[原文]({doc.artifact.source_url}) |"
        )
    lines += [
        "",
        "## 输入与核对证明",
        "",
        "```json",
        json.dumps(inputs, ensure_ascii=False, indent=2),
        "```",
        "",
        "## 逐项事实",
        "",
        "金额使用原格值，实际金额为原格值 × 倍率；每股值不乘金额倍率。",
        "",
        "| Case | 原报告/主体 | 指标 | 口径 | 期间类型/起点/终点 | 原格值 | "
        "单位/倍率/币种 | 所有来源表/行/列/页/框 | 独立官方原始行核对 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    docs = {d.document_id: d for d in manifest.documents}
    for fact in manifest.facts:
        sources = "; ".join(
            f"{s.table_ordinal}/{s.row}/{s.col}/{s.page or '-'}" + (f"/{s.bbox}" if s.bbox else "")
            for s in fact.sources
        )
        lines.append(
            f"| {fact.case_id} | {fact.document_id}/{docs[fact.document_id].entity_key} | "
            f"{fact.metric_code} | {fact.scope} | "
            f"{fact.period_type}/{fact.period_start or '-'}/{fact.period_end} | {fact.value} | "
            f"{fact.unit}/{fact.scale}/{fact.currency} | {sources} | "
            f"{official.get(fact.case_id, {}).get('status', '不计官方分母')} |"
        )
    lines += [
        "",
        "## 核对范围与待办",
        "",
        "- SEC 官方列为按原始内联概念、accession、精确起止日期、币种及原格倍率独立核对；"
        "生产官方适配器和统一业务评测尚未运行。",
        "- A股旧标签保留前轮原页证明；新增标签保留物理页、行名、年度头、原词中心、原生框"
        "和单位声明。新浪数据不计官方分母。",
        "- 季度重述/采用前比较表另列诊断，不进入年度主表标签；Amazon费用符号差异、原页空金额行"
        "另列候审诊断，未伪造数值。",
        "- 新保留集仍未运行生产解析或事实抽取。人工事实确认完成后，才能进行首次正式核心验收"
        "并记录消费。",
        "- 复跑时必须逐字核对 manifest、原文与参考缓存 hash；改变任何事实、可用性或来源"
        "都会使人工审批失效。",
    ]
    with path.open("x", encoding="utf-8", newline="\n") as output:
        output.write("\n".join(lines) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--sec-labels", type=Path, required=True)
    parser.add_argument("--pdf-labels", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--baseline-manifest", type=Path)
    parser.add_argument("--baseline-approval", type=Path)
    parser.add_argument("--frozen-at", help="仅重建冻结快照时指定原冻结时间")
    args = parser.parse_args()
    if bool(args.baseline_manifest) != bool(args.baseline_approval):
        parser.error("沿用旧标签必须同时提供 baseline manifest 与真实审批")
    args.roster = args.roster.resolve()
    args.sec_labels = args.sec_labels.resolve()
    args.pdf_labels = args.pdf_labels.resolve()
    roster = verify_roster(args.roster)
    if digest(args.roster) != json.loads(args.sec_labels.read_bytes())["roster_sha256"]:
        raise ValueError("标注输入与冻结成员 byte hash 不同")
    paths = [
        args.roster,
        args.sec_labels,
        args.pdf_labels,
        ROOT / "backend/tests/fixtures/p2/p2-data-pilot-v2.json",
        ROOT / "docs/reviews/p2-data-labels-v1/audit.json",
    ]
    baseline = None
    if args.baseline_manifest:
        baseline, baseline_hash = load_manifest(args.baseline_manifest)
        Approval.model_validate_json(args.baseline_approval.read_bytes()).verify(
            baseline_hash,
            frozen_at=baseline.frozen_at,
            started_at=datetime.now(UTC).isoformat(),
        )
        paths.extend([args.baseline_manifest.resolve(), args.baseline_approval.resolve()])
    inputs = {p.relative_to(ROOT).as_posix(): digest(p) for p in paths}
    sec = json.loads(args.sec_labels.read_bytes())
    pdf = json.loads(args.pdf_labels.read_bytes())
    old = json.loads(paths[3].read_bytes())
    manifest = build(roster, sec, pdf, old, baseline=baseline, frozen_at=args.frozen_at)
    manifest.verify_artifacts(ROOT)
    bindings = proof_bindings(manifest, sec, pdf)
    args.out_dir.mkdir(parents=True, exist_ok=False)
    target = args.out_dir / "manifest.json"
    with target.open("x", encoding="utf-8", newline="\n") as output:
        output.write(manifest.model_dump_json(indent=2) + "\n")
    audit = official_audit(sec)
    result = {
        "schema_version": "p2-core-label-review-v1",
        "status": "pending_human_review",
        "manifest_sha256": digest(target),
        "inputs": inputs,
        "official_original_audit": audit,
        "annotation_source_bindings": bindings,
        "annotation_diagnostics": {
            "SEC": sec["diagnostics"],
            "A_SHARE": pdf["diagnostics"],
        },
        "counts": {
            "documents": len(manifest.documents),
            "facts": len(manifest.facts),
            "per_document": dict(Counter(f.document_id for f in manifest.facts)),
            "per_market": dict(
                Counter(
                    next(d.market for d in manifest.documents if d.document_id == f.document_id)
                    for f in manifest.facts
                )
            ),
            "official_original_audit": dict(Counter(r["status"] for r in audit)),
        },
        "readiness": manifest.readiness(approved=False),
    }
    write_json(args.out_dir / "audit.json", result)
    write_json(args.out_dir / "proof-bindings.json", bindings)
    snapshots = []
    for name, path in (
        ("roster.json", args.roster),
        ("sec-labels.json", args.sec_labels),
        ("pdf-labels.json", args.pdf_labels),
    ):
        data = path.read_bytes()
        if digest(path) != inputs[path.relative_to(ROOT).as_posix()]:
            raise ValueError("构建期间独立标注输入字节改变")
        with (args.out_dir / name).open("xb") as output:
            output.write(data)
        snapshots.append({"file": name, "sha256": digest(path), "bytes": len(data)})
    write_json(
        args.out_dir / "evidence.json",
        {
            "schema_version": "p2-annotation-evidence-v1",
            "manifest_sha256": digest(target),
            "inputs": inputs,
            "snapshots": snapshots,
        },
    )
    human_review(args.out_dir / "human-review.md", manifest, target, inputs, audit)
    print(
        json.dumps(
            {k: result[k] for k in ("status", "manifest_sha256", "counts", "readiness")},
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    cast(TextIOWrapper, sys.stdout).reconfigure(encoding="utf-8")
    raise SystemExit(main())
