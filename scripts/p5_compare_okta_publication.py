"""有界取得固定官方ARS并逐页对照原PDF；不自动转移公开日期。"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from scripts.p1_fetch_samples import UA

BASE = ROOT / "docs/review/2026-10-29-p5-r10-okta-pdf-equivalence-evidence"
PRIVATE = ROOT / "backend/var/p5-okta-publication-equivalence-20261029"
URL = "https://www.sec.gov/Archives/edgar/data/1660134/000166013426000039/oktainc-2026ars.pdf"
ORIGINAL = ROOT / "backend/var/p5-r10-admission-research-20261024/okta-annual-issuer.pdf"
EXPECTED = "460058378ee32af9e4a8a8ee9aa1c102b439aec7cda0caa1220feb3ea9e44cc1"
LIMIT = 24 * 1024 * 1024


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def normalize(text):
    return " ".join(re.findall(r"\S+", unicodedata.normalize("NFKC", text)))


def run():
    BASE.mkdir(exist_ok=True)
    PRIVATE.mkdir(exist_ok=True)
    primary = ORIGINAL.read_bytes()
    if digest(primary) != EXPECTED:
        raise ValueError("既有原PDF字节变化")
    path = PRIVATE / "okta-2026-sec-ars.pdf"
    receipt_path = BASE / "acquisition.json"
    if path.exists():
        receipt = json.loads(receipt_path.read_bytes())
        if digest(path.read_bytes()) != receipt["sha256"]:
            raise ValueError("ARS本地字节变化")
    else:
        request = urllib.request.Request(URL, headers={"User-Agent": UA})
        with urllib.request.urlopen(request, timeout=60) as response:
            if response.geturl() != URL:
                raise ValueError("固定SEC原件发生重定向")
            chunks = []
            size = 0
            while chunk := response.read(512 * 1024):
                size += len(chunk)
                if size > LIMIT:
                    raise ValueError("ARS超过本批24MiB上限")
                chunks.append(chunk)
            raw = b"".join(chunks)
            if not raw.startswith(b"%PDF"):
                raise ValueError("响应不是PDF原件")
            receipt = {
                "url": URL,
                "status": response.status,
                "bytes": len(raw),
                "sha256": digest(raw),
                "local_path": str(path.relative_to(ROOT)),
                "complete_original": True,
                "automatic_retries": 0,
            }
        path.write_bytes(raw)
        receipt_path.write_text(
            json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    pages = []
    with pymupdf.open(ORIGINAL) as a, pymupdf.open(path) as b:
        counts = [len(a), len(b)]
        metadata = [a.metadata, b.metadata]
        for index in range(min(counts)):
            left, right = a[index], b[index]
            x, y = left.get_text(), right.get_text()
            same_size = left.rect == right.rect
            pix_a = left.get_pixmap(matrix=pymupdf.Matrix(1, 1), alpha=False)
            pix_b = right.get_pixmap(matrix=pymupdf.Matrix(1, 1), alpha=False)
            pages.append(
                {
                    "pdf_page": index + 1,
                    "same_dimensions": same_size,
                    "text_sha256_original": digest(x.encode()),
                    "text_sha256_sec": digest(y.encode()),
                    "exact_text_equal": x == y,
                    "normalized_text_equal": normalize(x) == normalize(y),
                    "pixel_sha256_original": digest(pix_a.samples),
                    "pixel_sha256_sec": digest(pix_b.samples),
                    "pixels_equal_72dpi": same_size and pix_a.samples == pix_b.samples,
                }
            )
    summary = {
        "primary_sha256": EXPECTED,
        "official_ars_sha256": receipt["sha256"],
        "same_bytes": receipt["sha256"] == EXPECTED,
        "page_counts": counts,
        "compared_pages": len(pages),
        "exact_text_equal_pages": sum(p["exact_text_equal"] for p in pages),
        "normalized_text_equal_pages": sum(p["normalized_text_equal"] for p in pages),
        "pixel_equal_pages_72dpi": sum(p["pixels_equal_72dpi"] for p in pages),
        "publication_date_transferred": False,
        "model_calls": 0,
        "database_writes": 0,
        "scope": "equivalence_probe_not_business_or_publication_approval",
    }
    for name, value in (
        ("comparison-pages.json", pages),
        ("pdf-metadata.json", metadata),
        ("summary.json", summary),
    ):
        text = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
        output = BASE / name
        if output.exists() and output.read_text(encoding="utf-8") != text:
            raise ValueError("不能覆盖PDF比较结果")
        output.write_text(text, encoding="utf-8")
    print(json.dumps(summary))


def high_resolution():
    receipt = json.loads((BASE / "acquisition.json").read_bytes())
    path = ROOT / receipt["local_path"]
    if digest(ORIGINAL.read_bytes()) != EXPECTED or digest(path.read_bytes()) != receipt["sha256"]:
        raise ValueError("比较对象摘要变化")
    pages = []
    differences = []
    with pymupdf.open(ORIGINAL) as a, pymupdf.open(path) as b:
        if len(a) != len(b):
            raise ValueError("完整PDF页数不一致")
        for index in range(len(a)):
            x, y = a[index].get_text(), b[index].get_text()
            left = a[index].get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
            right = b[index].get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
            pages.append(
                {
                    "pdf_page": index + 1,
                    "whitespace_only_text_equal": " ".join(x.split()) == " ".join(y.split()),
                    "same_dimensions": a[index].rect == b[index].rect,
                    "pixel_sha256_original": digest(left.samples),
                    "pixel_sha256_sec": digest(right.samples),
                    "pixels_equal_144dpi": a[index].rect == b[index].rect
                    and left.samples == right.samples,
                }
            )
            if x != y:
                differences.append({"pdf_page": index + 1, "original_text": x, "official_text": y})
    summary = {
        "primary_sha256": EXPECTED,
        "official_ars_sha256": receipt["sha256"],
        "pages": len(pages),
        "whitespace_only_equal_pages": sum(p["whitespace_only_text_equal"] for p in pages),
        "pixel_equal_pages_144dpi": sum(p["pixels_equal_144dpi"] for p in pages),
        "exact_text_different_pages": [p["pdf_page"] for p in differences],
        "same_bytes": False,
        "scope": "complete_document_content_and_render_comparison_not_binary_identity",
    }
    for name, value in (
        ("comparison-144dpi.json", pages),
        ("text-differences.json", differences),
        ("high-resolution-summary.json", summary),
    ):
        text = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
        path = BASE / name
        if path.exists() and path.read_text(encoding="utf-8") != text:
            raise ValueError("不得覆盖完整比较结果")
        path.write_text(text, encoding="utf-8")
    print(json.dumps(summary))


if __name__ == "__main__":
    run()
    if "--high-resolution" in sys.argv:
        high_resolution()
