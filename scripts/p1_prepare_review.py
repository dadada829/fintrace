"""准备真实来源的 PDF 逐表人审包与受控扫描输入；标签只是待确认候选。"""

from __future__ import annotations

import hashlib
import html
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ingest.models import Extractor
from app.ingest.parser import parse_pdf

SAMPLES = ROOT / "backend/var/samples"
OUT = ROOT / "backend/var/p1-review"
FIXTURES = ROOT / "backend/tests/fixtures/p1"


def save_json(path: Path, data: object) -> None:
    compact = path.name == "pdf-review-candidates-v1.json"
    path.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=None if compact else 2,
            separators=(",", ":") if compact else None,
        )
        + "\n",
        encoding="utf-8",
    )


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    derivatives = []
    candidates = []
    for ticker in ("000001", "600519", "601318"):
        path = SAMPLES / f"a-share/{ticker}-annual.pdf"
        data = path.read_bytes()
        source = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        captured = json.loads(
            (ROOT / f"backend/tests/fixtures/p2/{ticker}-annual-financials.json").read_text(
                encoding="utf-8"
            )
        )
        selected = {number for item in captured for number in item["pages"]}
        # 增加主表前后的原页，供跨页边界与附注对照；不生成合成财务数据。
        selected |= {min(selected) - 1, max(selected) + 1}
        selected.update(range(max(selected) + 1, max(selected) + 21))
        if ticker == "600519":
            with pymupdf.open(stream=data, filetype="pdf") as doc:
                selected.update(range(min(selected), doc.page_count + 1))
        with pymupdf.open(stream=data, filetype="pdf") as original:
            for mode in ("text", "scan"):
                target = OUT / f"{ticker}-{mode}.pdf"
                derived = pymupdf.open()
                page = original[min(selected)]  # 主表首屏，1-based min(selected)+1
                if mode == "text":
                    derived.insert_pdf(original, from_page=page.number, to_page=page.number)
                else:
                    image_page = derived.new_page(width=page.rect.width, height=page.rect.height)
                    raster = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
                    image_page.insert_image(image_page.rect, stream=raster.tobytes("png"))
                if not target.exists():
                    derived.save(target, deflate=True)
                derived.close()
                with pymupdf.open(target) as check:
                    if bool(check[0].get_text().strip()) != (mode == "text"):
                        raise ValueError("扫描/文本派生的输入格式不符")
                    check[0].get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5)).save(
                        OUT / f"{ticker}-{mode}.png"
                    )
                derivatives.append(
                    {
                        "path": str(target.relative_to(ROOT)).replace("\\", "/"),
                        "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                        "source_sha256": source["sha256"],
                        "source_url": source["source_url"],
                        "source_page": page.number + 1,
                        "mode": mode,
                        "transformation": "原页提取"
                        if mode == "text"
                        else "原页 144dpi 栅格化，无文本层",
                        "expected_contains": ["资产", "负债"],
                    }
                )
        parsed = parse_pdf(data, filename=path.name, page_numbers=selected)
        count_before = len(candidates)
        for table in sorted(
            parsed.tables, key=lambda table: table.extractor != Extractor.PDF_LINES
        ):
            if (
                table.n_rows >= 4
                and 3 <= table.n_cols <= 10
                and table.quality.numeric_ratio >= 0.15
                and table.extractor == Extractor.PDF_LINES
            ):
                candidates.append(("healthy", path, source, table))
        print(f"{ticker}: healthy_candidates={len(candidates) - count_before}", flush=True)
    healthy = candidates[:20]
    if len(healthy) < 20:
        raise ValueError("健康候选不足，保留现场并扩大原页选择")
    broken = []
    # 这些 PDF 是旧评测用 PyMuPDF Story 从真实申报 HTML 渲染的版式回退输入，
    # 属于开发样本；不冒充发行人的官方 PDF，也不进入未见 holdout。
    for key in ("aapl-10k", "msft-10k", "baba-20f", "tsla-10k", "jpm-10k"):
        path = SAMPLES / f"pdf/{key}.pdf"
        data = path.read_bytes()
        selected = set()
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            for page in doc:
                text = page.get_text().lower()
                if re.search(
                    r"consolidated\s+(balance\s+sheets|statements?\s+of\s+(income|operations|cash))",
                    text,
                ):
                    selected.update(
                        range(
                            max(1, page.number),
                            min(doc.page_count, page.number + 3) + 1,
                        )
                    )
        parsed = parse_pdf(data, filename=path.name, page_numbers=selected)
        source = {
            "sha256": hashlib.sha256(data).hexdigest(),
            "source_url": "本地真实 HTML 的 PyMuPDF Story 版式派生，见 scripts/p1_probe_tables.py",
        }
        for table in parsed.tables:
            if table.n_rows >= 8 and table.n_cols >= 3 and table.extractor == Extractor.PDF_TEXT:
                broken.append(("fragmented", path, source, table))
        if len(broken) >= 20:
            break
    if len(broken) < 20:
        raise ValueError("碎裂候选不足")
    records = []
    cards = []
    for index, (label, path, source, table) in enumerate(healthy + broken[:20], 1):
        case = f"pdf-{index:02d}"
        image_path = OUT / f"{case}.png"
        image_paths = []
        with pymupdf.open(path) as doc:
            for number in table.pages or [table.page_no or 1]:
                page = doc[number - 1]
                target = image_path if number == table.pages[0] else OUT / f"{case}-p{number}.png"
                # 续表 table_bbox 指向尾页。显示整张原页，避免把尾页框用在首页。
                page.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5)).save(target)
                image_paths.append(str(target.relative_to(ROOT)).replace("\\", "/"))
        record = {
            "case_id": case,
            "candidate_label": label,
            "human_reviewed": False,
            "source_path": str(path.relative_to(ROOT)).replace("\\", "/"),
            "source_sha256": source["sha256"],
            "source_url": source["source_url"],
            "page": table.page_no,
            "pages": table.pages,
            "row_pages": table.row_pages,
            "row_bboxes": [
                [bbox.as_list() if bbox else None for bbox in row] for row in table.row_bboxes
            ],
            "ordinal_in_selected_parse": table.ordinal,
            "extractor": table.extractor.value,
            "bbox": table.table_bbox.as_list() if table.table_bbox else None,
            "grid": table.grid,
            "raw_overrides": [[*coord, value] for coord, value in table.raw_overrides.items()],
            "cell_bboxes": [[*coord, bbox.as_list()] for coord, bbox in table.cell_bboxes.items()],
            "spans": [[*coord, *span] for coord, span in table.spans.items()],
            "source_fragments": table.source_fragments,
            "image_path": str(image_path.relative_to(ROOT)).replace("\\", "/"),
            "image_paths": image_paths,
            "annotation_reason": "待人核对原页：候选完整线框表"
            if label == "healthy"
            else "待人核对原页：text 策略疑似拆行、切词或边界缺失；可以改标签",
        }
        records.append(record)
        rows = "".join(
            "<tr>" + "".join(f"<td>{html.escape(cell or '')}</td>" for cell in row) + "</tr>"
            for row in table.grid
        )
        images = "".join(f'<img src="{Path(path).name}">' for path in image_paths)
        cards.append(
            f'<article id="{case}"><h2>{case} · 候选 {label} · '
            f"{path.name} 原页 {table.pages}</h2>"
            "<p>未经人工确认。核对原页与抽取矩阵，特别是词、数字、行列边界。</p>"
            f"{images}<details open><summary>抽取矩阵 {table.n_rows}×{table.n_cols}"
            f"</summary><table>{rows}</table></details></article>"
        )
    manifest = {
        "name": "p1-pdf-review-candidates-v1",
        "frozen_at": datetime.now(UTC).isoformat(),
        "status": "awaiting_human_review",
        "reviewer": None,
        "cases": records,
    }
    save_json(FIXTURES / "pdf-review-candidates-v1.json", manifest)
    save_json(FIXTURES / "upload-cases-v1.json", {"cases": derivatives})
    index = (
        '<!doctype html><meta charset="utf-8"><title>P1 PDF 人审候选</title><style>'
        "body{font-family:system-ui;max-width:1500px;margin:auto;padding:24px}"
        "article{border-top:2px solid #555;margin-top:30px;padding-top:20px}"
        "img{max-width:100%;max-height:800px}"
        "td{border:1px solid #bbb;padding:4px;white-space:pre-wrap}"
        "table{border-collapse:collapse;font-size:13px}details{overflow:auto}</style>"
        "<h1>P1 PDF 逐表人工核对包</h1>"
        "<p>这 40 张表是候选，标签可更改；确认后才可计为人工真值。"
        "扫描输入是原报告页栅格化的受控样本。</p>"
    )
    (OUT / "index.html").write_text(index + "".join(cards), encoding="utf-8")
    print(
        json.dumps(
            {
                "review": str(OUT / "index.html"),
                "healthy_candidates": len(healthy),
                "fragment_candidates": len(broken[:20]),
                "derivatives": derivatives,
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
