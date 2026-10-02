"""逐表截取本轮真实 MSFT 净利润冲突，固定其源值、期间与元数据。"""

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.facts.extractor import extract_facts, resolve_scopes
from app.ingest.parser import parse_html_filing


def main() -> int:
    source = ROOT / "backend/var/samples/html/msft-10k.htm"
    data = source.read_bytes()
    parsed = parse_html_filing(data, filename=source.name)
    candidates, _ = extract_facts(parsed.tables, parsed.blocks)
    clashes = [
        c
        for c in candidates
        if c.metric_code == "net_income" and c.period_end.isoformat() == "2024-06-30"
    ]
    if len({c.value for c in clashes}) < 2:
        raise ValueError("本轮净利润真实异值未重现，不能制造回归样例")
    scopes = resolve_scopes(parsed.tables, parsed.blocks)
    records = []
    for table in parsed.tables:
        if table.ordinal not in {c.source_table_ordinal for c in clashes}:
            continue
        records.append(
            {
                "grid": table.grid,
                "ordinal": table.ordinal,
                "title": table.title,
                "header_rows": table.header_rows,
                "statement_kind": table.statement_kind.value,
                "unit": table.unit,
                "scale": table.scale,
                "currency": table.currency,
                "scope": scopes[table.ordinal].value,
                "source_authority": table.source_authority,
                "cell_periods": {f"{r},{c}": v for (r, c), v in table.cell_periods.items()},
                "cell_concepts": {f"{r},{c}": v for (r, c), v in table.cell_concepts.items()},
                "cell_currencies": {f"{r},{c}": v for (r, c), v in table.cell_currencies.items()},
            }
        )
    target = ROOT / "backend/tests/fixtures/p2/msft-net-income-conflict-v1.json"
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(
            {
                "source": source.relative_to(ROOT).as_posix(),
                "source_sha256": hashlib.sha256(data).hexdigest(),
                "tables": records,
            },
            stream,
            ensure_ascii=False,
            indent=2,
        )
        stream.write("\n")
    print(
        json.dumps(
            {
                "source_sha256": hashlib.sha256(data).hexdigest(),
                "conflicts": [
                    {
                        "table": c.source_table_ordinal,
                        "cell": c.source_cell,
                        "value": str(c.value),
                        "period_start": str(c.period_start),
                        "period_end": str(c.period_end),
                    }
                    for c in clashes
                ],
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
