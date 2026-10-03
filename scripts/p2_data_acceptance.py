"""现有 P2 数据验收：原文完整性、主体报告期、hash、重复与消费历史。"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from datetime import UTC, date, datetime
from html.parser import HTMLParser
from io import TextIOWrapper
from pathlib import Path
from typing import Any, cast
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import pymupdf as fitz


class IdentityReader(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.fields: dict[str, set[str]] = {}
        self.current: tuple[str, str] | None = None
        self.parts: list[str] = []
        self.depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.current:
            self.depth += tag == self.current[0]
            return
        name = (dict(attrs).get("name") or "").split(":")[-1]
        if name in {"EntityCentralIndexKey", "DocumentPeriodEndDate", "DocumentType"}:
            self.current = (tag, name)
            self.parts = []
            self.depth = 1

    def handle_data(self, data: str) -> None:
        if self.current:
            self.parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self.current and self.current[0] == tag:
            self.depth -= 1
            if self.depth:
                return
            self.fields.setdefault(self.current[1], set()).add("".join(self.parts).strip())
            self.current = None


def dei_date(raw: str) -> str:
    normalized = " ".join(raw.replace(",", " ").split())
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", normalized):
        return date.fromisoformat(normalized).isoformat()
    match = re.fullmatch(r"([A-Za-z]+) (\d{1,2}) (\d{4})", normalized)
    months = (
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    )
    canonical_months = tuple(month.lower() for month in months)
    if match and match[1].lower() in canonical_months:
        month_index = canonical_months.index(match[1].lower()) + 1
        return date(int(match[3]), month_index, int(match[2])).isoformat()
    raise ValueError("原文 DEI 日期格式不能确定性归一")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def html_identity(data: bytes) -> dict:
    document = IdentityReader()
    document.feed(data.decode("utf-8"))
    fields = document.fields
    if any(
        len(fields.get(k, ())) != 1
        for k in ("EntityCentralIndexKey", "DocumentPeriodEndDate", "DocumentType")
    ):
        raise ValueError("原文 DEI 主体/期末/报告类型缺失或不唯一")
    return {
        "entity_key": str(int(next(iter(fields["EntityCentralIndexKey"])))),
        "report_end": dei_date(next(iter(fields["DocumentPeriodEndDate"]))),
        "report_end_display": next(iter(fields["DocumentPeriodEndDate"])),
        "report_type": next(iter(fields["DocumentType"])),
    }


def read_json(path: Path) -> Any:
    return json.loads(path.read_bytes())


def inventory(root: Path) -> dict:
    samples = root / "backend/var/samples"
    core = read_json(root / "backend/tests/fixtures/p1/core-v1.json")
    core_by_path = {d["path"]: d for d in core["documents"]}
    consumed_path = root / "backend/tests/fixtures/p1/holdout-consumption-v1.json"
    consumed = read_json(consumed_path)["documents"] if consumed_path.exists() else {}
    consumed_hashes = {
        d["first_result"]["sha256"]: d["first_consumed_at"] for d in consumed.values()
    }
    records, errors, duplicates = [], [], []
    for directory in ("html", "html-new", "holdout", "p1-unseen"):
        for path in sorted((samples / directory).glob("*.htm")):
            relative = path.relative_to(root).as_posix()
            raw = path.read_bytes()
            sidecar = path.with_suffix(".json")
            metadata = read_json(sidecar) if sidecar.exists() else core_by_path.get(relative, {})
            try:
                identity = html_identity(raw)
                source_url = metadata.get("source_url", "")
                if urlparse(source_url).hostname != "www.sec.gov":
                    raise ValueError("缺少官方 SEC 原报告 URL")
                cik = re.search(r"/edgar/data/(\d+)/", source_url)
                if cik is None or str(int(cik[1])) != identity["entity_key"]:
                    raise ValueError("SEC URL 主体与原文 DEI 不一致")
                if metadata.get("cik") and str(int(metadata["cik"])) != identity["entity_key"]:
                    raise ValueError("sidecar 主体与原文不一致")
                if metadata.get("report_end") and metadata["report_end"] != identity["report_end"]:
                    raise ValueError("sidecar 期末与原文不一致")
                if metadata.get("sha256") and metadata["sha256"] != sha(raw):
                    raise ValueError("冻结 hash 与原文件不同")
                if identity["report_type"] not in {"10-K", "20-F"}:
                    raise ValueError("原文不是年度报告")
                if directory == "p1-unseen" and sha(raw) not in consumed_hashes:
                    raise ValueError("P1 新样本缺少匹配原文 hash 的消费记录，不能确认为已验旧样本")
                evidence = (
                    "docs/reviews/2026-09-28-p2-authority-period-evaluation.md"
                    if directory in {"html", "html-new", "holdout"}
                    else "backend/tests/fixtures/p1/holdout-consumption-v1.json"
                )
                records.append(
                    {
                        "path": relative,
                        "market": "SEC",
                        **identity,
                        "sha256": sha(raw),
                        "bytes": len(raw),
                        "source_url": source_url,
                        "source_kind": "html_filing",
                        "previously_consumed": True,
                        "consumption_evidence": evidence,
                        "declared_hash_present": "sha256" in metadata,
                        "download_sidecar_split": metadata.get("split"),
                        "download_sidecar_consumed": metadata.get("production_parser_consumed"),
                        "first_consumed_at": consumed_hashes.get(sha(raw)),
                    }
                )
            except (ValueError, TypeError, KeyError) as exc:
                errors.append({"path": relative, "reason": str(exc)})
    for path in sorted((samples / "a-share").glob("*-annual.pdf")):
        relative = path.relative_to(root).as_posix()
        sidecar = path.with_suffix(".json")
        try:
            metadata = read_json(sidecar)
            raw = path.read_bytes()
            if sha(raw) != metadata["sha256"]:
                raise ValueError("下载 sidecar hash 与 PDF 不同")
            if urlparse(metadata["source_url"]).hostname != "static.cninfo.com.cn":
                raise ValueError("缺少巨潮官方原文来源 URL")
            year, stock = int(metadata["report_year"]), metadata["stock"]
            if not re.fullmatch(r"\d{6}", stock) or not (1990 <= year <= 2100):
                raise ValueError("非法主体或报告年度")
            if not path.name.startswith(stock + "-"):
                raise ValueError("归档文件名与 sidecar 股票代码不同")
            with fitz.open(stream=raw, filetype="pdf") as document:
                if document.needs_pass or document.is_repaired or not len(document):
                    raise ValueError("PDF 需密码/修复或没有页面")
                opening = "".join(
                    page.get_text() for page in document.pages(0, min(4, len(document)))
                )
                compact = re.sub(r"\s+", "", opening)
                if str(year) not in compact or "年度报告" not in compact:
                    raise ValueError("PDF 封面不能验证所声明的年度年报")
                if re.sub(r"\s+", "", metadata["company"]) not in compact:
                    raise ValueError("PDF 前页不能验证 sidecar 所声明的公司")
                pages = len(document)
            records.append(
                {
                    "path": relative,
                    "market": "A_SHARE",
                    "entity_key": stock,
                    "report_end": f"{year}-12-31",
                    "report_type": "annual",
                    "source_kind": "native_pdf",
                    "sha256": sha(raw),
                    "bytes": len(raw),
                    "source_url": metadata["source_url"],
                    "company": metadata["company"],
                    "pages": pages,
                    "previously_consumed": True,
                    "declared_hash_present": True,
                    "consumption_evidence": "docs/reviews/2026-09-29-p2-code-continuation.md",
                }
            )
        except (ValueError, TypeError, KeyError, OSError, RuntimeError) as exc:
            errors.append({"path": relative, "reason": str(exc)})
    grouped: dict[tuple[str, str, str], dict] = {}
    for record in records:
        key = (record["market"], record["entity_key"], record["report_end"])
        if key in grouped:
            duplicates.append(
                {
                    "identity": list(key),
                    "paths": [grouped[key]["path"], record["path"]],
                    "same_bytes": grouped[key]["sha256"] == record["sha256"],
                }
            )
        else:
            grouped[key] = record
    unique = list(grouped.values())
    return {
        "schema_version": "p2-data-inventory-v1",
        "records": records,
        "duplicates": duplicates,
        "errors": errors,
        "counts": {
            "archived_source_files": len(records) + len(errors),
            "source_files": len(records),
            "unique_reports": len(unique),
            "markets": dict(Counter(r["market"] for r in unique)),
            "unseen_holdout": sum(not r["previously_consumed"] for r in unique),
            "without_prior_byte_hash": sum(not r["declared_hash_present"] for r in unique),
        },
        "scope": "SEC HTML/A股 PDF 年报；季度、港股与 PDF 孪生件单列，不凑核心原报告数",
        "human_approval": "未制作 P2 事实人工审批",
        "data_readiness": "incomplete",
        "integrity_status": "failed" if errors else "passed",
    }


def write_report(out: Path, result: dict, stamp: str, head: str) -> None:
    (out / "inventory.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    lines = [
        "# P2 归档年报数据验收",
        "",
        "## 运行记录",
        "",
        "| 日期 | 代码版本 | 策略或配置 | 一句话结论 |",
        "|---|---|---|---|",
        f"| {stamp} | `{head}` + 数据验收脚本 | 只读原文、metadata与消费历史 | "
        f"完整性 {result['integrity_status']}；核心准备度 incomplete |",
        "",
        "## 汇总",
        "",
        "```json",
        json.dumps(
            {k: v for k, v in result.items() if k != "records"}, ensure_ascii=False, indent=2
        ),
        "```",
        "",
        "## 原报告清单",
        "",
        "| 文件 | 市场 | 主体 | 期末 | SHA256 | 已消费 |",
        "|---|---|---|---|---|---|",
    ]
    for row in result["records"]:
        lines.append(
            "| "
            + " | ".join(
                str(row[k])
                for k in (
                    "path",
                    "market",
                    "entity_key",
                    "report_end",
                    "sha256",
                    "previously_consumed",
                )
            )
            + " |"
        )
    lines.extend(
        [
            "",
            "没有既存 hash 的旧 sidecar 只能核对本次原文身份，不能倒推下载当时字节未变。",
            "P1 holdout 已有消费记录；旧 samples/holdout 已进入 P2 评测。"
            "两者均不能作为当前未见保留集。",
            "",
        ]
    )
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=False)
    result = inventory(ROOT)
    stamp = datetime.now(UTC).isoformat()
    head = (
        subprocess.check_output([shutil.which("git") or "git", "rev-parse", "HEAD"], cwd=ROOT)
        .decode()
        .strip()
    )
    write_report(args.out_dir, result, stamp, head)
    print(json.dumps({k: v for k, v in result.items() if k != "records"}, ensure_ascii=False))
    print("逐报告记录：" + str((args.out_dir / "report.md").resolve()))
    return 1 if result["errors"] else 2


if __name__ == "__main__":
    cast(TextIOWrapper, sys.stdout).reconfigure(encoding="utf-8")
    raise SystemExit(main())
