"""只查看开发文档的表头失败源形态，不读取 holdout。"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ingest.header import header_path_levels
from app.ingest.models import StatementKind
from app.ingest.parser import parse_html_filing


def main() -> int:
    source = ROOT / "backend/var/samples/html/msft-10k.htm"
    parsed = parse_html_filing(source.read_bytes(), filename=source.name)
    for table in parsed.tables:
        columns = [index for index, count in enumerate(table.numeric_column_counts()) if count >= 2]
        paths = header_path_levels(table)
        if (table.statement_kind is not StatementKind.OTHER or len(columns) >= 2) and not any(
            paths.get(index) for index in columns
        ):
            print(
                json.dumps(
                    {
                        "ordinal": table.ordinal,
                        "kind": table.statement_kind.value,
                        "header_rows": table.header_rows,
                        "numeric_columns": columns,
                        "rows": table.n_rows,
                        "shape": [table.n_rows, table.n_cols],
                        "first_rows": table.grid[:8],
                    },
                    ensure_ascii=False,
                )
            )
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
