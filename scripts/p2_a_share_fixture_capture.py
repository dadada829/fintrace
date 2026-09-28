"""从三份缓存的真实 A 股年报截取合并三大表，制作离线回归夹具。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.facts.a_share import SINA_FIELDS  # noqa: E402
from app.ingest.parser import parse_pdf  # noqa: E402

SAMPLES = {
    "000001": "000001-annual.pdf",
    "600519": "600519-annual.pdf",
    "601318": "601318-annual.pdf",
}
STOCKS = {"000001": "sz000001", "600519": "sh600519", "601318": "sh601318"}
TARGETS = {
    "合并资产负债表": "balance_sheet",
    "合并利润表": "income_statement",
    "合并现金流量表": "cash_flow",
}


def capture(ticker: str) -> Path:
    filename = SAMPLES[ticker]
    source = ROOT / "backend/var/samples/a-share" / filename
    payload = source.read_bytes()
    probe_path = ROOT / "backend/var/p2-a-share-priority.json"
    probe = json.loads(probe_path.read_text(encoding="utf-8"))
    report = next(item for item in probe if item["sample"] == filename)
    snapshots = []
    for title, statement_kind in TARGETS.items():
        source_tables = [
            table
            for table in report["tables"]
            if table["title"] == title
            and any("2024" in label for label in table["periods"].values())
        ]
        if len(source_tables) != 1:
            raise RuntimeError(
                f"{filename}: 全量探针中 {title} 的 2024 年报表匹配数为 {len(source_tables)}"
            )
        source_table = source_tables[0]
        parsed = parse_pdf(payload, filename=source.name, page_numbers=set(source_table["pages"]))
        matches = [
            table
            for table in parsed.tables
            if table.title == title
            and any("2024" in label for label in table.period_labels.values())
        ]
        if len(matches) != 1:
            raise RuntimeError(
                f"{filename}: {title} 的 2024 年报表匹配数为 {len(matches)}，预期恰好 1 张"
            )
        table = matches[0]
        if table.pages != source_table["pages"]:
            raise RuntimeError(
                f"{filename}: {title} 页码变化，探针={source_table['pages']}，夹具={table.pages}"
            )
        # 页码子集解析不会遍历前面所有页面，用全量生产探针保留源文档级表序号。
        table.ordinal = source_table["ordinal"]
        snapshots.append(
            {
                "ticker": ticker,
                "source": source.name,
                "source_sha256": hashlib.sha256(payload).hexdigest(),
                "ordinal": table.ordinal,
                "pages": table.pages,
                "title": table.title,
                "statement_kind": statement_kind,
                "grid": table.grid,
                "header_rows": table.header_rows,
                "label_column": table.label_column,
                "period_labels": table.period_labels,
                "unit": table.unit,
                "scale": table.scale,
                "currency": table.currency,
            }
        )
    target = ROOT / f"backend/tests/fixtures/p2/{ticker}-annual-financials.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(snapshots, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    for table in snapshots:
        print(
            f"{ticker} {table['title']}: table={table['ordinal']} pages={table['pages']} "
            f"periods={table['period_labels']} sha256={table['source_sha256']}"
        )
    return target


def capture_sina(ticker: str) -> list[Path]:
    stock = STOCKS[ticker]
    sources = ROOT / "backend/var/samples/a-share"
    targets = []
    fields = ("报告日", "币种", "类型", *SINA_FIELDS)
    for statement in ("资产负债表", "利润表", "现金流量表"):
        source = sources / f"sina-{stock}-{statement}.json"
        rows = json.loads(source.read_text(encoding="utf-8"))
        period_rows = [
            row
            for row in rows
            if str(row.get("报告日", "")).startswith(("2023", "2024"))
            and row.get("类型") == "合并期末"
        ]
        if len(period_rows) != 8:
            raise RuntimeError(
                f"{stock} {statement}: 2023–2024 合并季末行数为 {len(period_rows)}，预期 8"
            )
        fixture = [{key: row.get(key) for key in fields} for row in period_rows]
        target = ROOT / f"backend/tests/fixtures/p2/sina-{ticker}-{statement}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(fixture, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        targets.append(target)
    return targets


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ticker", choices=(*SAMPLES, "all"), default="all")
    args = parser.parse_args()
    tickers = SAMPLES if args.ticker == "all" else (args.ticker,)
    for ticker in tickers:
        capture(ticker)
        capture_sina(ticker)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
