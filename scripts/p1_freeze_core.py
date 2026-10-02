"""用独立 DOM 收集器封存 P1 文档/预期来源表；不导入生产解析或分类代码。"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.request
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path

from p1_fetch_samples import UA

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "backend/var/samples"
FIXTURES = ROOT / "backend/tests/fixtures/p1"


def compact(value: str) -> str:
    return "".join(value.split()).casefold()


class SourceTables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.tables = []
        self.ordinal = 0
        self.context = ""

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            if self.stack:
                self.stack[-1]["nested"] = True
            self.stack.append(
                {
                    "ordinal": self.ordinal,
                    "text": [],
                    "nested": False,
                    "context": self.context[-2000:],
                    "rows": 0,
                }
            )
            self.ordinal += 1
        if tag == "tr" and self.stack:
            self.stack[-1]["rows"] += 1

    def handle_endtag(self, tag):
        if tag == "table" and self.stack:
            self.tables.append(self.stack.pop())

    def handle_data(self, data):
        if self.stack:
            self.stack[-1]["text"].append(data)
        else:
            self.context = (self.context + " " + data)[-4000:]


def expected_tables(source: str) -> list[dict]:
    collector = SourceTables()
    collector.feed(source)
    candidates = {kind: [] for kind in ("balance_sheet", "income_statement", "cash_flow")}
    for table in collector.tables:
        if table["nested"] or table["rows"] < 10:
            continue
        text = compact(" ".join(table["text"]))
        context = compact(table["context"])
        cash = ("operatingactivities" in text and "investingactivities" in text) or (
            "netcashfromoperations" in text and "netcashusedininvesting" in text
        )
        balance = "totalassets" in text and any(
            label in text
            for label in (
                "totalliabilities",
                "stockholders",
                "shareholders",
                "mezzanineequity",
            )
        )
        income = (
            not cash
            and not balance
            and ("netincome" in text or "netearnings" in text)
            and any(label in text for label in ("revenue", "netsales"))
        )
        for kind, hit, title in (
            ("balance_sheet", balance, r"(?:consolidated)?balancesheets?"),
            (
                "income_statement",
                income,
                r"(?:consolidated)?statementsof(?:income|operations|earnings)",
            ),
            ("cash_flow", cash, r"(?:consolidated)?statementsofcashflows"),
        ):
            if hit:
                # 语义来源标签 + 原表前标题，独立于待测的 P1 分类/表头规则。
                nearest = list(re.finditer(title, context))
                score = (
                    3
                    if nearest and nearest[-1].end() >= len(context) - 50
                    else 2
                    if re.search(title, text[:500])
                    else 0,
                    table["rows"],
                )
                candidates[kind].append((score, table))
    result = []
    for kind, options in candidates.items():
        if not options:
            raise ValueError(f"独立来源收集器没有找到预期 {kind}；不能用生产结果补分母")
        _, chosen = max(options, key=lambda item: item[0])
        result.append(
            {
                "statement_kind": kind,
                "ordinal": chosen["ordinal"],
                "source_rows": chosen["rows"],
                "source_text_excerpt": " ".join(chosen["text"])[:500],
                "preceding_context_excerpt": chosen["context"][-500:],
            }
        )
    return result


def archive_url(key: str, source: str) -> str:
    cik_match = re.search(
        r'name=["\']dei:EntityCentralIndexKey["\'][^>]*>(\d+)', source, re.IGNORECASE
    )
    period_tag = re.search(
        r'<ix:nonNumeric\b[^>]*name=["\']dei:DocumentPeriodEndDate["\'][^>]*>',
        source,
        re.IGNORECASE,
    )
    reference = re.search(
        r'contextRef=["\']([^"\']+)', period_tag[0] if period_tag else "", re.IGNORECASE
    )
    context = re.search(
        r'<xbrli:context\b[^>]*id=["\']'
        + re.escape(reference[1] if reference else "")
        + r'["\'][^>]*>(.*?)</xbrli:context>',
        source,
        re.IGNORECASE | re.DOTALL,
    )
    period_match = re.search(
        r"<xbrli:(?:endDate|instant)>\s*(\d{4}-\d{2}-\d{2})",
        context[1] if context else "",
        re.IGNORECASE,
    )
    if not cik_match or not period_match:
        raise ValueError(f"{key} 缺少可核实的 filing metadata")
    cik = int(cik_match.group(1))
    period = period_match.group(1).strip()
    cache = SAMPLES / "edgar_index" / f"{key}.json"
    if cache.exists():
        metadata = json.loads(cache.read_text(encoding="utf-8"))
    else:
        request = urllib.request.Request(
            f"https://data.sec.gov/submissions/CIK{cik:010d}.json",
            headers={"User-Agent": UA},
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            metadata = json.load(response)
    recent = metadata["filings"]["recent"]
    for index, report_date in enumerate(recent["reportDate"]):
        if report_date == period and recent["form"][index] in {"10-K", "20-F"}:
            accession = recent["accessionNumber"][index].replace("-", "")
            document = recent["primaryDocument"][index]
            return f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession}/{document}"
    raise ValueError(f"{key} 的报告期不在元数据年报列表中")


def main() -> int:
    frozen = FIXTURES / "core-v1.json"
    if frozen.exists():
        manifest = json.loads(frozen.read_bytes())
        for item in manifest["documents"]:
            if hashlib.sha256((ROOT / item["path"]).read_bytes()).hexdigest() != item["sha256"]:
                raise ValueError("已有冻结输入 hash 不一致，禁止自动换样本")
        print(
            json.dumps(
                {
                    "already_frozen": str(frozen),
                    "sha256": hashlib.sha256(frozen.read_bytes()).hexdigest(),
                }
            )
        )
        return 0
    documents = []
    for key in ("aapl", "baba", "jpm", "msft", "tsla", "amzn", "gs"):
        directory = "html-new" if key in {"amzn", "gs"} else "html"
        path = SAMPLES / directory / f"{key}-{'20f' if key == 'baba' else '10k'}.htm"
        data = path.read_bytes()
        source = data.decode("utf-8-sig")
        documents.append(
            {
                "key": key,
                "path": str(path.relative_to(ROOT)).replace("\\", "/"),
                "sha256": hashlib.sha256(data).hexdigest(),
                "source_url": archive_url(key, source),
                "source_kind": "html_filing",
                "split": "development",
                "expected_tables": expected_tables(source),
            }
        )
    holdout = json.loads((FIXTURES / "holdout-v1.json").read_text(encoding="utf-8"))
    for item in holdout["documents"]:
        path = ROOT / item["path"]
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ValueError("holdout hash 不一致")
        documents.append(
            {
                **item,
                "source_kind": "html_filing",
                "expected_tables": expected_tables(data.decode("utf-8-sig")),
            }
        )
    uploads = json.loads((FIXTURES / "upload-cases-v1.json").read_text(encoding="utf-8"))["cases"]
    for ticker in ("000001", "600519", "601318"):
        path = SAMPLES / f"a-share/{ticker}-annual.pdf"
        source = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        if hashlib.sha256(path.read_bytes()).hexdigest() != source["sha256"]:
            raise ValueError("完整 PDF hash 不一致")
        documents.append(
            {
                "key": ticker,
                "path": str(path.relative_to(ROOT)).replace("\\", "/"),
                "sha256": source["sha256"],
                "source_url": source["source_url"],
                "source_kind": "native_pdf",
                "split": "development",
                "cell_gold": f"backend/tests/fixtures/p2/{ticker}-annual-financials.json",
                "variants": [case for case in uploads if case["source_sha256"] == source["sha256"]],
            }
        )
    manifest = {
        "name": "p1-core-v1",
        "annotation_revision": 3,
        "annotation_revision_note": (
            "原报告与拆分未变；按来源附近标题修订 JPM 摘要/主表混淆及 AMZN 注释/主表混淆；"
            "保留 core-v1.initial.json 和 core-v1.revision2.json 及失败记录"
        ),
        "frozen_at": datetime.now(UTC).isoformat(),
        "document_split_unit": "原报告；表、页、受控扫描变体跟随父文档，不另算独立 holdout 文档",
        "holdout_policy": "封存后不据 holdout 失败调参或换样本；失败保留，本轮不追认旧缓存为未见",
        "header_denominators": {
            "classified": "主路径已分类表：数据数值列（>=2值）至少一列有 header_path",
            "other_multi_numeric": "主路径 OTHER 表：至少两列各含 >=2 数值；至少一列有 header_path",
        },
        "pdf_quality_gold": "backend/tests/fixtures/p1/pdf-review-candidates-v1.json",
        "pdf_quality_gold_sha256": hashlib.sha256(
            (FIXTURES / "pdf-review-candidates-v1.json").read_bytes()
        ).hexdigest(),
        "documents": documents,
    }
    path = FIXTURES / "core-v1.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
