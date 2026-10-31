"""同一开发原件的只读旧新事实对照；不充作独立新样本 WF-2 收益验收。"""

import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.facts.production import producer_digest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


def read_snapshot(private, expected):
    resources = json.loads((ROOT / private / "resources.json").read_bytes())
    engine = create_engine(
        make_url(resources["reader_url"]).set(drivername="postgresql+psycopg"),
        hide_parameters=True,
    )
    try:
        with engine.connect() as conn:
            identity = conn.execute(
                text(
                    "SELECT current_database(),current_user,current_setting('transaction_read_only')"
                )
            ).one()
            assert tuple(identity) == (
                resources["database"],
                resources["reader_role"],
                "on",
            )
            jobs = conn.execute(
                text(
                    "SELECT d.file_hash,j.producer_sha256,j.status FROM documents d JOIN fact_production_jobs j ON j.doc_id=d.doc_id JOIN entities e ON e.entity_id=j.entity_id WHERE e.cik='789019'"
                )
            ).all()
            assert len(jobs) == 1 and tuple(jobs[0]) == (
                "e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5",
                expected,
                "succeeded",
            )
            rows = conn.execute(
                text(
                    "SELECT f.metric_code,f.period_type,f.period_start,f.period_end,f.scope,f.unit,f.scale,f.currency,f.value_num,f.source_authority,f.source_table_ordinal,f.source_row,f.source_col FROM facts f JOIN entities e ON e.entity_id=f.entity_id WHERE e.cik='789019' AND f.superseded_by IS NULL"
                )
            ).all()
            return {
                tuple(str(v) if v is not None else None for v in row[:8]): tuple(
                    str(v) for v in row[8:]
                )
                for row in rows
            }
    finally:
        engine.dispose()


def main():
    output = BASE / "development-gain.json"
    assert not output.exists()
    code = producer_digest()
    before = read_snapshot(
        "backend/var/other-b1-regions-20261031/database-final",
        "7b98e8f74fde5a5ba5100e8bf1d63d18885d981cb9a5b38da6d21b688077eba9",
    )
    after = read_snapshot("backend/var/other-b2-20261031/database", code)
    removed = [list(k) for k in before if k not in after]
    changed = [list(k) for k in before if k in after and before[k] != after[k]]
    gains = [
        {"identity": list(k), "value_authority_source_cell": list(after[k])}
        for k in after
        if k not in before
    ]
    assert not removed and not changed
    assert len(gains) == 2 and all(
        r["identity"][0] == "deferred_revenue_total" for r in gains
    )
    assert code == producer_digest()
    result = {
        "app_sha256": code,
        "scope": "Previously exposed MSFT development original; same source hash, read-only old/new QA databases, no primary deletions. Does not satisfy independent new-source WF-2 business qualification.",
        "before_active": len(before),
        "after_active": len(after),
        "old_identities_and_values_and_authorities_and_cells_retained": True,
        "removed": removed,
        "changed": changed,
        "net_new": gains,
        "net_new_count": len(gains),
        "wf2_independent_business_gain_proven": False,
    }
    output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(
        {
            "before_active": len(before),
            "after_active": len(after),
            "development_original_net_new": len(gains),
            "old_facts_retained": True,
        }
    )


if __name__ == "__main__":
    main()
