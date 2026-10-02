"""真实完整年报第346页无文字插图：OCR无文本，保留原图页与明确提示。"""

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ingest.models import BlockKind, SourceKind
from app.ingest.parser import parse_pdf

path = ROOT / "backend/var/samples/a-share/601318-annual.pdf"
data = path.read_bytes()
parsed = parse_pdf(data, filename=path.name, page_numbers={346}, ocr_enabled=True)
checks = {
    "original_page": [page.page_no for page in parsed.pages] == [346],
    "source_kind": parsed.source_kind == SourceKind.NATIVE_PDF,
    "image_preserved": any(block.block_type == BlockKind.FIGURE for block in parsed.blocks),
    "no_fabricated_text": not any(block.text for block in parsed.blocks),
    "explicit_warning": any("OCR 无输出" in warning for warning in parsed.warnings),
}
if not all(checks.values()):
    raise AssertionError(f"OCR decorative-page regression: {checks}")
print(
    json.dumps(
        {
            "source_sha256": hashlib.sha256(data).hexdigest(),
            "page": 346,
            "source_kind": parsed.source_kind.value,
            "blocks": [block.block_type.value for block in parsed.blocks],
            "warnings": parsed.warnings,
            "status": "PASS",
        },
        ensure_ascii=False,
    ),
    flush=True,
)
