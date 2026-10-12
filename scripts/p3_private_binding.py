"""负责人侧私有正例绑定：40 条正例逐条对真实语料（复用公开侧匹配核心）。

工程侧只提供本锁定工具；gold、语料与收据都在 VM 负责人环境内。
stdout 与收据只含计数、ID 与哈希，不含问句、答案或正文。
公开侧对应物：scripts/p3_public_binding.py——匹配核心（LiveSources/bind_case）
原样复用，避免两套逻辑漂移；唯一差异是原件读取器（公开版 verified_bytes
按设计拒绝 holdout 文档，这里替换为等价的私有哈希校验读取器）。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

import psycopg
from psycopg.rows import dict_row

import scripts.p3_public_binding as public_binding
from scripts.p3_evidence_match import SourceCatalog
from scripts.p3_gold_contract import (
    AccessManifest,
    GoldManifest,
    content_sha256,
)
from scripts.p3_private_ingest import (
    database_url,
    load_inventory,
    load_workspace,
    snapshot,
    sync_dsn,
)
from scripts.p3_split_gold import write_new

CATALOG_NAME = "sources.json"
GOLD_NAME = "gold.json"


class PrivateBindingError(ValueError):
    """固定安全错误码；CLI 只回显码，不回显凭证或私有内容。"""

    def __init__(self, code: str):
        if code not in {
            "private_binding_gold_invalid",
            "private_binding_catalog_invalid",
            "private_binding_source_file_missing",
            "private_binding_source_bytes_drift",
            "private_binding_inventory_unclaimed",
            "private_binding_catalog_documents_drift",
            "corpus_changed_during_private_binding",
            "private_output_exists_never_overwrite",
        }:
            raise ValueError("invalid_private_binding_error_code")
        self.code = code
        super().__init__(code)


def private_verified_bytes(source: Any) -> bytes:
    """私有原件读取：只做字节哈希校验，不做 split/exposure 判定。

    替换 public_binding.verified_bytes——后者按设计拒绝 holdout 文档
    （split 必须是 train/dev），而本工具的输入整个就是 holdout。holdout
    范围由调用方（gold 文档校验 + 库内 file_hash 解析）保证。
    """
    raw = source.path.read_bytes()
    if content_sha256(raw) != source.document.source_sha256:
        raise PrivateBindingError("private_binding_source_bytes_drift")
    return raw


def load_gold(path: Path) -> GoldManifest:
    try:
        gold = GoldManifest.model_validate_json(path.read_bytes())
    except ValueError as exc:
        raise PrivateBindingError("private_binding_gold_invalid") from exc
    if not gold.documents or any(
        d.split != "holdout" or d.exposure != "unseen" for d in gold.documents
    ):
        raise PrivateBindingError("private_binding_gold_invalid")
    return gold


def build_file_map(
    gold: GoldManifest, inventory: dict[str, str], input_dir: Path, extra: dict[str, Path]
) -> dict[str, Path]:
    """document_id -> 原件路径；清单文件必须被认领，附件选段走私有补充目录。"""
    paths: dict[str, Path] = {}
    claimed: set[str] = set()
    for document in gold.documents:
        digest = document.source_sha256
        if digest in inventory:
            path = input_dir / inventory[digest]
        elif digest in extra:
            path = extra[digest]
        else:
            raise PrivateBindingError("private_binding_source_file_missing")
        if not path.is_file() or path.is_symlink():
            raise PrivateBindingError("private_binding_source_file_missing")
        paths[document.document_id] = path
        claimed.add(digest)
    if set(inventory) - claimed:
        raise PrivateBindingError("private_binding_inventory_unclaimed")
    return paths


def bind(
    output: Path,
    gold_path: Path,
    workspace: Path,
    inventory_path: Path,
    input_dir: Path,
    private_root: Path,
) -> dict[str, Any]:
    gold_bytes = gold_path.read_bytes()
    gold = load_gold(gold_path)
    try:
        catalog = SourceCatalog.model_validate_json((workspace / CATALOG_NAME).read_bytes())
    except ValueError as exc:
        raise PrivateBindingError("private_binding_catalog_invalid") from exc
    if {d.document_id for d in catalog.documents} != {d.document_id for d in gold.documents}:
        raise PrivateBindingError("private_binding_catalog_documents_drift")
    inventory = load_inventory(inventory_path)
    _, extra = load_workspace(workspace / "workspace.json", private_root)
    file_map = build_file_map(gold, inventory, input_dir, extra)
    sources = [
        SimpleNamespace(document=document, path=file_map[document.document_id])
        for document in gold.documents
    ]
    for source in sources:  # 所有原件先校验，任何漂移在写库前失败。
        private_verified_bytes(source)
    dsn = database_url()
    before = snapshot(dsn)
    # 公开侧匹配核心原样复用；仅替换原件读取器（见 private_verified_bytes）。
    public_binding.verified_bytes = private_verified_bytes
    records: list[dict[str, Any]] = []
    bound_cases: list[Any] = []
    with psycopg.connect(sync_dsn(dsn), connect_timeout=10, row_factory=dict_row) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        live = public_binding.LiveSources(conn, catalog)
        live.load()
        live.load_original_contexts(sources)
        for case in gold.cases:
            bound, record = public_binding.bind_case(case, live, before["corpus_sha256"])
            bound_cases.append(bound)
            records.append(record)
    after = snapshot(dsn)
    if before["corpus_sha256"] != after["corpus_sha256"]:
        raise PrivateBindingError("corpus_changed_during_private_binding")
    bound_gold = GoldManifest.model_validate(
        {**gold.model_dump(mode="json"), "cases": [c.model_dump(mode="json") for c in bound_cases]}
    )
    write_new(output / GOLD_NAME, bound_gold.model_dump(mode="json"))
    write_new(
        output / "gold.access.json",
        AccessManifest(
            schema_version="p3-gold-access-v1",
            artifact_sha256=content_sha256((output / GOLD_NAME).read_bytes()),
            visibility="sealed_holdout",
            prepared_by="project_owner",
        ).model_dump(mode="json"),
    )
    write_new(output / CATALOG_NAME, catalog.model_dump(mode="json"))
    write_new(output / "corpus.json", after)
    write_new(output / "case-bindings.json", records)
    write_new(output / "unit-bindings.json", {"matched": live.units, "missing": live.missing})
    result = {
        "status": "private_binding_complete"
        if all(r["bound"] for r in records)
        else "private_binding_incomplete",
        "questions": len(records),
        "questions_bound": sum(r["bound"] for r in records),
        "original_units": len(catalog.units),
        "live_units_matched": len(live.units),
        "errors": {r["gold_id"]: r["errors"] for r in records if not r["bound"]},
        "corpus_sha256": after["corpus_sha256"],
        "approved_gold_sha256": content_sha256(gold_bytes),
        "bound_gold_sha256": content_sha256((output / GOLD_NAME).read_bytes()),
        "engineering_read": False,
        "formal_acceptance": False,
    }
    write_new(output / "binding.json", result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--private-root", type=Path, default=Path("/holdout"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.output.exists():
            raise PrivateBindingError("private_output_exists_never_overwrite")
        args.output.mkdir(parents=True)
        result = bind(
            args.output, args.gold, args.workspace, args.inventory, args.input, args.private_root
        )
    except Exception as exc:  # noqa: BLE001 — 不回显数据库凭证或私有内容。
        print(
            json.dumps(
                {
                    "status": "private_binding_failed",
                    "error_type": type(exc).__name__,
                    "error_code": exc.code
                    if isinstance(exc, PrivateBindingError)
                    else "unclassified",
                    "engineering_read": False,
                    "formal_acceptance": False,
                }
            )
        )
        return 1
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
