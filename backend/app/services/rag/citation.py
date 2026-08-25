"""引用标记提取：[n] 正则解析 + 编号白名单映射。

- 只接受 1..n 范围内的编号：过滤 LLM 误用的方括号序号（如列表 "1) ..."）
- 顺带防御 prompt 注入：提取是纯数据处理，任何资料文字都不会被当作指令
"""
import re
from typing import List

from .retrieval import RetrievedChunk

# 兼容 [1] 与 [来源1] 两种写法（qwen 偶尔把"来源"写进方括号）
_CITATION_RE = re.compile(r"\[(?:来源\s*)?(\d{1,2})\]")


def extract_citations(text: str, chunks: List[RetrievedChunk]) -> List[dict]:
    """从回答文本提取引用编号，映射为引用详情列表（按编号升序、去重）。"""
    if not text or not chunks:
        return []
    seen: set[int] = set()
    result: List[dict] = []
    for m in _CITATION_RE.finditer(text):
        n = int(m.group(1))
        if n in seen or n < 1 or n > len(chunks):
            continue
        seen.add(n)
        c = chunks[n - 1]
        result.append(
            {
                "index": n,
                "doc_id": c.doc_id,
                "filename": c.source,
                "page": c.page,
                "snippet": c.text[:200],
            }
        )
    return result
