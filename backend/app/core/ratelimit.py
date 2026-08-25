"""自研内存滑动窗口限流器。

单 worker 部署下与 slowapi 语义一致，但零额外依赖、可在异步端点内按用户维度限流：
- auth_limiter：按 IP，防登录爆破
- chat_limiter：按用户，控 LLM 调用成本
- upload_limiter：按 IP，防上传滥用
"""
import threading
import time
from collections import deque

from ..config import settings


class SlidingWindowLimiter:
    def __init__(self, max_calls: int, window_seconds: float = 60.0):
        self.max_calls = max_calls
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            dq = self._hits.get(key)
            if dq is None:
                dq = deque()
                self._hits[key] = dq
            while dq and now - dq[0] > self.window:
                dq.popleft()
            if len(dq) >= self.max_calls:
                return False
            dq.append(now)
            # 防内存膨胀：超 10000 个 key 时清理整条过期窗口
            if len(self._hits) > 10000:
                for k in [k for k, v in self._hits.items() if not v]:
                    del self._hits[k]
            return True


auth_limiter = SlidingWindowLimiter(settings.rate_limit_auth, 60)
chat_limiter = SlidingWindowLimiter(settings.rate_limit_chat, 60)
upload_limiter = SlidingWindowLimiter(settings.rate_limit_upload, 60)


def client_ip(request) -> str:
    return request.client.host if request.client else "unknown"
