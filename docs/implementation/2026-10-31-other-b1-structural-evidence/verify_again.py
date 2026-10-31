"""同候选独立 reader 复查，不重传、不写业务表、不覆盖原收据。"""

import asyncio
import json
import shutil
import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
from scripts import other_table_generalization_database as database


def main():
    out = BASE / "database"
    result = json.loads((out / "result.json").read_bytes())
    assert result["status"] == "passed"
    repeat = out / "read-only-repeat"
    if repeat.exists():
        raise ValueError("复查不可覆盖原证据")
    repeat.mkdir()
    shutil.copyfile(out / "uploads.json", repeat / "uploads.json")
    documents = json.loads((out / "documents.json").read_bytes())["documents"]
    resources = json.loads(
        (ROOT / "backend/var/other-b1-structural-20261031/database/resources.json").read_bytes()
    )
    database.OUT = repeat
    asyncio.run(database.verify(resources, documents))
    original = json.loads((out / "reference-cells.json").read_bytes())
    repeated = json.loads((repeat / "reference-cells.json").read_bytes())
    assert original == repeated
    engine = create_engine(
        make_url(resources["reader_url"]).set(drivername="postgresql+psycopg"),
        hide_parameters=True,
    )
    try:
        with engine.connect() as connection:
            counts = dict(
                connection.execute(
                    text(
                        "SELECT count(*) AS total_facts, "
                        "count(*) FILTER (WHERE superseded_by IS NULL) AS active_facts "
                        "FROM facts"
                    )
                ).mappings().one()
            )
        assert counts["total_facts"] == result["final"]["counts"]["facts"]
        (out / "fact-counts.json").write_text(
            json.dumps(counts, indent=2) + "\n", encoding="utf8"
        )
    finally:
        engine.dispose()
    print("第二次受限只读复查一致")


if __name__ == "__main__":
    main()
