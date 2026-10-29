"""P7 原件读取的纯函数测试：Range、文件名与内容类型。"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

import pytest

from app.diligence.source_reader import (
    MAX_SOURCE_RANGE_BYTES,
    parse_range,
    source_content_type,
    source_disposition,
    source_filename,
)
from app.errors import PayloadTooLargeError, ValidationError
from app.ingest.models import SourceKind


@pytest.mark.parametrize(
    ("header", "size", "expected"),
    [
        (None, 100, None),
        ("bytes=0-9", 100, (0, 9)),
        ("bytes=10-", 100, (10, 99)),
        ("bytes=-10", 100, (90, 99)),
        ("bytes=0-1000", 100, (0, 99)),
        ("bytes=99-99", 100, (99, 99)),
    ],
)
def test_range_forms(header, size, expected) -> None:
    assert parse_range(header, size) == expected


@pytest.mark.parametrize(
    "header",
    [
        "bytes=0-9,20-29",
        "items=0-9",
        "bytes=",
        "bytes=a-b",
        "bytes=100-101",
        "bytes=5-4",
        "bytes=-0",
        "bytes=0-9-10",
    ],
)
def test_range_rejects_malformed_or_unsatisfiable(header: str) -> None:
    with pytest.raises(ValidationError):
        parse_range(header, 100)


def test_range_rejects_oversized_request_instead_of_clamping() -> None:
    with pytest.raises(PayloadTooLargeError, match="Range"):
        parse_range(f"bytes=0-{MAX_SOURCE_RANGE_BYTES}", MAX_SOURCE_RANGE_BYTES + 10)


def test_source_filename_is_sanitized_and_bounded() -> None:
    doc = SimpleNamespace(filename="../../etc/pass wd.html", file_hash="a" * 64)
    assert source_filename(cast(Any, doc)) == "etc_pass_wd.html"
    doc = SimpleNamespace(filename=None, file_hash="b" * 64)
    assert source_filename(cast(Any, doc)) == "source-bbbbbbbbbbbb.bin"
    long = SimpleNamespace(filename="x" * 500, file_hash="c" * 64)
    assert len(source_filename(cast(Any, long))) <= 180


def test_pdf_is_inline_but_html_bytes_are_not_rendered() -> None:
    pdf = SimpleNamespace(source_kind=SourceKind.NATIVE_PDF)
    html = SimpleNamespace(source_kind=SourceKind.HTML_FILING)
    assert source_content_type(cast(Any, pdf)) == "application/pdf"
    assert source_disposition(cast(Any, pdf)) == "inline"
    assert source_content_type(cast(Any, html)) == "text/plain; charset=utf-8"
    assert source_disposition(cast(Any, html)) == "attachment"
