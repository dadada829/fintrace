"""独立下载、核对并冻结 P2 核心报告成员；不运行生产抽取，不生成事实审批。"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from datetime import UTC, datetime
from io import TextIOWrapper
from pathlib import Path
from typing import cast
from urllib.parse import urlparse

import httpx
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
from scripts.p1_candidate_fingerprint import fingerprint
from scripts.p1_fetch_samples import UA
from scripts.p2_data_acceptance import html_identity
from scripts.p2_gold_contract import GoldDocument, timestamp


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: object) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as output:
        output.write(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def local_path(root: Path, name: str) -> Path:
    result = (root / name).resolve()
    if not result.is_relative_to(root.resolve()):
        raise ValueError("原文路径越出仓库")
    return result


def validate_members(selection: dict, inventory: dict, consumed: dict) -> None:
    rows = selection["documents"]
    if Counter(d["market"] for d in rows) != {"SEC": 10, "A_SHARE": 10}:
        raise ValueError("须固定 SEC/A股各10份年报")
    if len({(d["market"], d["entity_key"], d["report_year"]) for d in rows}) != len(rows):
        raise ValueError("同一原报告重复")
    if len({d["document_id"] for d in rows}) != len(rows):
        raise ValueError("文档 ID 重复")
    if len({d["industry"] for d in rows}) < 3 or len({d["report_year"] for d in rows}) < 2:
        raise ValueError("行业或报告期覆盖不足")
    holdouts = [d for d in rows if d["split"] == "holdout"]
    if len(holdouts) * 5 < len(rows) or {d["market"] for d in holdouts} != {"SEC", "A_SHARE"}:
        raise ValueError("未见保留集不足20%或未覆盖两个市场")
    known = {
        (d["market"], d["entity_key"].removeprefix("sh").removeprefix("sz"))
        for d in inventory["records"]
    }
    consumed_hashes = {d["first_result"]["sha256"] for d in consumed["documents"].values()}
    for row in rows:
        if row["split"] not in {"development", "holdout"}:
            raise ValueError("非法集合")
        if row["split"] == "holdout":
            key = (row["market"], row["entity_key"].removeprefix("sh").removeprefix("sz"))
            if row["previously_consumed"] or row["archive_path"] or key in known:
                raise ValueError("已使用主体/原文不能追认为新保留集")
        elif not row["previously_consumed"] or not row["consumption_evidence"]:
            raise ValueError("旧报告必须保留消费历史")
        if row["archive_sha256"] in consumed_hashes and row["split"] == "holdout":
            raise ValueError("消费 hash 出现在保留集")


def verify_selection(selection: dict, root: Path) -> None:
    if selection["schema_version"] != "p2-core-selection-v1":
        raise ValueError("未知成员选择版本")
    if timestamp(selection["frozen_at"]) > datetime.now(UTC):
        raise ValueError("成员选择冻结时间在未来")
    for name in ("prior_inventory", "prior_consumption"):
        artifact = selection[name]
        if digest(local_path(root, artifact["path"])) != artifact["sha256"]:
            raise ValueError("既有归档/消费证据 hash 已变化")
    for name, expected in selection["archive_before_download"].items():
        if digest(local_path(root, name)) != expected:
            raise ValueError("下载前原文基线已变化")
    inventory = json.loads(local_path(root, selection["prior_inventory"]["path"]).read_bytes())
    consumed = json.loads(local_path(root, selection["prior_consumption"]["path"]).read_bytes())
    validate_members(selection, inventory, consumed)


def roster_counts(documents: list[dict]) -> dict:
    return {
        "documents": len(documents),
        "markets": dict(Counter(d["market"] for d in documents)),
        "holdout": sum(d["split"] == "holdout" for d in documents),
        "industries": len({d["industry"] for d in documents}),
        "report_years": sorted({d["report_year"] for d in documents}),
    }


def validate_binding(roster: dict, selection: dict) -> list[GoldDocument]:
    if (
        roster["status"] != "documents_frozen_labels_pending"
        or roster["production_sha256"] != selection["production_sha256"]
    ):
        raise ValueError("冻结状态或准备时生产指纹非法")
    if roster["counts"] != roster_counts(roster["documents"]):
        raise ValueError("汇总计数与完整成员不符")
    targets = {d["document_id"]: d for d in selection["documents"]}
    documents = [GoldDocument.model_validate(d) for d in roster["documents"]]
    if len(documents) != len(targets) or {d.document_id for d in documents} != set(targets):
        raise ValueError("冻结成员缺失、重复或发生替换")
    if len({d.artifact.sha256 for d in documents}) != len(documents):
        raise ValueError("原文 byte hash 重复")
    for document in documents:
        target = targets[document.document_id]
        for key in (
            "entity_key",
            "market",
            "industry",
            "report_year",
            "split",
            "previously_consumed",
            "source_kind",
        ):
            if getattr(document, key) != target[key]:
                raise ValueError("冻结文档身份/集合与选择不同")
        if document.artifact.source_url != target["source_url"]:
            raise ValueError("来源 URL 与选择不同")
        if target["archive_sha256"] and document.artifact.sha256 != target["archive_sha256"]:
            raise ValueError("旧原文 byte hash 与选择不同")
        if (
            document.split == "holdout"
            and document.artifact.sha256 in selection["archive_before_download"].values()
        ):
            raise ValueError("旧原文被重标为未见保留集")
    return documents


def verify_original(path: Path, target: dict) -> dict:
    url = urlparse(target["source_url"])
    if url.scheme != "https":
        raise ValueError("原文来源须为 HTTPS")
    if target["market"] == "SEC":
        if url.hostname != "www.sec.gov":
            raise ValueError("SEC 原文来源不是官方归档")
        identity = html_identity(path.read_bytes())
        cik = re.search(r"/edgar/data/(\d+)/", url.path)
        if cik is None or str(int(cik[1])) != target["entity_key"]:
            raise ValueError("来源 URL CIK 与目标主体不同")
        if (
            identity["entity_key"] != target["entity_key"]
            or identity["report_end"] != target["report_end"]
            or identity["report_type"] != "10-K"
        ):
            raise ValueError("原文 DEI 与目标主体/期间/年报类型不同")
        return identity
    if url.hostname != "static.cninfo.com.cn":
        raise ValueError("A股原文来源不是巨潮正式公告")
    raw = path.read_bytes()
    if b"%PDF-" not in raw[:1024] or b"%%EOF" not in raw[-1024:]:
        raise ValueError("下载内容不是完整 PDF")
    with pymupdf.open(path) as pdf:
        if pdf.needs_pass or pdf.is_repaired or not len(pdf):
            raise ValueError("PDF 需要密码/修复或没有页面")
        opening = "".join(p.get_text() for p in pdf.pages(0, min(12, len(pdf))))
        compact = re.sub(r"\s+", "", opening)
        stock = target["entity_key"][-6:]
        if (
            target["company"] not in compact
            or stock not in compact
            or re.search(rf"{target['report_year']}年(?:年度报告|度报告)", compact) is None
        ):
            raise ValueError("PDF 前页不能核对证券代码、主体和年报年度")
        if target["report_end"] != f"{target['report_year']}-12-31":
            raise ValueError("A股年报期间与年度不同")
        return {
            "entity_key": stock,
            "report_end": target["report_end"],
            "report_type": "annual",
            "pages": len(pdf),
            "opening_excerpt": opening[:1800],
        }


def prepare(selection_path: Path, out: Path) -> dict:
    selection = json.loads(selection_path.read_bytes())
    verify_selection(selection, ROOT)
    out = out.resolve()
    if not out.is_relative_to(ROOT / "backend/var"):
        raise ValueError("新原文下载目录须在仓库 backend/var 下")
    out.mkdir(parents=True, exist_ok=False)
    started = datetime.now(UTC).isoformat()
    documents, proof, errors = [], {}, []
    pilot = json.loads((ROOT / "backend/tests/fixtures/p2/p2-data-pilot-v2.json").read_bytes())
    refs = {d["artifact"]["sha256"]: d["references"] for d in pilot["documents"]}
    with httpx.Client(timeout=120, headers={"User-Agent": UA}, follow_redirects=False) as client:
        for target in selection["documents"]:
            key = target["document_id"]
            try:
                if target["archive_path"]:
                    path = local_path(ROOT, target["archive_path"])
                    if digest(path) != target["archive_sha256"]:
                        raise ValueError("旧原文 hash 与选择基线不同")
                    downloaded_at = None
                else:
                    suffix = ".htm" if target["market"] == "SEC" else ".pdf"
                    path = out / (key + suffix)
                    response = client.get(target["source_url"])
                    response.raise_for_status()
                    with path.open("xb") as original:
                        original.write(response.content)
                    downloaded_at = datetime.now(UTC).isoformat()
                identity = verify_original(path, target)
                file_sha = digest(path)
                if (
                    target["split"] == "holdout"
                    and file_sha in selection["archive_before_download"].values()
                ):
                    raise ValueError("新下载字节与已有原文重复，不能算未见报告")
                document = GoldDocument.model_validate(
                    {
                        **{
                            k: target[k]
                            for k in (
                                "document_id",
                                "entity_key",
                                "market",
                                "industry",
                                "report_year",
                                "split",
                                "previously_consumed",
                                "source_kind",
                            )
                        },
                        "report_type": "annual",
                        "references": refs.get(file_sha, []),
                        "artifact": {
                            "path": path.relative_to(ROOT).as_posix(),
                            "sha256": file_sha,
                            "source_url": target["source_url"],
                        },
                    }
                )
                document.artifact.read(ROOT)
                documents.append(document.model_dump())
                proof[key] = {
                    "identity": identity,
                    "company": target["company"],
                    "downloaded_at": downloaded_at,
                    "bytes": path.stat().st_size,
                    "consumption_evidence": target["consumption_evidence"],
                }
                print(key, target["split"], file_sha, "原文身份通过")
            except (ValueError, OSError, RuntimeError, httpx.HTTPError) as exc:
                errors.append({"document_id": key, "reason": f"{type(exc).__name__}: {exc}"})
                print(key, "失败", errors[-1]["reason"])
    verify_selection(selection, ROOT)
    if fingerprint() != selection["production_sha256"]:
        errors.append({"document_id": "candidate", "reason": "冻结过程中生产代码指纹发生变化"})
    result = {
        "schema_version": "p2-core-roster-v1",
        "dataset_id": "p2-gold-v1",
        "status": "failed" if errors else "documents_frozen_labels_pending",
        "frozen_at": datetime.now(UTC).isoformat(),
        "started_at": started,
        "selection": {
            "path": selection_path.relative_to(ROOT).as_posix(),
            "sha256": digest(selection_path),
        },
        "git_head": subprocess.check_output(
            [shutil.which("git") or "git", "rev-parse", "HEAD"], cwd=ROOT
        )
        .decode()
        .strip(),
        "production_sha256": fingerprint(),
        "preparer_sha256": digest(Path(__file__)),
        "documents": documents,
        "provenance": proof,
        "errors": errors,
        "counts": roster_counts(documents),
    }
    write_json(out / "roster.json", result)
    return result


def verify_roster(path: Path, root: Path = ROOT) -> dict:
    roster = cast(dict, json.loads(path.read_bytes()))
    if roster["schema_version"] != "p2-core-roster-v1" or roster["errors"]:
        raise ValueError("报告冻结未成功或版本不支持")
    selected = roster["selection"]
    selection_path = local_path(root, selected["path"])
    if digest(selection_path) != selected["sha256"]:
        raise ValueError("成员选择字节已变化")
    selection = json.loads(selection_path.read_bytes())
    verify_selection(selection, root)
    if not (
        timestamp(selection["frozen_at"])
        <= timestamp(roster["started_at"])
        <= timestamp(roster["frozen_at"])
        <= datetime.now(UTC)
    ):
        raise ValueError("成员选择/原文下载/冻结时间顺序非法")
    targets = {d["document_id"]: d for d in selection["documents"]}
    documents = validate_binding(roster, selection)
    for document in documents:
        target = targets[document.document_id]
        document.artifact.read(root)
        for ref in document.references:
            ref.read(root)
        identity = verify_original(local_path(root, document.artifact.path), target)
        if identity != roster["provenance"][document.document_id]["identity"]:
            raise ValueError("原文身份与冻结证明不同")
        if document.split == "holdout":
            if document.artifact.sha256 in selection["archive_before_download"].values():
                raise ValueError("旧原文被重标为未见保留集")
            download_time = roster["provenance"][document.document_id]["downloaded_at"]
            if not (
                timestamp(selection["frozen_at"])
                <= timestamp(download_time)
                <= timestamp(roster["frozen_at"])
                <= datetime.now(UTC)
            ):
                raise ValueError("新原文下载/冻结时间顺序非法")
    return roster


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_mutually_exclusive_group(required=True)
    commands.add_argument("--selection", type=Path)
    commands.add_argument("--check-roster", type=Path)
    parser.add_argument("--out-dir", type=Path)
    args = parser.parse_args()
    if args.check_roster:
        result = verify_roster(args.check_roster)
    else:
        if not args.out_dir:
            parser.error("准备原文需要 --out-dir <新目录>")
        result = prepare(args.selection.resolve(), args.out_dir)
    print(json.dumps({k: result[k] for k in ("status", "counts", "errors")}, ensure_ascii=False))
    print("本次核对脚本 SHA256", digest(Path(__file__)))
    print("仅冻结报告成员；事实标签、人工审批和官方对照仍待完成。")
    return int(bool(result["errors"]))


if __name__ == "__main__":
    cast(TextIOWrapper, sys.stdout).reconfigure(encoding="utf-8")
    raise SystemExit(main())
