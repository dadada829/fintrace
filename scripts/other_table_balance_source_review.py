"""预登记原件的只读审阅材料；使用指定旧解析器，不调用当前准入规则。"""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def raw_bindings(path, keywords):
    # 独立进程仅跑结构收集器，避免与旧解析器的 app 模块混用；不调用准入器。
    code = r"""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path('backend').resolve()))
from app.ingest.html_tables import TableCollector
from app.ingest.parser import _decode_html
collector=TableCollector()
collector.feed(_decode_html(Path(sys.argv[1]).read_bytes())[0]);collector.close()
keywords=json.loads(sys.argv[2])
result={}
for table in collector.tables:
    cells={}
    for (r,c),bindings in table.inline_bindings.items():
        kept=[]
        for binding in bindings:
            attrs=dict(binding['attributes']);local=attrs.get('name','').partition(':')[2]
            if not any(word in local for word in keywords):continue
            kept.append(binding)
        if kept:cells[f'{r},{c}']=kept
    if cells:result[str(table.ordinal)]=cells
print(json.dumps(result))
"""
    completed = subprocess.run(
        [sys.executable, "-c", code, str(path), json.dumps(keywords)],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf8",
    )
    return json.loads(completed.stdout)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("batch", type=Path)
    cli.add_argument("--legacy-backend", type=Path, required=True)
    cli.add_argument(
        "--concept-keywords",
        nargs="+",
        default=["Receivable", "Goodwill", "Intangible"],
    )
    args = cli.parse_args()
    outputs = [args.batch / name for name in ("source-review.json", "primary-review.json")]
    if any(path.exists() for path in outputs):
        raise ValueError("保留原审阅材料，不覆盖")
    sys.path.insert(0, str(args.legacy_backend.resolve()))
    from app.facts.source_semantics import source_row_label
    from app.ingest.parser import parse_html_filing

    notes, primary = [], []
    registration = json.loads((args.batch / "registration.json").read_bytes())
    for source in registration["independent_sources"]:
        raw = (ROOT / source["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != source["sha256"]:
            raise ValueError("原件摘要与登记不符")
        original_bindings = raw_bindings(ROOT / source["path"], args.concept_keywords)
        for table in parse_html_filing(raw).tables:
            targets = []
            for (row, col), concept in table.cell_concepts.items():
                if not any(word in concept for word in args.concept_keywords):
                    continue
                bindings = original_bindings.get(str(table.ordinal), {}).get(f"{row},{col}", [])
                facts = []
                for binding in bindings:
                    attrs = dict(binding["attributes"])
                    prefix = attrs.get("name", "").partition(":")[0]
                    facts.append(
                        {
                            "attributes": attrs,
                            "namespace": binding["namespaces"].get(prefix),
                            "hidden": binding.get("hidden", False),
                            "text": binding["text"],
                        }
                    )
                period = table.cell_periods.get((row, col))
                targets.append(
                    {
                        "row": row,
                        "col": col,
                        "concept": concept,
                        "label": source_row_label(table, row),
                        "value": table.grid[row][col],
                        "period": [str(d) if d else None for d in period]
                        if period
                        else [None, None],
                        "dimensions": table.cell_dimensions.get((row, col)),
                        "cell_currency": table.cell_currencies.get((row, col)),
                        "bindings": facts,
                    }
                )
            if not targets:
                continue
            record = {
                "source": source["path"],
                "ordinal": table.ordinal,
                "currency": table.currency,
                "unit": table.unit,
                "scale": table.scale,
                "grid": table.grid,
                "targets": targets,
            }
            if table.statement_kind.value == "other":
                notes.append(record)
            elif table.statement_kind.value == "balance_sheet":
                primary.append(record)
    for path, records in zip(outputs, (notes, primary), strict=True):
        path.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(
        json.dumps(
            {
                "other_tables": len(notes),
                "primary_tables": len(primary),
                "qualifier_calls": 0,
            }
        )
    )


if __name__ == "__main__":
    main()
