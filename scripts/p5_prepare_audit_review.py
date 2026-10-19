"""只读提取五份财报审计意见及完整报告邻域，准备独立开发复核。"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

import psycopg
from dotenv import dotenv_values
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url

from app.diligence.contracts import NarrativeSource
from scripts.p3_public_corpus import inventory, verified_bytes
from scripts.p5_development_data import json_bytes, write_new

PACKET = ROOT / "docs/evaluation/p5/development-expansion-v3"
EVIDENCE = ROOT / "docs/review/2026-10-18-p5-development-expansion"
OUT = PACKET / "batches/r11-audit-v1"
HEADER = re.compile(r"^report of independent.{0,35}public accounting firm", re.IGNORECASE)
STATEMENT = re.compile(r"^consolidated (?:balance sheets|statements of)", re.IGNORECASE)


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def normalized(text: str) -> str:
    return " ".join(text.split())


def extract(candidate: dict, source) -> dict:
    key = candidate["source_id"]
    verified_bytes(source)
    if source.document.source_sha256 != candidate["source_sha256"]:
        raise ValueError("公开原件与冻结候选不一致")
    folder = (
        ROOT / "docs/review/2026-10-17-p4-reader-wiring/copy"
        if key == "aapl-2025"
        else EVIDENCE / "sources" / key
    )
    copied = json.loads((folder / "copy.json").read_bytes())
    binding = json.loads((folder / "reader-binding.json").read_bytes())
    private = (ROOT / copied["credentials_file"]).resolve(strict=True)
    if not private.is_relative_to((ROOT / "backend/var/p4-reader").resolve()):
        raise ValueError("只读副本凭证路径越界")
    reference = candidate["narrative_candidates"][0]
    order = reference["order_index"]
    url = make_url(dotenv_values(private)["FINTRACE_RUNS_RETRIEVAL_DATABASE_URL"])
    with psycopg.connect(
        url.set(drivername="postgresql").render_as_string(hide_password=False),
        row_factory=dict_row,
        connect_timeout=5,
        options="-c default_transaction_read_only=on -c statement_timeout=10000",
    ) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        identity = conn.execute(
            "SELECT current_database() AS db,current_user AS role,"
            "current_setting('transaction_read_only') AS readonly"
        ).fetchone()
        if identity != {"db": binding["database"], "role": binding["role"], "readonly": "on"}:
            raise ValueError("只读副本身份不符")
        rows = conn.execute(
            "SELECT block_id,order_index,text,source_anchor FROM blocks "
            "WHERE doc_id=%s AND order_index BETWEEN %s AND %s ORDER BY order_index LIMIT 200",
            (copied["doc_id"], order - 12, order + 150),
        ).fetchall()
        opinion = next(r for r in rows if str(r["block_id"]) == reference["block_id"])
        if sha(opinion["text"].encode()) != reference["block_sha256"]:
            raise ValueError("财报意见段落与原候选块不一致")
        if "financial statements" not in opinion["text"].lower():
            raise ValueError("本批仅核对财报意见，不用内控意见替代")
        starts = [
            r["order_index"]
            for r in rows
            if r["order_index"] < order and HEADER.search(normalized(r["text"] or ""))
        ]
        ends = [
            r["order_index"]
            for r in rows
            if r["order_index"] > order
            and (
                HEADER.search(normalized(r["text"] or ""))
                or STATEMENT.search(normalized(r["text"] or ""))
            )
        ]
        if not starts or not ends:
            raise ValueError("未定位完整财报审计报告边界，不截短后声称完整")
        start, end = max(starts), min(ends)
        context = [r for r in rows if start <= r["order_index"] < end]
        context_text = "\n".join(r["text"] or "" for r in context)
        if "/s/" not in context_text or len(context_text.encode()) > 200000:
            raise ValueError("报告未覆盖签署段或超出本批资源界限")
        match = re.search(r"In our opinion", opinion["text"], re.IGNORECASE)
        if match is None:
            raise ValueError("缺少本批待复核的财报意见句")
        quote = opinion["text"][match.start() :]
        chunks = conn.execute(
            "SELECT chunk_id,text FROM chunks WHERE doc_id=%s AND chunk_type='text' "
            "AND min_block_order<=%s AND max_block_order>=%s ORDER BY chunk_id LIMIT 20",
            (copied["doc_id"], order, order),
        ).fetchall()
        containing = [r for r in chunks if quote in r["text"]]
    narrative = None
    if containing:
        narrative = NarrativeSource(
            doc_id=copied["doc_id"],
            file_sha256=candidate["source_sha256"],
            chunk_id=containing[0]["chunk_id"],
            block_ids=(opinion["block_id"],),
            start=match.start(),
            end=len(opinion["text"]),
            raw_text=quote,
            raw_sha256=sha(quote.encode()),
            source_anchor=opinion["source_anchor"],
        ).model_dump(mode="json")
    blocks = [
        {
            "block_id": str(r["block_id"]),
            "order_index": r["order_index"],
            "text": r["text"] or "",
            "source_anchor": r["source_anchor"],
            "text_sha256": sha((r["text"] or "").encode()),
        }
        for r in context
    ]
    return {
        "case_id": candidate["case_id"],
        "source_id": key,
        "source_sha256": candidate["source_sha256"],
        "source_url": candidate["source_url"],
        "period": candidate["period"],
        "opinion_block_id": reference["block_id"],
        "opinion_text": opinion["text"],
        "opinion_block_sha256": reference["block_sha256"],
        "context_start_order": start,
        "context_end_exclusive": end,
        "context_blocks": blocks,
        "context_sha256": sha(json_bytes(blocks)),
        "narrative_source": narrative,
        "quote_chunk": (
            {
                "chunk_id": str(containing[0]["chunk_id"]),
                "text": containing[0]["text"],
                "text_sha256": sha(containing[0]["text"].encode()),
            }
            if containing
            else None
        ),
        "runtime_source_status": "quote_bound_to_actual_chunk"
        if narrative
        else "chunk_mapping_pending",
        "reviewed_audit_classification": None,
        "reviewed_going_concern_alert": None,
        "reviewed_label": None,
        "is_gold": False,
    }


def build():
    sources, _ = inventory()
    public = {s.document.document_id: s for s in sources}
    raw = (PACKET / "candidates.jsonl").read_bytes()
    manifest = json.loads((PACKET / "manifest.json").read_bytes())
    if sha(raw) != manifest["files"]["candidates.jsonl"]:
        raise ValueError("冻结候选包变化")
    candidates = [
        c
        for c in map(json.loads, raw.splitlines())
        if c["rule_code"] == "R11" and c["proposed_triggered"] is False
    ]
    if len(candidates) != 5:
        raise ValueError("本批应对应五个原候选")
    cases = []
    for index, candidate in enumerate(candidates, 1):
        case = extract(candidate, public[candidate["source_id"]])
        case["display_id"] = f"E{index}"
        cases.append(case)
    write_new(OUT / "cases.json", json_bytes(cases))
    lines = [
        "# 新批次 E：五份财报审计意见",
        "",
        "A～D 已复核完成，本批是新增的 R11 复核，不重复请求原批次。",
        "这五项来自已消费开发年报，当前尚未独立复核。",
        "",
        "## 核对什么",
        "",
        "1. 确认是财务报表审计意见，核对公司及覆盖期间。另行的内控意见不能代替财报意见。",
        "2. 阅读意见段及后续报告，确认有无保留、否定或无法表示意见。",
        "3. 另查有无对持续经营能力存在重大疑虑的特别说明，即使意见段仍写公允反映。",
        "",
        "关键审计事项本身不改变整体审计意见，见 [PCAOB AS3101](https://pcaobus.org/oversight/standards/auditing-standards/details/AS3101)。",
        "持续经营疑虑可能另设说明段，见 [PCAOB AS2415](https://pcaobus.org/oversight/standards/auditing-standards/details/AS2415)。",
        "普通意见只说明这项规则未发现上述提示，不代表公司整体无风险。",
        "",
        "## 五项原文入口",
        "",
        "| 编号 | 年报/目标期间 | 财报意见块 | 报告上下文（零起始，右界不含） |",
        "|---|---|---|---|",
    ]
    for c in cases:
        lines.append(
            f"| {c['display_id']} | [{c['source_id']}]({c['source_url']}) "
            f"/ {c['period']['end']} | `{c['opinion_block_id']}` "
            f"| {c['context_start_order']}～{c['context_end_exclusive']} |"
        )
    lines += [
        "",
        "在原年报搜索 Opinion on the Financial Statements，阅读对应报告到签署日期。",
        "[完整意见及报告上下文](cases.json)保留原文块、锚点和摘要，不只提供检索关键词短句。",
        "可以逐项答复，例如“E1：原文一致；普通财报意见；未见持续经营特别提示”。",
        "只有核对五项后，才整体确认；发现例外或尚未核对的项请写对应编号。",
        "",
    ]
    write_new(OUT / "README.md", "\n".join(lines).encode())
    result = {
        "candidate_cases": len(cases),
        "complete_contexts": len(cases),
        "quote_chunk_mappings": sum(c["narrative_source"] is not None for c in cases),
        "independently_reviewed_cases": 0,
        "model_send_attempts": 0,
        "files": {n: sha((OUT / n).read_bytes()) for n in ("cases.json", "README.md")},
    }
    write_new(OUT / "manifest.json", json_bytes(result))
    return {k: v for k, v in result.items() if k != "files"}


if __name__ == "__main__":
    sys.stdout.write(json.dumps(build()) + "\n")
