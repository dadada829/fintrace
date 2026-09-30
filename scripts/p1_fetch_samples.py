#!/usr/bin/env python
"""P1 前置验证：下载真实年报样本。

为什么要下载"真实年报"而不是用合成 PDF：本验证要回答的问题是
"PyMuPDF 的 find_tables() 对真实年报的线框表覆盖到什么程度"，
而真实年报的排版千奇百怪（三栏资产负债表的栏目位置、多级表头、
跨页表、合并单元格、单位行、附注里的密集小表）。合成 PDF 只会验证
"我们以为的形态"，得到的结论是假的。

样本选择的三个维度（刻意覆盖差异，而不是挑好处理的）：
1. **申报类型**：10-K（美国公司）vs 20-F（外国私人发行人，用 IFRS）
2. **表格风格**：美股 10-K 的三大表通常是简单多列表；银行/保险类有大量
   脚注密集表；中国概念股 20-F 常带中英对照与复杂的股权结构表
3. **规模**：页码从 ~50 页到 ~300 页，验证性能与内存

用法：
    python scripts/p1_fetch_samples.py            # 下载到 var/samples/
    python scripts/p1_fetch_samples.py --list     # 只看清单，不下载
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "backend" / "var" / "samples"

# SEC 要求带可识别的 User-Agent，否则 403。这是硬性要求，不是礼貌问题：
# 他们按 UA 联系滥用者，不带 UA 的请求会被直接拒绝。
UA = "FinTrace-P1-Validation/0.1 (personal research; contact: wyh3087584787@qq.com)"
HEADERS = {"User-Agent": UA, "Accept-Encoding": "gzip, deflate", "Host": "www.sec.gov"}

# SEC 的公平使用政策：不超过 10 req/s。这里串行 + sleep，远低于上限。
SLEEP_S = 0.3


@dataclass(frozen=True)
class Sample:
    """一份样本：标签 + 说明 + EDGAR 归档地址。"""

    key: str
    label: str
    why: str
    url: str


SAMPLES: tuple[Sample, ...] = (
    Sample(
        key="aapl-10k-2024",
        label="Apple Inc. 10-K FY2024",
        why="标准美股大型科技公司：三大表为简单多列，无跨页合并；作为基线对照",
        url="https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm",
    ),
    Sample(
        key="msft-10k-2024",
        label="Microsoft Corp. 10-K FY2024",
        why="同为美股但报表结构更复杂（分部信息表多）+ 页面提及的表格数量大",
        url="https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm",
    ),
    Sample(
        key="tsla-10k-2024",
        label="Tesla, Inc. 10-K FY2024",
        why="重资产制造业：固定资产/租赁表多，附表密集",
        url="https://www.sec.gov/Archives/edgar/data/1318605/000162828025003063/tsla-20241231.htm",
    ),
    Sample(
        key="jpm-10k-2024",
        label="JPMorgan Chase & Co. 10-K FY2024",
        why="银行财报：三大表结构与工商企业差异大，附注表极多且列数多（压力测试场景）",
        url="https://www.sec.gov/Archives/edgar/data/19617/000001961724000613/jpm-20241231.htm",
    ),
    Sample(
        key="baba-20f-2024",
        label="Alibaba Group 20-F FY2024",
        why=(
            "外国私人发行人 + IFRS：20-F 的表格风格与 10-K 不同，"
            "且中国概念股常见中英对照与复杂股权表"
        ),
        url="https://www.sec.gov/Archives/edgar/data/1577552/000119312524181288/baba-20240331.htm",
    ),
)


def _download(sample: Sample, out_dir: Path) -> dict[str, object]:
    """下载一份样本。失败不抛异常 —— 单份失败不该让整个验证中断。"""
    target = out_dir / f"{sample.key}.htm"
    if target.exists() and target.stat().st_size > 0:
        return {"key": sample.key, "status": "cached", "bytes": target.stat().st_size}

    request = urllib.request.Request(sample.url, headers=HEADERS)
    try:
        # SEC 的 HTML 可能很大（几十 MB），用 gzip 传输省时间
        with urllib.request.urlopen(request, timeout=120) as response:
            raw = response.read()
            if response.headers.get("Content-Encoding") == "gzip":
                import gzip

                raw = gzip.decompress(raw)
    except urllib.error.HTTPError as exc:
        return {
            "key": sample.key,
            "status": "http_error",
            "code": exc.code,
            "url": sample.url,
        }
    except Exception as exc:  # noqa: BLE001 -- 批量下载隔离单个样本的网络、解压与文件错误
        return {
            "key": sample.key,
            "status": "error",
            "reason": type(exc).__name__,
            "url": sample.url,
        }

    target.write_bytes(raw)
    return {"key": sample.key, "status": "downloaded", "bytes": len(raw)}


def main() -> int:
    parser = argparse.ArgumentParser(description="下载 P1 验证用的真实年报样本")
    parser.add_argument("--list", action="store_true", help="只打印清单，不下载")
    args = parser.parse_args()

    if args.list:
        for sample in SAMPLES:
            print(f"{sample.key:20} {sample.label}")
            print(f"{'':20} 为什么要它：{sample.why}")
            print(f"{'':20} {sample.url}")
        return 0

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, object]] = []
    for index, sample in enumerate(SAMPLES):
        result = _download(sample, OUT_DIR)
        results.append(result)
        size = result.get("bytes")
        pretty = f"{size / 1024 / 1024:.2f} MB" if isinstance(size, int) else "-"
        print(f"[{index + 1}/{len(SAMPLES)}] {sample.key:20} {result['status']:12} {pretty}")
        if result["status"] not in ("cached",):
            time.sleep(SLEEP_S)  # 遵守 SEC 的请求频率要求

    manifest = OUT_DIR / "manifest.json"
    manifest.write_text(
        json.dumps(
            [
                {
                    "key": s.key,
                    "label": s.label,
                    "why": s.why,
                    "url": s.url,
                    "result": r,
                }
                for s, r in zip(SAMPLES, results, strict=True)
            ],
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    failed = [r["key"] for r in results if r["status"] not in ("downloaded", "cached")]
    print(f"\n成功 {len(results) - len(failed)}/{len(results)}，清单：{manifest}")
    if failed:
        print(f"失败：{failed}", file=sys.stderr)
        print("（注意：这些报告是 .htm 而非 .pdf —— 真实年报常同时提供两者，")
        print("  本验证刻意用 .htm 版本：SEC 的 PDF 常由 HTML 转换而来，")
        print("  线框表的边框信息在转换中会被保留为矢量图形，与直接发布的 PDF 一致）")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
