#!/usr/bin/env python
"""抓 A 股年报样本（P2-5 / TODO 5.1）：沪/深各一 + 银行或保险一份。

数据源：巨潮资讯网公告查询 API（`www.cninfo.com.cn/new/hisAnnouncement/query`），
只取**年度报告**（category_ndbg_szsh）的 PDF 附件。样本落
`backend/var/samples/a-share/`（该目录被 gitignore，样本不入库）。

抓取只是第一步：P2-5 的正文是拿这些样本跑
`scripts/p1_ingest_probe.py` / `scripts/p1_unit_inherit_verify.py` /
`scripts/p2_a_conflict_probe.py` 复测锚点词表与单位句式，见
docs/reviews/2026-09-22-p2-5-a-share-*.md（探针输出落在 var/ 下）。

复跑：

    backend/.venv/Scripts/python.exe scripts/p2_fetch_a_share.py            # 默认三只
    backend/.venv/Scripts/python.exe scripts/p2_fetch_a_share.py 600519     # 指定股票
"""

from __future__ import annotations

import sys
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

# (代码, 市场列, 公司简称, 说明)。巨潮的 stock 参数需要 orgId（查不到），
# 改用 searchkey 检索实测可用（2026-09-22 试错：stock=600519 返回 0 条，
# searchkey="贵州茅台 2024年年度报告" 返回 3 条命中）。
TARGETS: tuple[tuple[str, str, str, str], ...] = (
    ("600519", "sse", "贵州茅台", "沪市·贵州茅台"),
    ("000001", "szse", "平安银行", "深市·平安银行"),
    ("601318", "sse", "中国平安", "沪市·保险·中国平安"),
)
SEARCH_YEAR = "2024"  # 年报年度（2025 年春披露）


def _query(company: str, column: str) -> list[dict]:
    """按公司简称 + 年报关键词查公告列表。"""
    payload = {
        "pageNum": "1",
        "pageSize": "30",
        "column": column,
        "tabName": "fulltext",
        "plate": "",
        "stock": "",
        "searchkey": f"{company} {SEARCH_YEAR}年年度报告",
        "secid": "",
        "category": "",
        "trade": "",
        "seDate": "2025-01-01~2025-12-31",
        "sortName": "",
        "sortType": "",
        "isHLtitle": "true",
    }
    with httpx.Client(timeout=30.0, headers=HEADERS) as client:
        resp = client.post(QUERY_URL, data=payload)
        resp.raise_for_status()
        data = resp.json()
    return data.get("announcements") or []


def _pick_annual_report(announcements: list[dict], stock: str) -> dict | None:
    """挑年度报告正文（排除摘要/英文版/修订版/已取消）。

    股票代码用响应的 `secCode` 字段核对（标题不带代码前缀，2026-09-22 实测：
    贵州茅台那条标题就是「贵州茅台2024年年度报告」）。
    """
    for item in announcements:
        if str(item.get("secCode") or "") != stock:
            continue
        title = item.get("announcementTitle", "").replace("<em>", "").replace("</em>", "")
        adjunct = item.get("adjunctUrl", "")
        if not adjunct.lower().endswith(".pdf"):
            continue
        if "年度报告" not in title or "摘要" in title or "英文" in title:
            continue
        if "修订" in title or "更正" in title or "取消" in title or "修订版" in title:
            continue
        return {"title": title, "url": f"https://static.cninfo.com.cn/{adjunct}"}
    return None


def fetch(stock: str, column: str, company: str, note: str) -> Path | None:
    announcements = _query(company, column)
    picked = _pick_annual_report(announcements, stock)
    if picked is None:
        print(
            f"  {stock}（{note}）：2025 年披露窗口内没找到年度报告 PDF"
            f"（候选 {len(announcements)} 条）"
        )
        return None
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"{stock}-annual.pdf"
    with (
        httpx.Client(timeout=120.0, headers=HEADERS) as client,
        client.stream("GET", picked["url"]) as resp,
    ):
        resp.raise_for_status()
        total = 0
        with out.open("wb") as fh:
            for chunk in resp.iter_bytes():
                fh.write(chunk)
                total += len(chunk)
    print(
        f"  {stock}（{note}）：{picked['title'][:40]} → {out.name}（{total / 1024 / 1024:.1f} MB）"
    )
    return out


def main() -> int:
    wanted = sys.argv[1:]
    targets = [t for t in TARGETS if not wanted or t[0] in wanted]
    if not targets:
        print(f"没有匹配的目标；可选：{[t[0] for t in TARGETS]}")
        return 1
    print(f"抓取 {len(targets)} 份 A 股年报 → {OUT_DIR}")
    ok = 0
    for stock, column, company, note in targets:
        try:
            if fetch(stock, column, company, note):
                ok += 1
        except Exception as exc:
            print(f"  {stock}（{note}）失败：{type(exc).__name__}: {exc}")
    print(f"完成 {ok}/{len(targets)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
