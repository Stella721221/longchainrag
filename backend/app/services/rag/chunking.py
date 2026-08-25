"""PDF 解析与中文分块。

- pypdf 按页提取文本（先按页切保证 page 元数据准确，页内再递归切）
- 单页空文本率 >80% 判定为扫描件，直接失败并提示
- 每块计算 sha256 作为 embedding 缓存键
"""
import hashlib
import re
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from ...config import settings

_splitter = RecursiveCharacterTextSplitter(
    separators=["\n\n", "\n", "。", "！", "？", "；", "，", " "],
    chunk_size=settings.chunk_size,
    chunk_overlap=settings.chunk_overlap,
    keep_separator=True,
)

_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def clean_text(text: str) -> str:
    text = _CONTROL_RE.sub("", text or "")
    text = re.sub(r"[ \t　]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def parse_pdf(path: str | Path) -> tuple[list[str], str | None]:
    """返回 (每页清洗后文本, 错误信息)。"""
    try:
        reader = PdfReader(str(path))
    except Exception as exc:  # noqa: BLE001 - 统一转用户可读错误
        return [], f"PDF 解析失败：{exc}"
    if len(reader.pages) == 0:
        return [], "PDF 无页面内容"

    pages: list[str] = []
    empty_count = 0
    for page in reader.pages:
        try:
            text = clean_text(page.extract_text() or "")
        except Exception:  # noqa: BLE001
            text = ""
        pages.append(text)
        if len(text) < 20:
            empty_count += 1

    if empty_count / len(pages) > 0.8:
        return [], "疑似扫描件（无法提取文本），暂不支持，请提供文字版 PDF"
    if all(len(t) < 20 for t in pages):
        return [], "PDF 未提取到有效文本"
    return pages, None


def build_chunks(pages: list[str]) -> list[dict]:
    """每页独立分块，块携带 page 与 chunk_hash。"""
    chunks: list[dict] = []
    for page_idx, text in enumerate(pages, start=1):
        for part in _splitter.split_text(text):
            part = part.strip()
            if len(part) < 10:
                continue
            chunks.append(
                {
                    "text": part,
                    "page": page_idx,
                    "chunk_hash": hashlib.sha256(part.encode("utf-8")).hexdigest(),
                }
            )
    return chunks
