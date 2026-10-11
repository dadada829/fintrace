"""生成五条 FY2028 公开负例的完整原文复核包；工程核验不代签负责人。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

import psycopg
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url

from app.ingest.parser import parse_document
from scripts.p3_gold_contract import canonical_sha256, content_sha256, normalize_quote
from scripts.p3_public_corpus import inventory, runtime_dsn, snapshot, verified_bytes
from scripts.p3_public_negatives import PROPOSALS
from scripts.p3_split_gold import write_new

YEAR = re.compile(r"(?<!\d)2028(?!\d)")


def prepare(output: Path) -> dict[str, Any]:
    sources, _ = inventory()
    source_index = {s.document.document_id: s for s in sources}
    proposals = json.loads(PROPOSALS.read_bytes())["proposals"]
    selected = [
        p
        for p in proposals
        if p["control"]["category"] == "no_evidence"
        and p["control"]["document_ids"] != ["ashare-600519-2024"]
    ]
    if len(selected) != 5:
        raise ValueError("five_pending_negative_denominator_changed")
    before = snapshot(runtime_dsn("reader"), sources=sources)
    dsn = make_url(runtime_dsn("reader")).set(drivername="postgresql")
    records = []
    with psycopg.connect(
        dsn.render_as_string(hide_password=False), row_factory=dict_row, connect_timeout=10
    ) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        conn.execute("SET LOCAL statement_timeout='30s'")
        for proposal in selected:
            control = proposal["control"]
            source = source_index[control["document_ids"][0]]
            raw = verified_bytes(source)
            original = parse_document(raw, filename=source.path.name)
            block_index = {b.order_index: b for b in original.blocks}
            table_index = {t.ordinal: t for t in original.tables}
            doc = conn.execute(
                "SELECT doc_id::text FROM documents WHERE file_hash=%s",
                (source.document.source_sha256,),
            ).fetchone()
            if doc is None:
                raise ValueError("negative_review_document_missing")
            blocks = conn.execute(
                "SELECT order_index,text,page_no,bbox,source_anchor FROM blocks "
                "WHERE doc_id=%s AND text IS NOT NULL ORDER BY order_index",
                (doc["doc_id"],),
            ).fetchall()
            cells = conn.execute(
                "SELECT t.ordinal,c.row_idx,c.col_idx,c.raw_text,c.page_no,c.bbox "
                "FROM table_cells c JOIN tables t USING(table_id) "
                "WHERE t.doc_id=%s AND c.raw_text IS NOT NULL "
                "ORDER BY t.ordinal,c.row_idx,c.col_idx",
                (doc["doc_id"],),
            ).fetchall()
            mentions = []
            for block in blocks:
                if not YEAR.search(block["text"]):
                    continue
                original_block = block_index[block["order_index"]]
                if (
                    normalize_quote(original_block.text or "") != normalize_quote(block["text"])
                    or original_block.source_anchor != block["source_anchor"]
                    or original_block.page_no != block["page_no"]
                    or original_block.bbox != block["bbox"]
                ):
                    raise ValueError("negative_original_block_replay_mismatch")
                mentions.append({"kind": "block", **block, "original_replay_verified": True})
            for cell in cells:
                if not YEAR.search(cell["raw_text"]):
                    continue
                table = table_index[cell["ordinal"]]
                at = (cell["row_idx"], cell["col_idx"])
                quote = table.raw_overrides.get(at, table.grid[at[0]][at[1]])
                if normalize_quote(quote or "") != normalize_quote(cell["raw_text"]):
                    raise ValueError("negative_original_cell_replay_mismatch")
                mentions.append(
                    {
                        "kind": "table_cell",
                        **cell,
                        "original_row": table.grid[at[0]],
                        "original_headers": table.grid[: table.header_rows],
                        "original_title": table.title,
                        "original_replay_verified": True,
                    }
                )
            records.append(
                {
                    "control_id": control["control_id"],
                    "query": control["query"],
                    "control_sha256": canonical_sha256(control),
                    "document_id": source.document.document_id,
                    "source_sha256": source.document.source_sha256,
                    "source_kind": source.document.source_kind,
                    "report_year": source.year,
                    "allowed_doc_ids": [doc["doc_id"]],
                    "all_stored_records_scanned": len(blocks) + len(cells),
                    "year_mention_records": len(mentions),
                    "mentions": mentions,
                    "engineer_semantic_conclusion": "FY2028_approved_market_risk_disclosure_absent",
                    "independent_review_complete": False,
                }
            )
    after = snapshot(runtime_dsn("reader"), sources=sources)
    if before["corpus_sha256"] != after["corpus_sha256"]:
        raise ValueError("negative_semantic_review_corpus_changed")
    write_new(output / "evidence.json", records)
    explanations = {
        "aapl-2025": (
            "2028 出现在新会计准则计划采用日期、到期债务/付款安排及债券附件；"
            "不构成 FY2028 已批准市场风险披露。"
        ),
        "amzn-2025": (
            "2028 出现在信贷期限、债务/租赁/付款安排及债券附件；不构成 FY2028 已批准市场风险披露。"
        ),
        "ashare-601318-2024": (
            "2028年出现在未来到期安排的表格行；须对照同一表格标题、列头和整行确认，"
            "不能仅凭年份判有风险披露。"
        ),
        "msft-2025": (
            "2028 出现在会计准则未来生效年度、债券和到期/支付安排；"
            "不构成 FY2028 已批准市场风险披露。"
        ),
        "jpm-2025": (
            "2028 出现在 FDIC 恢复计划目标、股权激励期限、债务到期、税项结转和会计准则生效日；"
            "均有原文上下文，不能替代指定 FY2028 披露。"
        ),
    }
    lines = [
        "# 五条 FY2028 负例独立语义复核",
        "",
        (
            "工程人员已回读冻结原件并核对所有实库存储的 2028 记录。"
            "请逐条确认：这些记录属于未来安排，"
            "而非问题所要求的 FY2028 已批准市场风险披露。"
        ),
        "",
        (
            "这里只复核原问句的证据前提，不参考排名、候选成绩，也不改题目。"
            "详情见 [完整原文与表格上下文](./evidence.json)。"
        ),
        "",
    ]
    for record in records:
        lines += [
            f"## {record['control_id']}",
            "",
            record["query"],
            "",
            (
                f"冻结原件 `{record['document_id']}`，摘要 `{record['source_sha256']}`。"
                f"扫描 {record['all_stored_records_scanned']} 条记录，"
                f"其中 {record['year_mention_records']} 条含 2028。"
            ),
            "",
            explanations[record["document_id"]],
            "",
        ]
        for mention in record["mentions"]:
            if mention["kind"] == "block":
                locator = mention["source_anchor"] or f"原页 {mention['page_no']}"
                text = mention["text"]
            else:
                locator = f"表 {mention['ordinal']} 行 {mention['row_idx']} 列 {mention['col_idx']}"
                text = " | ".join(t or "" for t in mention["original_row"])
            lines += [f"- `{locator}`：{text}"]
        lines += ["", "复核结论：待负责人实际确认。", ""]
    (output / "review.md").write_text("\n".join(lines), encoding="utf-8")
    files = {
        name: content_sha256((output / name).read_bytes())
        for name in ("evidence.json", "review.md")
    }
    packet = {
        "schema_version": "p3-public-negative-semantic-review-v1",
        "status": "pending_owner_review",
        "corpus_sha256": after["corpus_sha256"],
        "proposals_sha256": content_sha256(PROPOSALS.read_bytes()),
        "control_ids": [r["control_id"] for r in records],
        "files": files,
        "package_sha256": canonical_sha256(files),
        "independent_review_complete": 0,
        "formal_acceptance": False,
        "private_holdout_read": False,
    }
    write_new(output / "review-request.json", packet)
    return {**packet, "total_year_mention_records": sum(r["year_mention_records"] for r in records)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        args.output.mkdir(parents=True, exist_ok=False)
        result = prepare(args.output)
    except Exception as exc:  # noqa: BLE001 — 不输出驱动/API 中可能包含凭证的信息。
        print(
            json.dumps(
                {"status": "negative_semantic_packet_failed", "error_type": type(exc).__name__}
            )
        )
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
