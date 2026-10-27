"""复核已冻结的新增集团税前利润：季度源行与年度勾稽，不写事实。"""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

BASE = Path(__file__).resolve().parent
rows = next(
    d["facts"]
    for d in json.loads((BASE / "reader-results.json").read_bytes())["documents"]
    if d["ticker"] == "CVX"
)
results = []
for year in (2024, 2025):
    selected = [
        f
        for f in rows
        if f["metric_code"] == "income_before_tax"
        and str(f["period_end"]).startswith(str(year))
    ]
    annual = next(
        f
        for f in selected
        if f["period_start"] == f"{year}-01-01" and f["period_end"] == f"{year}-12-31"
    )
    quarters = [
        f
        for f in selected
        if (
            date.fromisoformat(f["period_end"]) - date.fromisoformat(f["period_start"])
        ).days
        < 100
    ]
    assert len(quarters) == 4 and all(
        f["ordinal"] == 142
        and f["source_row"] == 18
        and f["currency"] == "USD"
        and f["scale"] == 1000000
        for f in quarters
    )
    total = sum((Decimal(f["value"]) for f in quarters), Decimal(0))
    assert total == Decimal(annual["value"])
    results.append(
        {
            "year": year,
            "quarterly_facts": 4,
            "quarter_sum": str(total),
            "annual_value": annual["value"],
            "passed": True,
        }
    )
(BASE / "tax-quarter-reconciliation.json").write_text(
    json.dumps(results, indent=2) + "\n", encoding="utf-8", newline="\n"
)
print("集团税前利润2024/2025各四季度合计与年度一致")
