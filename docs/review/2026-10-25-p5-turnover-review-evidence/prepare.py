"""固定五个既有周转案例，重新核验原件源格并准备空白独立复核卡。"""

# ruff: noqa: E402
from __future__ import annotations

import argparse
import hashlib
import json
import re
import socket
import sys
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIVATE = ROOT / "backend/var/p5-turnover-review-20261025"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from scripts.p3_public_corpus import inventory
from scripts.p5_prepare_turnover_review import parsed_tables, source_cell

from app.ingest.layout import html_blocks

PACKET = ROOT / "docs/evaluation/p5/development-expansion-v3"
EXPOSURE = (
    ROOT / "docs/review/2026-10-25-p5-r10-comparability-evidence/dataset-with-comparability.json"
)
GOLD = ROOT / "docs/review/2026-10-25-p5-r06-r12-review-evidence/combined-development-gold.json"
FIXED = [
    ("K1", "Microsoft", "R07"),
    ("K2", "Microsoft", "R07"),
    ("K10", "Walmart", "R08"),
    ("K11", "Walmart", "R08"),
    ("J7", "Oracle", "R07"),
]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n").encode()


def write_new(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("既有证据不一致，禁止覆盖")
    else:
        with path.open("xb") as stream:
            stream.write(raw)


def historical():
    rows, sources = [], {}
    for name in ("r07-r08-history-v1", "r07-r08-turnover-v1"):
        directory = PACKET / "batches" / name
        rows.extend(json.loads((directory / "cases.json").read_bytes()))
        for source in json.loads((directory / "sources.json").read_bytes()):
            sources[source["source_sha256"]] = source
    chosen = []
    for old_id, issuer, rule in FIXED:
        row = next(c for c in rows if c["display_id"] == old_id)
        if row["rule_code"] != rule:
            raise ValueError("案例规则不符")
        chosen.append((issuer, row))
    return chosen, sources


def walk_cells(row):
    for cell in row["source_cells"].values():
        yield cell
        yield from cell.get("corroborating_cells", [])


def freeze():
    chosen, supplements = historical()
    public, registry = inventory()
    protected = {
        d.entity_key
        for d in registry.roster.documents
        if registry.index()[d.document_id].split == "holdout"
    }
    public = {s.document.source_sha256: s for s in public}
    exposed = {d["file_sha256"]: d for d in json.loads(EXPOSURE.read_bytes())["documents"]}
    digests = {c["source_sha256"] for _, r in chosen for c in walk_cells(r)}
    digests.update(r["source_sha256"] for _, r in chosen)
    records = []
    for digest in sorted(digests):
        source = supplements.get(digest)
        if source is None:
            obj = public[digest]
            source = {
                "source_id": obj.document.document_id,
                "entity_key": obj.document.entity_key,
                "source_url": obj.document.source_url,
                "source_sha256": digest,
                "local_path": obj.path.relative_to(ROOT).as_posix(),
                "bytes": obj.path.stat().st_size,
            }
        exposure = exposed.get(digest)
        if (
            source["entity_key"] in protected
            or exposure is None
            or not exposure["content_exposed"]
            or exposure["split"] != "dev"
        ):
            raise ValueError("保护或曝光资格不符，不读取原件")
        records.append(source | {"exposure_doc_id": exposure["doc_id"]})
    known = {r["case_id"] for r in json.loads(GOLD.read_bytes())}
    review_paths = sorted((PACKET / "reviews").glob("round-*/review.json"))
    for path in review_paths:
        rows = json.loads(path.read_bytes())
        known.update(r["case_id"] for r in (rows if isinstance(rows, list) else [rows]))
    if any(row["case_id"] in known for _, row in chosen):
        raise ValueError("已有本人判断，不重复提问")
    paths = [
        EXPOSURE,
        GOLD,
        *review_paths,
        *(
            PACKET / "batches" / name / file
            for name in ("r07-r08-history-v1", "r07-r08-turnover-v1")
            for file in ("cases.json", "sources.json")
        ),
    ]
    value = {
        "producer_commit": "7377273",
        "fixed_cases": FIXED,
        "case_ids": [r["case_id"] for _, r in chosen],
        "sources": records,
        "protected_overlap": 0,
        "already_reviewed_overlap": 0,
        "bindings": {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in paths},
    }
    write_new(BASE / "input-manifest.json", encoded(value))
    return value


def load_raw(manifest):
    for relative, digest in manifest["bindings"].items():
        if sha((ROOT / relative).read_bytes()) != digest:
            raise ValueError("冻结输入变化")
    raws = {}
    for source in manifest["sources"]:
        path = (ROOT / source["local_path"]).resolve(strict=True)
        if not path.is_relative_to((ROOT / "backend/var").resolve()):
            raise ValueError("原件路径越界")
        raw = path.read_bytes()
        if len(raw) != source["bytes"] or sha(raw) != source["source_sha256"]:
            raise ValueError("原件字节不符")
        raws[source["source_sha256"]] = raw
    return raws


def calculation(row):
    cells = row["source_cells"]
    periods = [row["prior_period"], row["period"]]
    starts, ends = (
        [date.fromisoformat(p["start"]) for p in periods],
        [date.fromisoformat(p["end"]) for p in periods],
    )
    days = [(end - start).days + 1 for start, end in zip(starts, ends, strict=True)]
    if (
        ends[0] + timedelta(days=1) != starts[1]
        or abs(days[0] - days[1]) > 1
        or not all(360 <= d <= 371 for d in days)
    ):
        raise ValueError("完整年度连续性或一天容差不符")
    dates = [str(starts[0] - timedelta(days=1)), str(ends[0]), str(ends[1])]
    balance_keys = ["prior_opening", "shared_balance", "current_closing"]
    for key, end in zip(balance_keys, dates, strict=True):
        if cells[key]["period"] != {"kind": "point_in_time", "start": None, "end": end}:
            raise ValueError("三时点余额不符")
    for key, period in zip(("prior_amount", "current_amount"), periods, strict=True):
        if cells[key]["period"] != period:
            raise ValueError("年度分母不符")
    amounts = [
        Fraction(cells[key]["value"]) for key in (*balance_keys, "prior_amount", "current_amount")
    ]
    if any(v <= 0 for v in amounts):
        raise ValueError("金额须为正")
    prior = (amounts[0] + amounts[1]) * days[0] / (2 * amounts[3])
    current = (amounts[1] + amounts[2]) * days[1] / (2 * amounts[4])
    with localcontext() as context:
        context.prec = 28
        decimal = [
            Decimal(cells[key]["value"])
            for key in (*balance_keys, "prior_amount", "current_amount")
        ]
        # 原工程公式的运算顺序。
        sequential = [
            ((decimal[i] + decimal[i + 1]) / 2) / decimal[i + 3] * days[i] for i in (0, 1)
        ]
        if any(
            str(v) != row[key]
            for v, key in zip(
                sequential, ("prior_turnover_days", "current_turnover_days"), strict=True
            )
        ):
            raise ValueError("旧算式与真实金额重放不符")
        delta = sequential[1] - sequential[0]
        if str(delta) != row["days_increase"]:
            raise ValueError("增量重放不符")
        exact = current - prior
        once = Decimal(exact.numerator) / Decimal(exact.denominator)
        return {
            "actual_days": days,
            "prior_days": str(sequential[0]),
            "current_days": str(sequential[1]),
            "delta_days": str(delta),
            "exact_delta_fraction": str(exact),
            "once_rounded_delta": str(once),
            "sequential_rounding_delta": str(delta - once),
        }


def build():
    manifest = freeze()  # 资格检查和固定范围先于原件正文。
    raws = load_raw(manifest)
    selected, _ = historical()
    parsed = {digest: parsed_tables(raw) for digest, raw in raws.items()}
    verified = 0
    for _, row in selected:
        for cell in walk_cells(row):
            data = parsed[cell["source_sha256"]]
            table = next(t for t in data[0] if t.ordinal == cell["table_ordinal"])
            actual = source_cell(
                data,
                cell["source_sha256"],
                table,
                cell["row"],
                cell["col"],
                cell["period"],
                cell["concept"],
            )
            if any(actual[k] != cell[k] for k in actual):
                raise ValueError("原格、整行、整表、上下文或单位不符")
            verified += 1
    by_hash = {s["source_sha256"]: s for s in manifest["sources"]}
    cases, contexts = [], []
    for index, (issuer, row) in enumerate(selected, 1):
        case = {
            k: row[k]
            for k in (
                "case_id",
                "rule_code",
                "period",
                "prior_period",
                "denominator_metric",
                "source_cells",
            )
        }
        case.update(
            display_id=f"T{index}",
            historical_display_id=row["display_id"],
            issuer=issuer,
            calculation=calculation(row),
            proposed_label=None,
            review_actor=None,
            runtime_admitted=False,
            dependency_group=f"{issuer}:annual-turnover-overlap",
            original_case_sha256=sha(encoded(row)),
        )
        cases.append(case)
        # 每个本期原件的相关段落完整保存，不用孤立风险词代替重大性判断。
        period = row["period"]["end"]
        context_id = (
            {"Microsoft": "msft", "Walmart": "wmt", "Oracle": "orcl"}[issuer] + "-" + period[:4]
        )
        source = next(s for s in by_hash.values() if s["source_id"] == context_id)
        current_digest = source["source_sha256"]
        pattern = re.compile(
            r"inventor|markdown"
            if row["rule_code"] == "R08"
            else r"receivabl|credit loss|allowance",
            re.I,
        )
        matches = [
            {
                "ordinal": ordinal,
                "source_anchor": b.source_anchor,
                "text": b.text,
                "sha256": sha(b.text.encode()),
            }
            for ordinal, b in enumerate(html_blocks(raws[current_digest].decode("utf-8")))
            if pattern.search(b.text)
        ]
        contexts.append(
            {
                "case_id": row["case_id"],
                "current_period_end": period,
                "source": source,
                "matches": matches,
            }
        )
    write_new(BASE / "candidates.json", encoded(cases))
    write_new(PRIVATE / "context-search.json", encoded(contexts))
    write_new(
        BASE / "source-verification.json",
        encoded(
            {
                "originals": len(raws),
                "original_bytes": sum(map(len, raws.values())),
                "source_cells_including_corroboration": verified,
                "comparisons": len(cases),
                "dependency_groups": len({c["dependency_group"] for c in cases}),
                "direction_counts": dict(
                    Counter(
                        "increase" if Decimal(c["calculation"]["delta_days"]) > 0 else "decrease"
                        for c in cases
                    )
                ),
                "new_gold": 0,
                "database_writes": 0,
                "model_send_attempts": 0,
            }
        ),
    )
    sys.stdout.write(
        encoded(
            {"comparisons": len(cases), "originals": len(raws), "verified_cells": verified}
        ).decode()
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", action="store_true")
    args = parser.parse_args()
    with patch.object(socket.socket, "connect", side_effect=ValueError("本批禁止网络")):
        if args.freeze:
            freeze()
        else:
            build()
