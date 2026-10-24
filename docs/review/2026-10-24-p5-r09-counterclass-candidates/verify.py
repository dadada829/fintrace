"""从五份 SEC 原始 10-K 重放 R09 中立复核候选；不生成参考标签。"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import urllib.request
from decimal import Decimal, localcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
ORIGINALS = ROOT / "backend/var/p5-r09-research-20261024"
ROWS = re.compile(r"<tr\b[^>]*>.*?</tr>", re.IGNORECASE | re.DOTALL)
FACTS = re.compile(
    r"<ix:nonfraction\b[^>]*>.*?</ix:nonfraction>", re.IGNORECASE | re.DOTALL
)
ATTR = re.compile(r'([\w:]+)="([^"]*)"')


def encoded(value: object) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def visible(value: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", value)).split())


def download(source: dict) -> None:
    path = ORIGINALS / source["file"]
    if path.exists():
        return
    request = urllib.request.Request(
        source["url"],
        headers={
            "User-Agent": "FinTrace research research@example.com",
            "Accept-Encoding": "identity",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        if response.status != 200:
            raise ValueError(f"SEC 原件下载失败：{source['id']}")
        raw = response.read(16_000_001)
    if len(raw) > 16_000_000 or hashlib.sha256(raw).hexdigest() != source["sha256"]:
        raise ValueError(f"SEC 原件摘要不符：{source['id']}")
    ORIGINALS.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)


def fact(
    raw: str, rows: list[str], source: dict, spec: dict, *, segment: bool = False
) -> dict:
    row = rows[spec["row"]]
    row_text = visible(row)
    if spec["label"] not in row_text:
        raise ValueError(f"{source['id']} 原文行标签不符：{spec['row']}")
    matching = []
    for found in FACTS.finditer(row):
        tag = found.group()
        attrs = {
            key.lower(): value for key, value in ATTR.findall(tag.split(">", 1)[0])
        }
        if (
            attrs.get("name") == spec["tag"]
            and attrs.get("contextref") == spec["context"]
        ):
            matching.append((attrs, visible(tag)))
    if len(matching) != 1:
        raise ValueError(f"{source['id']} XBRL 事实缺失或重复：{spec['row']}")
    attrs, display = matching[0]
    amount = int(display.replace(",", ""))
    unit_id = attrs.get("unitref", "")
    unit = re.search(
        r'<xbrli:unit\s+id="' + re.escape(unit_id) + r'".*?</xbrli:unit>',
        raw,
        re.IGNORECASE | re.DOTALL,
    )
    if (
        amount != spec["value_million_usd"]
        or attrs.get("scale") != "6"
        or unit is None
        or re.search(
            r"<xbrli:measure>iso4217:USD</xbrli:measure>", unit.group(), re.IGNORECASE
        )
        is None
        or attrs.get("sign") is not None
    ):
        raise ValueError(f"{source['id']} 金额、单位或符号不符：{spec['row']}")
    context = re.search(
        r'<xbrli:context\s+id="' + re.escape(spec["context"]) + r'".*?</xbrli:context>',
        raw,
        re.IGNORECASE | re.DOTALL,
    )
    if context is None:
        raise ValueError(f"{source['id']} 时点上下文缺失：{spec['row']}")
    has_segment = bool(
        re.search(r"<xbrli:segment\b|explicitmember", context.group(), re.IGNORECASE)
    )
    if has_segment != segment:
        raise ValueError(f"{source['id']} 合并或板块维度不符：{spec['row']}")
    instant = re.search(
        r"<xbrli:instant>(.*?)</xbrli:instant>",
        context.group(),
        re.IGNORECASE | re.DOTALL,
    )
    if instant is None or instant.group(1) != source["period_end"]:
        raise ValueError(f"{source['id']} 期间不符：{spec['row']}")
    return {
        "row_ordinal": spec["row"],
        "row_text": row_text,
        "xbrl_tag": spec["tag"],
        "context_id": spec["context"],
        "period_end": instant.group(1),
        "value_million_usd": str(amount),
    }


def build() -> list[dict]:
    sources = json.loads((BASE / "sources.json").read_bytes())
    if len(sources) != 5 or len({s["cik"] for s in sources}) != 5:
        raise ValueError("必须是五份不同主体原件")
    cases = []
    for source in sources:
        path = ORIGINALS / source["file"]
        original = path.read_bytes()
        if (
            len(original) != source["bytes"]
            or hashlib.sha256(original).hexdigest() != source["sha256"]
        ):
            raise ValueError(f"{source['id']} 原件字节不符")
        raw = original.decode("utf-8")
        rows = [match.group() for match in ROWS.finditer(raw)]
        goodwill = fact(raw, rows, source, source["goodwill"])
        equity = fact(raw, rows, source, source["equity"])
        if int(equity["value_million_usd"]) <= 0:
            raise ValueError(f"{source['id']} 合并权益非正")
        if "crosscheck" in source:
            note = fact(raw, rows, source, source["crosscheck"])
            if note["value_million_usd"] != goodwill["value_million_usd"]:
                raise ValueError(f"{source['id']} 商誉附注与主表不符")
        else:
            note = None
        components = [
            fact(raw, rows, source, part, segment=True)
            for part in source.get("components", [])
        ]
        if components and sum(int(p["value_million_usd"]) for p in components) != int(
            goodwill["value_million_usd"]
        ):
            raise ValueError(f"{source['id']} 板块商誉合计与附注不符")
        with localcontext() as decimal_context:
            decimal_context.prec = 28
            ratio = Decimal(goodwill["value_million_usd"]) / Decimal(
                equity["value_million_usd"]
            )
            display = f"{ratio * 100:.2f}"
        cases.append(
            {
                "display_id": source["id"],
                "issuer": source["issuer"],
                "cik": source["cik"],
                "fiscal_year": source["fiscal_year"],
                "period_end": source["period_end"],
                "source_url": source["url"],
                "source_sha256": source["sha256"],
                "source_bytes": source["bytes"],
                "development_exposure": True,
                "dependency_key": f"SEC-{source['cik']}-fy{source['fiscal_year']}",
                "goodwill": goodwill,
                "consolidated_equity": equity,
                "goodwill_note_crosscheck": note,
                "segment_goodwill_components": components,
                "goodwill_to_equity": str(ratio),
                "display_percent": display,
                "threshold": None,
                "source_consistency_review": None,
                "notice_judgment": None,
                "review_reason": None,
                "reviewer": None,
                "reviewed_label": None,
                "is_gold": False,
            }
        )
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    if options.download:
        for item in json.loads((BASE / "sources.json").read_bytes()):
            download(item)
    if options.build or options.check:
        data = encoded(build())
        result = BASE / "cases.json"
        if options.build:
            if result.exists():
                raise ValueError("案例结果已存在，不覆盖")
            result.write_bytes(data)
        elif result.read_bytes() != data:
            raise ValueError("案例结果不能从冻结原件重放")
        print(f"R09 candidates: {len(json.loads(data))}, exact replay: passed")
