#!/usr/bin/env python
"""抓 A 股正式年报与季度报告样本（P2-5 / TODO 5.1）。

数据源：巨潮资讯网公告查询 API（`www.cninfo.com.cn/new/hisAnnouncement/query`），
年度报告使用 `category_ndbg_szsh`，季度样本只取 Q1/Q3 正式报告。样本落
`backend/var/samples/a-share/`（该目录被 gitignore，样本不入库）。

抓取只是第一步：P2-5 的正文是拿这些样本跑
`scripts/p1_ingest_probe.py` / `scripts/p1_unit_inherit_verify.py` /
`scripts/p2_a_conflict_probe.py` 复测锚点词表与单位句式，见
docs/reviews/2026-09-22-p2-5-a-share-*.md（探针输出落在 var/ 下）。

复跑：

    backend/.venv/Scripts/python.exe scripts/p2_fetch_a_share.py            # 抓取年度样本
    backend/.venv/Scripts/python.exe scripts/p2_fetch_a_share.py 600519     # 指定年报股票
    backend/.venv/Scripts/python.exe scripts/p2_fetch_a_share.py --report quarterly
        --quarter 1 000001
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "backend" / "var" / "samples" / "a-share"
QUERY_URL = "https://www.cninfo.com.cn/new/hisAnnouncement/query"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) FinTrace/0.1 (research)",
    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
    "Accept": "application/json",
}

# (代码, 市场列, 公司简称, 说明)。查询前先从 topSearch 将证券代码解析为唯一 orgId，
# 再用 `stock=代码,orgId` 和报告类别筛选，避免模糊 searchkey 选中说明会或其他文档。
TARGETS: tuple[tuple[str, str, str, str], ...] = (
    ("600519", "sse", "贵州茅台", "沪市·贵州茅台"),
    ("000001", "szse", "平安银行", "深市·平安银行"),
    ("601318", "sse", "中国平安", "沪市·保险·中国平安"),
    ("600036", "sse", "招商银行", "沪市·银行·招商银行"),
    ("000333", "szse", "美的集团", "深市·制造·美的集团"),
    ("002594", "szse", "比亚迪", "深市·汽车·比亚迪"),
    ("300750", "szse", "宁德时代", "深市·电池·宁德时代"),
    ("000858", "szse", "五粮液", "深市·白酒·五粮液"),
    ("600276", "sse", "恒瑞医药", "沪市·医药·恒瑞医药"),
    ("600031", "sse", "三一重工", "沪市·工程机械·三一重工"),
)
SEARCH_YEAR = "2024"  # 年报年度（2025 年春披露）
TOP_SEARCH_URL = "https://www.cninfo.com.cn/new/information/topSearch/query"
ANNUAL_CATEGORY = "category_ndbg_szsh"
QUARTER_CATEGORIES = {1: "category_yjdbg_szsh", 3: "category_sjdbg_szsh"}


def _download_verified_pdf(url: str, destination: Path) -> tuple[int, str]:
    """Stream to a sibling temp file, check PDF markers, then atomically publish it."""
    temporary_path: Path | None = None
    total = 0
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            prefix=f".{destination.name}.",
            suffix=".part",
            dir=destination.parent,
            delete=False,
        ) as output:
            temporary_path = Path(output.name)
            with (
                httpx.Client(timeout=120.0, headers=HEADERS) as client,
                client.stream("GET", url) as response,
            ):
                response.raise_for_status()
                for chunk in response.iter_bytes():
                    output.write(chunk)
                    total += len(chunk)

        with temporary_path.open("rb") as source:
            header = source.read(1024)
            if b"%PDF-" not in header:
                raise RuntimeError(f"下载内容不是 PDF：{url}")
            source.seek(max(0, total - 1024))
            if b"%%EOF" not in source.read():
                raise RuntimeError(f"PDF 缺少结束标记，文件可能不完整：{url}")
            source.seek(0)
            digest = hashlib.sha256()
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)

        os.replace(temporary_path, destination)
        temporary_path = None
        return total, digest.hexdigest()
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def _query(
    stock: str,
    column: str,
    *,
    category: str = ANNUAL_CATEGORY,
    date_range: str = "2025-01-01~2025-12-31",
) -> list[dict]:
    """按证券代码解析巨潮 orgId，再查询该公司正式年报公告。"""
    with httpx.Client(timeout=30.0, headers=HEADERS) as client:
        search = client.post(TOP_SEARCH_URL, data={"keyWord": stock, "maxNum": "10"})
        search.raise_for_status()
        matches = [item for item in search.json() if str(item.get("code")) == stock]
        if len(matches) != 1 or not matches[0].get("orgId"):
            raise RuntimeError(f"巨潮无法唯一解析证券代码 {stock} 的 orgId")

    payload = {
        "pageNum": "1",
        "pageSize": "30",
        "column": column,
        "tabName": "fulltext",
        "plate": "",
        "stock": f"{stock},{matches[0]['orgId']}",
        "searchkey": "",
        "secid": "",
        "category": category,
        "trade": "",
        "seDate": date_range,
        "sortName": "",
        "sortType": "",
        "isHLtitle": "true",
    }
    with httpx.Client(timeout=30.0, headers=HEADERS) as client:
        resp = client.post(QUERY_URL, data=payload)
        resp.raise_for_status()
        data = resp.json()
    return data.get("announcements") or []


def _annual_disclosure_range(report_year: str) -> str:
    """Annual reports are normally disclosed in the calendar year after the FY."""
    disclosure_year = int(report_year) + 1
    return f"{disclosure_year}-01-01~{disclosure_year}-12-31"


def _pick_annual_report(
    announcements: list[dict], stock: str, *, report_year: str = SEARCH_YEAR
) -> dict | None:
    """挑年度报告正文（排除摘要/英文版/修订版/已取消）。

    股票代码用响应的 `secCode` 字段核对（标题不带代码前缀，2026-09-22 实测：
    贵州茅台那条标题就是「贵州茅台2024年年度报告」）。
    """
    for item in announcements:
        if str(item.get("secCode") or "") != stock:
            continue
        title = re.sub(r"</?em>", "", item.get("announcementTitle", "")).strip()
        adjunct = item.get("adjunctUrl", "")
        if not adjunct.lower().endswith(".pdf"):
            continue
        if (
            re.search(
                rf"{re.escape(report_year)}(?:年年度报告|年度报告|年年报报告|年报报告)$",
                title,
            )
            is None
        ):
            continue
        if any(marker in title for marker in ("摘要", "英文", "H股", "说明会", "征集问题")):
            continue
        if "修订" in title or "更正" in title or "取消" in title or "修订版" in title:
            continue
        return {"title": title, "url": f"https://static.cninfo.com.cn/{adjunct}"}
    return None


def _pick_quarterly_report(
    announcements: list[dict], stock: str, *, report_year: str, quarter: int
) -> dict | None:
    """挑指定 Q1/Q3 正式报告，不接受摘要、异期、修订件或其他证券。"""
    quarter_names = {1: "(?:第一|一)季度", 3: "(?:第三|三)季度"}
    quarter_name = quarter_names.get(quarter)
    if quarter_name is None:
        raise ValueError("巨潮季度报告样本只支持 Q1 与 Q3")
    title_re = re.compile(rf"{re.escape(report_year)}年{quarter_name}报告(?:全文)?$")
    for item in announcements:
        if str(item.get("secCode") or "") != stock:
            continue
        title = re.sub(r"</?em>", "", item.get("announcementTitle", "")).strip()
        adjunct = item.get("adjunctUrl", "")
        if not adjunct.lower().endswith(".pdf") or title_re.search(title) is None:
            continue
        if any(marker in title for marker in ("摘要", "英文", "H股", "说明会", "修订", "更正")):
            continue
        return {"title": title, "url": f"https://static.cninfo.com.cn/{adjunct}"}
    return None


def fetch(
    stock: str,
    column: str,
    company: str,
    note: str,
    *,
    report_year: str = SEARCH_YEAR,
) -> Path | None:
    announcements = _query(stock, column, date_range=_annual_disclosure_range(report_year))
    picked = _pick_annual_report(announcements, stock, report_year=report_year)
    if picked is None:
        print(
            f"  {stock}（{note}）：{int(report_year) + 1} 年披露窗口内没找到年度报告 PDF"
            f"（候选 {len(announcements)} 条）"
        )
        return None
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    suffix = "annual" if report_year == SEARCH_YEAR else f"{report_year}-annual"
    out = OUT_DIR / f"{stock}-{suffix}.pdf"
    total, digest = _download_verified_pdf(picked["url"], out)
    out.with_suffix(".json").write_text(
        json.dumps(
            {
                "stock": stock,
                "report_year": report_year,
                "company": company,
                "title": picked["title"],
                "source_url": picked["url"],
                "sha256": digest,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(
        f"  {stock}（{note}）：{picked['title'][:40]} → {out.name} （{total / 1024 / 1024:.1f} MB）"
    )
    return out


def fetch_quarterly(
    stock: str,
    column: str,
    company: str,
    note: str,
    *,
    quarter: int = 1,
    report_year: int = 2024,
) -> Path | None:
    category = QUARTER_CATEGORIES.get(quarter)
    if category is None:
        raise ValueError("巨潮季度报告样本只支持 Q1 与 Q3")
    announcements = _query(
        stock,
        column,
        category=category,
        date_range=f"{report_year}-01-01~{report_year}-12-31",
    )
    picked = _pick_quarterly_report(
        announcements, stock, report_year=str(report_year), quarter=quarter
    )
    if picked is None:
        print(f"  {stock}（{note}）：{report_year} Q{quarter} 没找到正式季度报告 PDF")
        return None
    out_dir = OUT_DIR / "quarterly"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{stock}-q{quarter}-{report_year}.pdf"
    total, digest = _download_verified_pdf(picked["url"], out)
    out.with_suffix(".json").write_text(
        json.dumps(
            {
                "stock": stock,
                "report_year": report_year,
                "quarter": quarter,
                "company": company,
                "title": picked["title"],
                "source_url": picked["url"],
                "sha256": digest,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(
        f"  {stock}（{note}）：{picked['title'][:40]} → {out.name} （{total / 1024 / 1024:.1f} MB）"
    )
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stocks", nargs="*", help="证券代码；省略时使用目标样本")
    parser.add_argument("--report", choices=("annual", "quarterly"), default="annual")
    parser.add_argument("--quarter", type=int, choices=(1, 3), default=1)
    parser.add_argument("--report-year", type=int, default=int(SEARCH_YEAR))
    args = parser.parse_args()
    wanted = set(args.stocks)
    targets = [t for t in TARGETS if not wanted or t[0] in wanted]
    if not targets:
        print(f"没有匹配的目标；可选：{[t[0] for t in TARGETS]}")
        return 1
    print(f"抓取 {len(targets)} 份 A 股{args.report}样本 → {OUT_DIR}")
    ok = 0
    for stock, column, company, note in targets:
        try:
            sample = (
                fetch(
                    stock,
                    column,
                    company,
                    note,
                    report_year=str(args.report_year),
                )
                if args.report == "annual"
                else fetch_quarterly(
                    stock,
                    column,
                    company,
                    note,
                    quarter=args.quarter,
                    report_year=args.report_year,
                )
            )
            if sample:
                ok += 1
        except (httpx.HTTPError, OSError, RuntimeError, ValueError) as exc:
            print(f"  {stock}（{note}）失败：{type(exc).__name__}: {exc}")
    print(f"完成 {ok}/{len(targets)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
