"""只为冻结14份持股XML提供路径／原值文本，不产财务表或伪装HTML。"""

# ruff: noqa: E402
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ORIGINAL = ROOT / "docs/review/2026-10-28-p5-r10-profile-runtime-evidence"
sys.path.insert(0, str(ROOT / "backend"))
from app.ingest.models import BlockData, BlockKind, ParseResult, SourceKind
from app.ingest.parser import parse_document

VERSION = "p5-ownership-xml-fields-v1"
SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
CIKS = {"S": "1583708", "OKTA": "1660134", "CRWD": "1535527", "RBRK": "1943896"}


def fields(raw, expected_cik):
    if len(raw) > 1024 * 1024 or re.search(rb"<!\s*(?:DOCTYPE|ENTITY)", raw, re.I):
        raise ValueError("XML大小或DTD／实体声明不合格")
    root = ET.fromstring(raw)  # noqa: S314 -- 冻结SHA白名单、字节界及DTD拒绝在解析前生效
    for node in root.iter():
        node.tag = node.tag.rsplit("}", 1)[-1]
    if root.tag != "edgarSubmission" or int(
        root.findtext("formData/coverPageHeader/issuerInfo/issuerCik", "0")
    ) != int(expected_cik):
        raise ValueError("XML根或发行人不是固定持股来源")
    result = []

    def walk(node, path):
        if len(node) == 0:
            result.append({"path": path, "value": node.text})
        seen = {}
        for child in node:
            seen[child.tag] = seen.get(child.tag, 0) + 1
            walk(child, path + f"/{child.tag}[{seen[child.tag]}]")

    walk(root, "/" + root.tag + "[1]")
    return result


def parse(data, *, filename=None, ocr_enabled=False, on_page=None):
    plan = json.loads((ORIGINAL / "source-plan.json").read_bytes())
    digest = hashlib.sha256(data).hexdigest()
    matches = [row for row in plan["sources"] if row["sha256"] == digest]
    if len(matches) != 1:
        raise ValueError("来源不在原32件完整原件白名单")
    row = matches[0]
    if row["format"] != "xml":
        return parse_document(data, filename=filename, ocr_enabled=ocr_enabled, on_page=on_page)
    if ocr_enabled:
        raise ValueError("持股XML不得调用OCR")
    values = fields(data, CIKS[row["ticker"]])
    return ParseResult(
        source_kind=SourceKind.UNKNOWN,
        extractor=None,
        blocks=[
            BlockData(
                block_type=BlockKind.PARA,
                order_index=index,
                text=row["path"] + " = " + json.dumps(row["value"], ensure_ascii=False),
                source_anchor="xml:" + row["path"],
            )
            for index, row in enumerate(values)
        ],
        warnings=[VERSION + ": XML字段路径及原值；非财务报表，不赋予HTML或DocumentRef资格"],
    )
