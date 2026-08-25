"""进程内统计计数器（单 worker 部署下全局一致）。"""
import threading

_hits = 0
_misses = 0
_lock = threading.Lock()


def record_cache_hit() -> None:
    global _hits
    with _lock:
        _hits += 1


def record_cache_miss() -> None:
    global _misses
    with _lock:
        _misses += 1


def snapshot() -> dict[str, int]:
    with _lock:
        return {"hits": _hits, "misses": _misses}
