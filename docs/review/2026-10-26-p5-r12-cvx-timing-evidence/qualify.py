"""限定同一申报：核对官方日期、文末脚本变体与实际采用的年度语境。"""

from __future__ import annotations

import html
import json
import re
import sys
from dataclasses import asdict
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch import BASE, PRIVATE, ROOT, encoded, sha, write_new

from app.ingest.layout import html_blocks
from app.ingest.parser import parse_document

PRIOR = ROOT / "docs/review/2026-10-25-p5-r06-r12-review-evidence"
FOOTER = re.compile(
    rb'(<script type="text/javascript"\s+src="/[^"\r\n]+">\s*</script>)(\s*</body>\s*</html>\s*)$',
    re.I,
)


def static_payload(raw):
    match = FOOTER.search(raw)
    if match is None:
        raise ValueError("不能证明差异仅为指定文末空脚本")
    return raw[: match.start(1)] + raw[match.end(1) :], match[1]


def variant_proof(old, current):
    left, old_footer = static_payload(old)
    right, new_footer = static_payload(current)
    if left != right:
        raise ValueError("财务正文或文末脚本以外的字节不同")
    return {
        "frozen_raw_sha256": sha(old),
        "current_raw_sha256": sha(current),
        "raw_hashes_equal": sha(old) == sha(current),
        "frozen_bytes": len(old),
        "current_bytes": len(current),
        "frozen_footer_bytes": len(old_footer),
        "current_footer_bytes": len(new_footer),
        "static_html_bytes": len(left),
        "static_html_sha256": sha(left),
        "comparison_scope": "仅用于静态HTML对照；不宣称脚本执行语义或原始字节一致，原件均不改写",
    }


def text(value):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", value)).split())


def index_field(raw, label):
    found = re.findall(
        r'<div class="infoHead">\s*'
        + re.escape(label)
        + r'\s*</div>\s*<div class="info">([^<]+)</div>',
        raw,
        re.I,
    )
    if len(found) != 1:
        raise ValueError("SEC 归档索引字段不唯一")
    return text(found[0])


def filing_metadata(index, submissions, payload_bytes):
    if str(submissions["cik"]).lstrip("0") != "93410":
        raise ValueError("主体 CIK 不符")
    recent = submissions["filings"]["recent"]
    selected = [
        i for i, value in enumerate(recent["accessionNumber"]) if value == "0000093410-26-000078"
    ]
    if len(selected) != 1:
        raise ValueError("指定 accession 不是唯一匹配")
    row = {k: v[selected[0]] for k, v in recent.items()}
    if (row["form"], row["reportDate"], row["primaryDocument"]) != (
        "10-K",
        "2025-12-31",
        "cvx-20251231.htm",
    ):
        raise ValueError("申报类型、报告期或主文档不符")
    if (
        index_field(index, "Filing Date") != row["filingDate"]
        or index_field(index, "Period of Report") != row["reportDate"]
    ):
        raise ValueError("两个官方视图的日期不一致")
    if "0000093410-26-000078" not in text(index):
        raise ValueError("索引 accession 不符")
    primary = [
        r
        for r in re.findall(r"<tr\b[^>]*>.*?</tr>", index, re.I | re.S)
        if re.search(r">cvx-20251231\.htm</a>", r)
    ]
    if len(primary) != 1:
        raise ValueError("主文档行不唯一")
    href = html.unescape(re.search(r'<a\b[^>]*href="([^"]+)"', primary[0], re.I)[1])
    if href.startswith("/ix?"):
        href = parse_qs(urlparse(href).query)["doc"][0]
    url = urljoin("https://www.sec.gov", href)
    expected = "https://www.sec.gov/Archives/edgar/data/93410/000009341026000078/cvx-20251231.htm"
    cells = [text(c) for c in re.findall(r"<td\b[^>]*>(.*?)</td>", primary[0], re.I | re.S)]
    if url != expected or cells[-2] != "10-K" or int(cells[-1]) != payload_bytes:
        raise ValueError("主文档 URL、类型或静态正文大小不符")
    disclosed = date.fromisoformat(row["filingDate"])
    if not date(2025, 12, 31) <= disclosed <= date(2026, 10, 18):
        raise ValueError("报告披露日期超出年报或既有截止范围")
    return {
        "entity_key": "93410",
        "accession": row["accessionNumber"],
        "form": row["form"],
        "source_url": url,
        "report_date": row["reportDate"],
        "source_disclosed_on": row["filingDate"],
        "available_on": row["filingDate"],
        "acceptance_timestamp_utc": row["acceptanceDateTime"],
        "index_acceptance_as_displayed": index_field(index, "Accepted"),
        "index_static_document_bytes": int(cells[-1]),
        "first_public_event_disclosure_date": None,
        "exact_issuer_adoption_date": None,
    }


def main():
    plan = json.loads((BASE / "source-plan.json").read_bytes())
    for record in json.loads((BASE / "download-receipt.json").read_bytes()):
        if (
            "sha256" not in record
            or sha((PRIVATE / record["name"]).read_bytes()) != record["sha256"]
        ):
            raise ValueError("下载失败或下载证据变化")
    old = (ROOT / "backend/var/p5-r09-research-20261024/cvx.htm").read_bytes()
    if sha(old) != plan["existing_source_sha256"] or len(old) != plan["existing_source_bytes"]:
        raise ValueError("原冻结原件发生变化")
    current = (PRIVATE / "current-original.htm").read_bytes()
    proof = variant_proof(old, current)
    metadata = filing_metadata(
        (PRIVATE / "filing-index.html").read_text(encoding="utf-8"),
        json.loads((PRIVATE / "submissions.json").read_bytes()),
        proof["static_html_bytes"],
    )
    before, after = [parse_document(raw, filename="cvx-20251231.htm") for raw in (old, current)]
    if before.tables != after.tables or before.blocks != after.blocks:
        raise ValueError("两原始字节版本的完整表格或段落解析不一致")
    proof.update(tables=len(before.tables), blocks=len(before.blocks), parser_output_equal=True)
    raw_blocks = html_blocks(old.decode("utf-8"))
    c4 = next(
        c for c in json.loads((PRIOR / "candidates.json").read_bytes()) if c["display_id"] == "C4"
    )
    adoption = next(b for b in raw_blocks if b.source_anchor == c4["source_block"]["source_anchor"])
    if (
        adoption.text != c4["source_block"]["text"]
        or sha(adoption.text.encode()) != c4["block_sha256"]
    ):
        raise ValueError("旧采用段落或意见绑定变化")
    support = [b for b in raw_blocks if "ASU 2023-09" in b.text and "2025" in b.text]
    if len(support) != 2 or not any("prospective presentation" in b.text for b in support):
        raise ValueError("本年度采用列报支持不齐")
    event = {
        "case_id": c4["case_id"],
        "event_key": c4["event_key"],
        "reporting_period": c4["period"],
        "effective_reporting_period": c4["period"],
        "timing": "effective_in_period",
        "impact_measurement": "realized",
        "source_disclosed_on": metadata["source_disclosed_on"],
        "exact_issuer_adoption_date": None,
        "first_public_event_disclosure_date": None,
        "source_sha256": plan["existing_source_sha256"],
        "source_block": asdict(adoption),
        "supporting_blocks": [asdict(b) for b in support],
        "proposed_classification": "policy_changed",
        "material_proposition_approved": False,
        "material": None,
        "receipt_issued": False,
        "impact_scope": "仅财务状况和经营结果无影响；不扩大为所有披露、现金流或其他影响均为零",
        "dependency_keys": c4["dependency_keys"],
    }
    for name, value in (
        ("filing-metadata.json", metadata),
        ("variant-proof.json", proof),
        ("event-proposal.json", event),
    ):
        write_new(BASE / name, encoded(value))
    sys.stdout.write(
        encoded(
            {
                "source_disclosed_on": metadata["source_disclosed_on"],
                "static_body_equal": True,
                "tables": proof["tables"],
                "blocks": proof["blocks"],
                "supporting_blocks": len(support),
            }
        ).decode()
    )


if __name__ == "__main__":
    main()
