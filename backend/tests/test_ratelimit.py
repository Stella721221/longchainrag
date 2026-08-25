"""限流器纯逻辑单元测试：滑动窗口计数、key 隔离、窗口过期。"""
import time

from app.core.ratelimit import SlidingWindowLimiter


class TestSlidingWindowLimiter:
    def test_窗口内达到上限后拒绝(self):
        limiter = SlidingWindowLimiter(max_calls=3, window_seconds=60)
        assert limiter.allow("a") is True
        assert limiter.allow("a") is True
        assert limiter.allow("a") is True
        assert limiter.allow("a") is False

    def test_不同key互不影响(self):
        limiter = SlidingWindowLimiter(max_calls=1, window_seconds=60)
        assert limiter.allow("a") is True
        assert limiter.allow("b") is True
        assert limiter.allow("a") is False
        assert limiter.allow("b") is False

    def test_窗口滑动后恢复可用(self):
        limiter = SlidingWindowLimiter(max_calls=1, window_seconds=0.3)
        assert limiter.allow("a") is True
        assert limiter.allow("a") is False
        time.sleep(0.4)
        assert limiter.allow("a") is True

    def test_窗口内多次记录只按次数计数(self):
        limiter = SlidingWindowLimiter(max_calls=2, window_seconds=60)
        limiter.allow("a")
        limiter.allow("a")
        # 第三次仍在同一窗口 → 拒绝，不会重置计数
        assert limiter.allow("a") is False
