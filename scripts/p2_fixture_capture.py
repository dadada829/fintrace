"""抓取真实报表原表快照与 inline XBRL 绑定，供离线回归。"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ingest.parser import parse_html_filing


def main() -> None:
    for name, ordinals in [
        ("msft-10k", {23, 25}),
        ("jpm-10k", {72, 108, 113, 328, 332}),
    ]:
        path = ROOT / f"backend/var/samples/html/{name}.htm"
        parsed = parse_html_filing(path.read_bytes(), filename=path.name)
        output = []
        for table in parsed.tables:
            if table.ordinal not in ordinals:
                continue
            output.append(
                {
                    "source": name,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "ordinal": table.ordinal,
                    "title": table.title,
                    "source_authority": table.source_authority,
                    "grid": table.grid,
                    "spans": {f"{r},{c}": span for (r, c), span in table.spans.items()},
                    "cell_periods": {
                        f"{r},{c}": periods for (r, c), periods in table.cell_periods.items()
                    },
                    "cell_currencies": {
                        f"{r},{c}": currency for (r, c), currency in table.cell_currencies.items()
                    },
                    "cell_concepts": {
                        f"{r},{c}": concept for (r, c), concept in table.cell_concepts.items()
                    },
                    "header_rows": table.header_rows,
                    "unit": table.unit,
                    "scale": table.scale,
                    "currency": table.currency,
                    "statement_kind": table.statement_kind.value,
                }
            )
        target = ROOT / f"backend/tests/fixtures/p2/{name}-tables.json"
        target.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
        print(name, "原表快照:", [table["ordinal"] for table in output])


if __name__ == "__main__":
    main()
