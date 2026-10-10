"""扫描页 OCR 适配器：识别文本与原页坐标；不猜测表格单元格关系。"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from functools import lru_cache
from importlib import import_module
from typing import Any

from app.ingest.models import BBox, BlockData, BlockKind
from app.ingest.normalize import normalize_text

_lock = threading.Lock()


@dataclass(frozen=True)
class OcrPage:
    blocks: list[BlockData]
    rejected_lines: int


@lru_cache(maxsize=1)
def _engine() -> Any:
    try:
        factory = import_module("rapidocr").RapidOCR
    except ImportError as exc:
        raise RuntimeError("扫描件需要 OCR 扩展：uv sync --frozen --extra ocr") from exc
    return factory(params={"EngineConfig.onnxruntime.intra_op_num_threads": 1})


def recognize_page(page: Any, *, page_no: int, start_order: int) -> OcrPage:
    """只对无文本且有图像的页面调用；限制栅格尺寸，bbox 回映到 PDF 点坐标。"""
    import pymupdf

    # max(..., 1.0) 防除零：退化页（宽或高为 0）会先被压成 1pt 再走后续流程，
    # 由质量闸门按"内容异常"拒收——而不是让一次 ZeroDivisionError 把整个摄取
    # 任务打挂。尺寸上限仍是 2000pt（OCR 精度与耗时的折衷，实测值）。
    longest = max(float(page.rect.width), float(page.rect.height), 1.0)
    zoom = min(2.0, 2000 / longest)
    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    # ONNX 推理对象共享且串行使用，避免多个页线程重入同一实例。
    with _lock:
        result = _engine()(pixmap.tobytes("png"))
    boxes, texts, scores = result.boxes, result.txts, result.scores
    if boxes is None and texts is None and scores is None:
        # 报告可含无文字插图（真实平安年报末页）；空输出不是推理服务故障。
        # 调用方保留原页/图像并记录未产文本，整份无可用文本由任务层拒绝。
        return OcrPage([], 0)
    if boxes is None or texts is None or scores is None:
        raise ValueError(f"扫描页 {page_no} OCR 输出缺少文本、置信度或坐标")
    if len(boxes) == len(texts) == len(scores) == 0:
        return OcrPage([], 0)
    lines = []
    rejected = 0
    x_scale = float(page.rect.width) / pixmap.width
    y_scale = float(page.rect.height) / pixmap.height
    for box, text, score in zip(boxes, texts, scores, strict=True):
        text = normalize_text(str(text))
        if float(score) < 0.5 or not text.strip():
            rejected += 1
            continue
        xs = [float(point[0]) * x_scale for point in box]
        ys = [float(point[1]) * y_scale for point in box]
        bbox = BBox(min(xs), min(ys), max(xs), max(ys))
        lines.append((bbox, text))
    if not lines:
        raise ValueError(f"扫描页 {page_no} OCR 文本全部低置信或为空")
    lines.sort(key=lambda item: (item[0].y0, item[0].x0))
    blocks = [
        BlockData(BlockKind.PARA, start_order + index, bbox=bbox, text=text, page_no=page_no)
        for index, (bbox, text) in enumerate(lines)
    ]
    return OcrPage(blocks, rejected)
