"""PDF 解析与中文分块测试。"""
from pathlib import Path

from pypdf import PdfWriter

from app.services.rag.chunking import build_chunks, clean_text, parse_pdf


def test_build_chunks_page_metadata():
    pages = ["第一页内容。" * 40, "第二页内容。" * 40]
    chunks = build_chunks(pages)
    assert len(chunks) >= 2
    pages_seen = {c["page"] for c in chunks}
    assert pages_seen == {1, 2}
    # chunk_hash 唯一且稳定
    for c in chunks:
        assert len(c["chunk_hash"]) == 64
    assert len({c["chunk_hash"] for c in chunks}) == len(chunks)


def test_clean_text_removes_control_chars():
    assert clean_text("你好\x00世界\x1f\t  \n\n\n\n再见") == "你好世界\n\n再见"


def _write_blank_pdf(path: Path, pages: int = 2) -> None:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=595, height=842)
    with open(path, "wb") as f:
        writer.write(f)


def test_parse_pdf_blank_pages_detected(tmp_path):
    pdf = tmp_path / "blank.pdf"
    _write_blank_pdf(pdf)
    pages, err = parse_pdf(pdf)
    assert err is not None
    assert "未提取到有效文本" in err or "扫描件" in err


def test_parse_pdf_missing_file():
    pages, err = parse_pdf("/nonexistent/file.pdf")
    assert err is not None
    assert pages == []
