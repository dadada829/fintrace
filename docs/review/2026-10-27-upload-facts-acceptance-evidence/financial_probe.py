"""只读回查固定开发原件中自动写入事实的财务语义。"""

import hashlib
import json
import re
import sys
from decimal import Decimal
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
import psycopg
from app.facts.production import producer_digest
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url

BASE = Path(__file__).resolve().parent
PRIVATE = ROOT / "backend/var/upload-facts-20261026"
resources = json.loads((PRIVATE / "resources.json").read_bytes())
old = ROOT / "docs/review/2026-10-26-upload-facts-app-evidence"
receipts = json.loads((old / "application-results.json").read_bytes())
assert (
    producer_digest()
    == json.loads((old / "summary.json").read_bytes())["producer_app_sha256"]
)
url = make_url(resources["reader_url"])
assert (
    url.database == resources["database"] and url.username == resources["reader_role"]
)
with psycopg.connect(
    url.set(drivername="postgresql").render_as_string(hide_password=False),
    row_factory=dict_row,
) as conn:
    identity = conn.execute(
        "SELECT current_user,current_database(),has_table_privilege(current_user,'facts','INSERT') AS can_insert"
    ).fetchone()
    assert not identity["can_insert"]
    facts = conn.execute(
        """SELECT f.metric_code,f.value_num::text,f.period_type,f.period_precision,f.period_start,f.period_end,f.scope,f.scale,f.currency,f.xbrl_agreement,f.source_row,f.source_col,t.ordinal,t.title,t.statement_kind,t.table_id FROM facts f JOIN table_cells tc ON tc.cell_id=f.source_cell_id JOIN tables t ON t.table_id=tc.table_id WHERE t.doc_id=%s AND f.superseded_by IS NULL AND f.metric_code IN ('net_income','total_revenue','total_assets','cost_of_revenue') AND f.period_end='2025-12-31' ORDER BY f.metric_code""",
        (receipts[0]["ingestion"]["doc_id"],),
    ).fetchall()
    for f in facts:
        rows = conn.execute(
            "SELECT row_idx,col_idx,raw_text FROM table_cells WHERE table_id=%s AND row_idx BETWEEN %s AND %s ORDER BY row_idx,col_idx",
            (f["table_id"], max(0, f["source_row"] - 1), f["source_row"] + 1),
        ).fetchall()
        f["source_rows"] = rows
cvx = receipts[0]
raw = (ROOT / cvx["path"]).read_bytes()
assert hashlib.sha256(raw).hexdigest() == cvx["sha256"]
text = raw.decode("utf-8")
clean = lambda x: " ".join(unescape(re.sub(r"<[^>]+>", " ", x)).split())
attrs = lambda x: dict(re.findall(r'([\w:]+)="([^"]*)"', x))
concepts = []
for m in re.finditer(
    r"<ix:nonFraction\b([^>]*)>(.*?)</ix:nonFraction>", text, re.IGNORECASE | re.DOTALL
):
    a = attrs(m[1])
    value = clean(m[2])
    concept = a.get("name", "")
    if concept.lower() not in {
        "us-gaap:profitloss",
        "us-gaap:netincomeloss",
        "us-gaap:netincomeavailabletocommonstockholdersbasic",
        "us-gaap:revenues",
        "us-gaap:costofrevenue",
        "us-gaap:revenuefromcontractwithcustomerexcludingassessedtax",
    } or value.replace(",", "") not in {"40967", "12485", "189031", "18419"}:
        continue
    ref = a.get("contextRef")
    ctx = re.search(
        r'<xbrli:context\b[^>]*id="'
        + re.escape(ref or "")
        + r'"[^>]*>(.*?)</xbrli:context>',
        text,
        re.DOTALL | re.IGNORECASE,
    )
    start = text.rfind("<tr", 0, m.start())
    end = text.find("</tr>", m.end())
    concepts.append(
        {
            "concept": concept,
            "value": value,
            "contextref": ref,
            "scale": a.get("scale"),
            "context": clean(ctx[1]) if ctx else None,
            "row": clean(text[start:end]),
        }
    )
original_sections = []
for value in ("40,967", "46,873", "12,485"):
    match = re.search(">" + re.escape(value) + "<", text)
    start = text.rfind("<table", 0, match.start())
    end = text.find("</table>", match.end())
    original_sections.append(
        {
            "value": value,
            "preceding_text": clean(text[max(0, start - 30000) : start])[-2200:],
            "table_text": clean(text[start:end])[:5000],
        }
    )
annual = [
    f
    for f in facts
    if f["metric_code"] == "net_income" and str(f["period_start"]) == "2025-01-01"
]
quarter = [
    f for f in facts if f["metric_code"] == "total_revenue" and f["ordinal"] == 142
]
assert len(annual) == len(quarter) == 1
checks = {
    "annual_net_income_matches_original_consolidated_profitloss": Decimal(
        annual[0]["value_num"]
    )
    == Decimal(12485),
    "quarterly_revenue_has_explicit_q4_start": str(quarter[0]["period_start"])
    == "2025-10-01",
}
result = {
    "financial_checks": checks,
    "candidate_sha256": producer_digest(),
    "reader_identity": identity,
    "source_sha256": cvx["sha256"],
    "stored_facts": facts,
    "original_inline_concepts": concepts,
    "original_sections": original_sections,
}
(BASE / "financial-probe.json").write_text(
    json.dumps(result, default=str, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8",
)
for f in facts:
    print(
        f["metric_code"],
        f["value_num"],
        f["period_type"],
        f["period_start"],
        f["scope"],
        f["ordinal"],
        str(f["title"])[:100],
    )
for c in concepts:
    print(c["concept"], c["value"], c["contextref"], c["context"], c["row"][:180])
