"""Embedding 缓存 BLOB 编解码纯逻辑测试（float32 精度往返）。"""
import pytest

from app.services.rag.ingestion import _pack, _unpack


class TestEmbeddingPack:
    def test_小向量往返一致(self):
        vec = [0.1, -0.5, 1.0, 0.75, -0.25]
        decoded = _unpack(_pack(vec))
        assert decoded == pytest.approx(vec, rel=1e-6)

    def test_1024维向量往返一致_维度不丢失(self):
        vec = [(i % 17 - 8) * 0.12345 for i in range(1024)]
        decoded = _unpack(_pack(vec))
        assert len(decoded) == 1024
        assert decoded == pytest.approx(vec, rel=1e-6)

    def test_空向量往返为空列表(self):
        assert _unpack(_pack([])) == []

    def test_float32精度损失在容忍范围内(self):
        # float32 只能保留约 7 位有效数字
        vec = [0.123456789, -0.987654321]
        decoded = _unpack(_pack(vec))
        assert decoded == pytest.approx(vec, abs=1e-6)
