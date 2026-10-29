"""正式PDF的搜索预览不能代替本地可提取原文。"""

import gzip
import hashlib
import json
from pathlib import Path

import pymupdf

BASE = Path(__file__).resolve().parent
EXPECTED = "39e540f6893da1257d1367778dbe82734b57405c7e975e642c900634964bba58"


def main():
    raw = gzip.decompress((BASE / "formars.pdf.gz").read_bytes())
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("正式原件字节变化")
    with pymupdf.open(stream=raw, filetype="pdf") as document:
        if len(document) != 118:
            raise ValueError("PDF页数变化")
        pages = []
        for number in (74, 75):
            page = document[number - 1]
            text = page.get_text()
            images = page.get_images()
            if len(images) != 1 or "except for the effects" in " ".join(text.split()):
                raise ValueError("PDF审计页原生内容发生变化，需重新审查")
            image = document.extract_image(images[0][0])
            pages.append(
                {
                    "pdf_page_one_based": number,
                    "native_text": text,
                    "native_text_characters": len(text),
                    "embedded_images": len(images),
                    "image_sha256": hashlib.sha256(image["image"]).hexdigest(),
                    "image_width": image["width"],
                    "image_height": image["height"],
                }
            )
    result = {
        "url": "https://www.sec.gov/Archives/edgar/data/1673481/000149315223022556/formars.pdf",
        "source_sha256": EXPECTED,
        "source_bytes": len(raw),
        "pages": 118,
        "audit_pages": pages,
        "search_preview_is_native_text": False,
        "qualified_runtime_text_found": False,
        "old_case_blocker_closed": False,
        "new_gold": 0,
        "model_calls": 0,
        "database_writes": 0,
        "scope": "拒绝的研究线索，不加入合格来源或替换旧Gold原件",
    }
    encoded = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()
    target = BASE / "result.json"
    if target.exists() and target.read_bytes() != encoded:
        raise ValueError("不能覆盖研究核验结果")
    target.write_bytes(encoded)


if __name__ == "__main__":
    main()
