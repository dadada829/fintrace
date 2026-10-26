"""仅从四份已曝光固定原件补合并范围／股权上下文，不批准最终控制集团。"""

# 固定根目录先加入路径；标准输出仅含最终计数。
# ruff: noqa: E402, T201

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pymupdf

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
PRIVATE = ROOT / "backend/var/p5-r10-control-20261026"
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
from scripts.p3_public_corpus import inventory

SOURCE_LIST = ROOT / "docs/review/2026-10-25-p5-r10-comparability-evidence/sources.json"
DATASET = ROOT / "docs/review/2026-10-26-p5-r12-cvx-timing-evidence/dataset-with-r12-timing.json"
PLANS = [
    (
        "S",
        "consolidation",
        [(91, 8)],
        "wholly-owned subsidiaries",
        "合并范围包含 SentinelOne 及其全资子公司；内部余额及交易抵销",
        "2026-01-31",
    ),
    (
        "S",
        "voting_context",
        [(58, 12)],
        "approximately 28%",
        "Class B 持有人合计表决权约 28%；不是单一最终控制人结论",
        "2026-01-31",
    ),
    (
        "RBRK",
        "consolidation",
        [(89, 14)],
        "wholly-owned subsidiaries",
        "合并范围包含公司及其全资子公司；内部余额及交易抵销",
        "2026-01-31",
    ),
    (
        "RBRK",
        "voting_context",
        [(53, 10)],
        "approximately 85%",
        "Class B 持有人合计表决权约 85%；不能把集体持有人等同一个最终控制主体",
        "2026-01-31",
    ),
    (
        "OKTA",
        "consolidation",
        [(158, 4)],
        "wholly owned subsidiaries",
        "合并范围包含公司及其全资子公司；内部余额及交易抵销",
        "2026-01-31",
    ),
    (
        "OKTA",
        "voting_context",
        [(123, 17)],
        "32%",
        "董事、高管及关联方合计表决权 32% 的年报风险披露，不能等同单一控制人",
        "2026-01-31",
    ),
    (
        "OKTA",
        "continuation_context",
        [(123, 18), (124, 0)],
        "ten votes per share",
        "保留跨页十比一表决权及可能持续影响的完整上下文，不以预测语句证明实际控制",
        "2026-01-31",
    ),
    (
        "OKTA",
        "proxy_date",
        [(73, 6)],
        "April 1, 2026",
        "代理材料的持股基准日为 2026-04-01，与年报期末不同，不混用",
        "2026-04-01",
    ),
    (
        "OKTA",
        "proxy_vote_definition",
        [(74, 4)],
        "ten votes per share",
        "代理表的总表决权定义与 Class A／B 票数说明；不把股权比例当表决权",
        "2026-04-01",
    ),
    (
        "OKTA",
        "investor_control_context",
        [(74, 6)],
        "with respect to FMR LLC",
        "脚注中的控制关系指向投资机构 FMR LLC，不是直接认定其控制发行人",
        "2026-04-01",
    ),
    (
        "CRWD",
        "consolidation",
        [(89, 6)],
        "wholly owned subsidiaries",
        "合并范围包含公司及其全资子公司；内部余额及交易抵销",
        "2026-01-31",
    ),
    (
        "CRWD",
        "conversion_context",
        [(60, 3)],
        "December 11, 2024",
        "年报披露 Class B 于 2024-12-11 全部自动转为 Class A，不沿用已过时双重股权假设",
        "2024-12-11",
    ),
    (
        "CRWD",
        "record_holder_context",
        [(60, 5)],
        "zero holders of record",
        "2026-01-31 Class B 登记持有人为零；登记持有人不等于全部实益持有人",
        "2026-01-31",
    ),
    (
        "CRWD",
        "proxy_dependency",
        [(60, 9)],
        "incorporated by reference",
        "年报将所述股权薪酬计划信息引至后续代理材料；本段不提供最终控制人核验",
        "2026-01-31",
    ),
]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def save(path, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError(f"冻结证据变化：{path.name}")
    else:
        with path.open("xb") as stream:
            stream.write(raw)


def source_bytes(source, protected, dataset):
    matches = [d for d in dataset["documents"] if d["file_sha256"] == source["sha256"]]
    if (
        source["entity_key"] in protected
        or len(matches) != 1
        or not (matches[0]["content_exposed"] and matches[0]["split"] == "dev")
    ):
        raise ValueError("未获固定开发曝光及保护主体排除资格")
    path = (ROOT / source["local_path"]).resolve(strict=True)
    if not path.is_relative_to((ROOT / "backend/var").resolve()):
        raise ValueError("原件路径越界")
    raw = path.read_bytes()
    if len(raw) != source["bytes"] or sha(raw) != source["sha256"]:
        raise ValueError("原件字节变化")
    return raw


def validate_status(record):
    if (
        record["economic_group"] is not None
        or record["ultimate_control_verified"]
        or (record["profile_receipt_issued"] or record["human_verified"])
    ):
        raise ValueError("合并范围或股权上下文不构成最终控制／人工批准")


def build():
    if pymupdf.VersionBind != "1.28.2":
        raise ValueError("原块定位仅绑定已登记 PyMuPDF 版本")
    _, registry = inventory()
    protected = {
        d.entity_key
        for d in registry.roster.documents
        if registry.index()[d.document_id].split == "holdout"
    }
    sources = load(SOURCE_LIST)
    if {s["ticker"] for s in sources} != {"S", "OKTA", "RBRK", "CRWD"} or len(sources) != 4:
        raise ValueError("不是固定四案")
    dataset = load(DATASET)
    documents = {}
    try:
        for source in sources:
            documents[source["ticker"]] = pymupdf.open(
                stream=source_bytes(source, protected, dataset), filetype="pdf"
            )
        records, full = [], []
        for ticker, kind, coordinates, anchor, proposition, as_of in PLANS:
            source = next(s for s in sources if s["ticker"] == ticker)
            blocks = []
            for page_no, block_index in coordinates:
                page = documents[ticker][page_no - 1]
                block = page.get_text("blocks")[block_index]
                text = block[4]
                image_path = PRIVATE / f"{ticker.lower()}-p{page_no}.png"
                if not image_path.is_file():
                    raise ValueError("缺少已渲染原页")
                blocks.append(
                    {
                        "page_no": page_no,
                        "layout_block_index": block_index,
                        "bbox": list(block[:4]),
                        "raw_text_sha256": sha(text.encode()),
                        "page_text_sha256": sha(page.get_text().encode()),
                        "render_sha256": sha(image_path.read_bytes()),
                        "raw_text": text,
                    }
                )
            joined = " ".join(" ".join(b["raw_text"].split()) for b in blocks)
            if anchor not in joined:
                raise ValueError(f"原文锚点未重现：{ticker}/{kind}")
            record = {
                "ticker": ticker,
                "kind": kind,
                "source_sha256": source["sha256"],
                "source_path": source["local_path"],
                "family": source["family"],
                "proposition": proposition,
                "as_of": as_of,
                "anchor": anchor,
                "anchor_normalization": "whitespace_collapsed_only",
                "blocks": [{k: v for k, v in b.items() if k != "raw_text"} for b in blocks],
                "annotation_actor": "codex",
                "economic_group": None,
                "ultimate_control_verified": False,
                "human_verified": False,
                "profile_receipt_issued": False,
            }
            validate_status(record)
            records.append(record)
            full.append({"ticker": ticker, "kind": kind, "blocks": blocks})
        save(PRIVATE / "full-source-blocks.json", full)
        return records
    finally:
        for document in documents.values():
            document.close()


if __name__ == "__main__":
    records = build()
    save(BASE / "source-records.json", records)
    print("固定四案 14 项来源命题已核对；最终控制集团及画像批准仍未签发")
