"""从真实纳秒样本汇总首版工程基线；P50/P95 使用 nearest-rank，不插值。"""

import argparse
import csv
import json
from decimal import Decimal
from pathlib import Path


def summarize(values):
    if not values or any(type(value) is not int or value <= 0 for value in values):
        raise ValueError("延迟样本必须是非空的正整数纳秒列表")
    ordered = sorted(values)

    def percentile(percent):
        return ordered[(len(ordered) * percent + 99) // 100 - 1]

    p50, p95 = percentile(50), percentile(95)
    return {
        "samples": len(values),
        "min_ns": ordered[0],
        "p50_ns": p50,
        "p95_ns": p95,
        "max_ns": ordered[-1],
        "p50_ms": str(Decimal(p50) / 1_000_000),
        "p95_ms": str(Decimal(p95) / 1_000_000),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    source = json.loads(args.input.read_text(encoding="utf-8"))
    rows = [
        {"operation": operation, **summarize([r[f"{operation}_ns"] for r in source["samples"]])}
        for operation in ("create", "approve", "read")
    ]
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "latency.json").write_text(
        json.dumps(
            {
                "definition": "nearest-rank; all samples; ns; no excluded warmup",
                "rows": rows,
                "scope": source["transport"],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    with (args.output / "latency.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps(rows))


if __name__ == "__main__":
    main()
