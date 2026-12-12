"""P1 上传边界、OCR 失败/坐标与原词碎裂回归。真实全链路另由 HTTP 探针覆盖。"""

import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pymupdf
import pytest

from app.config.models import IngestSection
from app.embed.client import EmbeddingClient
from app.ingest.header import header_path_levels
from app.ingest.jobs import IngestRuntime
from app.ingest.models import (
    BBox,
    BlockData,
    BlockKind,
    Extractor,
    SourceKind,
    StatementKind,
    TableData,
)
from app.ingest.ocr import OcrPage, _engine, recognize_page
from app.ingest.parser import parse_html_filing, parse_pdf
from app.ingest.pdf_quality import source_word_fragments
from app.ingest.quality import compute_quality
from app.main import create_app
from tests.conftest import make_env


@pytest.mark.parametrize(
    "name,data,status",
    [
        ("empty.htm", b"", 422),
        ("unknown.bin", b"unknown", 422),
        ("x" * 301 + ".htm", b"<table></table>", 422),
        ("large.htm", b"<table>" + b" " * 1024 * 1024, 413),
    ],
    ids=["empty", "unsupported", "long_filename", "oversize"],
)
async def test_upload_rejected_before_a_job_is_created(name, data, status):
    app = create_app(make_env(), configure_logging=False, load_db_overrides=False)
    embedding = EmbeddingClient(base_url="https://fixture.invalid", api_key=None, model="fixture")
    app.state.ingest = IngestRuntime(None, IngestSection(max_upload_mb=1), embedding)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://fixture"
    ) as client:
        response = await client.post("/api/v1/documents", files={"file": (name, data)})
    assert response.status_code == status
    assert response.json()["trace_id"]
    await embedding.close()


async def test_upload_reports_database_not_ready():
    app = create_app(make_env(), configure_logging=False, load_db_overrides=False)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://fixture"
    ) as client:
        response = await client.post(
            "/api/v1/documents", files={"file": ("report.htm", b"<table>")}
        )
    assert response.status_code == 503
    assert response.json()["data"] is None


def test_real_source_financing_cut_is_marked_without_changing_source_values():
    manifest = json.loads(
        (Path(__file__).parent / "fixtures/p1/pdf-review-candidates-v1.json").read_text(
            encoding="utf-8"
        )
    )
    case = next(case for case in manifest["cases"] if case["case_id"] == "pdf-31")
    table = TableData(
        grid=case["grid"],
        page_no=case["page"],
        extractor=Extractor.PDF_TEXT,
        cell_bboxes={(row, col): BBox(*bbox) for row, col, bbox in case["cell_bboxes"]},
    )
    evidence = next(item for item in case["source_fragments"] if item["word"] == "Financing")
    table.source_fragments = source_word_fragments(
        table, [[*evidence["bbox"], evidence["word"], 0, 0, 0]]
    )
    quality = compute_quality(table)
    assert not quality.is_low_quality  # 旧数字密度闸门漏过的真实失败样例。
    assert quality.needs_review
    assert quality.rejection_reasons == ["source_word_fragment"]
    assert quality.as_dict()["source_fragments"][0]["word"] == "Financing"
    assert table.grid == case["grid"]


def test_source_word_guard_does_not_reject_a_whole_word_or_boundary_outside_table():
    table = TableData(
        grid=[["Cash, cash equivalents", "123"]],
        cell_bboxes={(0, 0): BBox(10, 10, 150, 30), (0, 1): BBox(150, 10, 200, 30)},
    )
    words = [
        [12, 12, 45, 28, "Cash,", 0, 0, 0],
        [210, 12, 250, 28, "Outside", 0, 0, 0],
        [155, 12, 170, 28, "123", 0, 0, 0],
        [12, 40, 30, 60, "Footer", 0, 0, 0],
        [12, 12, 15, 28, "$", 0, 0, 0],
    ]
    assert source_word_fragments(table, words) == []
    assert source_word_fragments(TableData(grid=[[None]]), words) == []


def test_every_rejected_table_has_a_reason():
    quality = compute_quality(TableData(grid=[["text", "1"], ["text"]]))
    assert quality.needs_review and "non_rectangular" in quality.rejection_reasons
    quality = compute_quality(TableData(grid=[["text"]]))
    assert quality.needs_review and quality.rejection_reasons == ["numeric_ratio_below_0.15"]


@pytest.mark.parametrize("ordinal", [18, 23, 25, 26])
def test_msft_real_internal_blank_rows_do_not_cut_off_period_headers(ordinal):
    fixture = json.loads(
        (Path(__file__).parent / f"fixtures/p1/msft-10k-{ordinal}.json").read_text(encoding="utf-8")
    )
    table = parse_html_filing(fixture["html"].encode(), filename="msft.htm").tables[0]
    assert table.header_rows > 4
    paths = header_path_levels(table)
    assert any(
        "2025" in " ".join(paths.get(column, []))
        for column, count in enumerate(table.numeric_column_counts())
        if count >= 2
    )


def test_gs_real_primary_earnings_statement_is_located():
    fixture = json.loads(
        (Path(__file__).parent / "fixtures/p1/gs-10k-232.json").read_text(encoding="utf-8")
    )
    table = parse_html_filing(fixture["html"].encode(), filename="gs.htm").tables[0]
    assert table.statement_kind == StatementKind.INCOME_STATEMENT


def test_real_native_pdf_spacer_preserves_header_boundary_and_continuation_source_rows():
    from app.ingest.header import detect_header_rows

    fixture = json.loads(
        (Path(__file__).parent / "fixtures/p2/000001-annual-financials.json").read_text(
            encoding="utf-8"
        )
    )[0]
    table = TableData(
        grid=fixture["grid"],
        extractor=Extractor.PDF_LINES,
        statement_kind=StatementKind.BALANCE_SHEET,
    )
    # 原生 PDF 的空行是表格 provider 给出的行边界；续表据此裁剪重复表头。
    # MSFT DOM 的内部空白规则不能改变此处原始格 (37, 3) 的寻址。
    assert detect_header_rows(table) == 1


def fake_page():
    return SimpleNamespace(
        rect=SimpleNamespace(width=600, height=800),
        get_pixmap=lambda **_: SimpleNamespace(
            width=1200, height=1600, tobytes=lambda _: b"raster"
        ),
    )


def test_pdf_with_raster_body_and_native_page_number_still_uses_ocr(monkeypatch):
    quote = "公司在履行履约义务时确认收入。"
    calls = []

    def fake_recognize(page, *, page_no, start_order):
        calls.append(page_no)
        block = BlockData(
            BlockKind.PARA,
            start_order,
            bbox=BBox(20, 100, 250, 115),
            text=quote,
            page_no=page_no,
        )
        return OcrPage([block], 0)

    with pymupdf.open() as doc:
        pixel = pymupdf.Pixmap(pymupdf.csGRAY, pymupdf.IRect(0, 0, 2, 2), 0)
        pixel.clear_with(220)
        for index in range(2):
            page = doc.new_page()
            page.insert_image(page.rect, pixmap=pixel)
            page.insert_text((280, 810), str(index + 1))
            if index:
                page.insert_text((60, 250), "Native paragraph retained")
        data = doc.tobytes()
    monkeypatch.setattr("app.ingest.pdf_tables.recognize_page", fake_recognize)
    parsed = parse_pdf(data, ocr_enabled=True)
    assert parsed.source_kind is SourceKind.SCANNED_PDF
    assert calls == [1]
    assert not parsed.pages[0].text_layer_ok and parsed.pages[0].blocks[0].text == quote
    assert parsed.pages[1].text_layer_ok and "Native paragraph retained" in parsed.pages[1].text
    assert not parsed.tables


def test_ocr_confidence_and_coordinates_are_explicit(monkeypatch):
    result = SimpleNamespace(
        boxes=[[[10, 20], [110, 20], [110, 60], [10, 60]], [[2, 2], [10, 2], [10, 10], [2, 10]]],
        txts=["资产总计", "uncertain"],
        scores=[0.99, 0.49],
    )
    monkeypatch.setattr("app.ingest.ocr._engine", lambda: lambda _: result)
    recognized = recognize_page(fake_page(), page_no=7, start_order=11)
    assert recognized.rejected_lines == 1
    block = recognized.blocks[0]
    assert (block.page_no, block.order_index, block.text) == (7, 11, "资产总计")
    assert block.bbox == BBox(5, 10, 55, 30)


@pytest.mark.parametrize("empty", [None, []])
def test_ocr_no_text_on_decorative_image_is_empty_output(monkeypatch, empty):
    result = SimpleNamespace(boxes=empty, txts=empty, scores=empty)
    monkeypatch.setattr("app.ingest.ocr._engine", lambda: lambda _: result)
    assert recognize_page(fake_page(), page_no=1, start_order=0).blocks == []


def test_ocr_text_without_coordinates_fails_explicitly(monkeypatch):
    result = SimpleNamespace(boxes=None, txts=["资产"], scores=[0.99])
    monkeypatch.setattr("app.ingest.ocr._engine", lambda: lambda _: result)
    with pytest.raises(ValueError, match="缺少"):
        recognize_page(fake_page(), page_no=1, start_order=0)


@pytest.mark.parametrize("scores", [[0.1]])
def test_ocr_low_confidence_is_a_failure(monkeypatch, scores):
    result = SimpleNamespace(
        boxes=None if scores is None else [[[0, 0], [10, 10]]],
        txts=None if scores is None else ["uncertain"],
        scores=scores,
    )
    monkeypatch.setattr("app.ingest.ocr._engine", lambda: lambda _: result)
    with pytest.raises(ValueError, match="OCR"):
        recognize_page(fake_page(), page_no=1, start_order=0)


def test_missing_ocr_extra_has_an_actionable_error(monkeypatch):
    def missing(_):
        raise ImportError("missing")

    _engine.cache_clear()
    monkeypatch.setattr("app.ingest.ocr.import_module", missing)
    with pytest.raises(RuntimeError, match="--extra ocr"):
        _engine()
    _engine.cache_clear()


def test_ocr_degenerate_page_size_does_not_divide_by_zero(monkeypatch):
    """宽或高为 0 的退化页不得让 ZeroDivisionError 打挂整个摄取任务。

    zoom 的计算是 `2000 / max(width, height)`；页尺寸为 0 时这里先夹到 1pt，
    后续由质量闸门按"内容异常"拒收——崩溃与拒收是两件事。
    """
    result = SimpleNamespace(
        boxes=[[[10, 20], [110, 20], [110, 60], [10, 60]]],
        txts=["资产总计"],
        scores=[0.99],
    )
    monkeypatch.setattr("app.ingest.ocr._engine", lambda: lambda _: result)
    degenerate = SimpleNamespace(
        rect=SimpleNamespace(width=0, height=0),
        get_pixmap=lambda **_: SimpleNamespace(width=1, height=1, tobytes=lambda _: b"raster"),
    )
    recognized = recognize_page(degenerate, page_no=3, start_order=0)
    assert recognized.blocks[0].text == "资产总计"
    assert recognized.blocks[0].page_no == 3


async def test_ingest_endpoint_without_runtime_is_503_inf():
    """摄取运行时未就绪报 INF_2001，不报 SYS_1001。

    `SYS_1001` 的对外约定是"调用方改输入就能好"；而这是后端没初始化运行时，
    调用方改什么请求都没用，该按 INF_2xxx 的约定稍后重试。
    """
    app = create_app(make_env(), configure_logging=False, load_db_overrides=False)
    app.state.ingest = None
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://fixture"
    ) as client:
        response = await client.get("/api/v1/ingest-jobs/00000000-0000-0000-0000-000000000001")
    assert response.status_code == 503
    payload = response.json()
    assert payload["code"] == "INF_2001"
    assert payload["trace_id"]
