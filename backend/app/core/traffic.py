import threading
import time
from collections import deque
from typing import Deque, Dict, Tuple, Any

from app.core.config import settings


class SlidingWindowRateLimiter:
    """
    Thread-safe per-client sliding-window rate limiter with automatic bucket eviction.
    Protects backend workers during traffic bursts and credential-stuffing spikes.
    Note: For multi-replica horizontal deployments, back this with Redis at the edge/API gateway.
    """

    def __init__(self, window_seconds: int = 60, max_buckets: int = 10000):
        self.window_seconds = window_seconds
        self.max_buckets = max_buckets
        self._buckets: Dict[str, Deque[float]] = {}
        self._lock = threading.Lock()
        self._last_cleanup = time.monotonic()

    def allow(self, key: str, limit: int) -> Tuple[bool, int, int]:
        """
        Check if request is allowed under `limit` per window.
        Returns: (allowed, remaining, retry_after_seconds)
        """
        if limit <= 0:
            return True, limit, 0

        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            # Periodically prune stale client buckets to bound memory under heavy traffic
            if (now - self._last_cleanup) > 60 or len(self._buckets) > self.max_buckets:
                stale_keys = [
                    k for k, q in self._buckets.items()
                    if not q or q[-1] < cutoff
                ]
                for k in stale_keys:
                    del self._buckets[k]
                self._last_cleanup = now

            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = deque()
                self._buckets[key] = bucket

            while bucket and bucket[0] < cutoff:
                bucket.popleft()

            if len(bucket) >= limit:
                retry_after = max(1, int(self.window_seconds - (now - bucket[0])) + 1)
                return False, 0, retry_after

            bucket.append(now)
            remaining = max(0, limit - len(bucket))
            return True, remaining, 0

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


class RequestTelemetry:
    """Thread-safe rolling telemetry collector for real-time load & health observability."""

    def __init__(self, sample_window: int = 1000):
        self._start_time = time.time()
        self._lock = threading.Lock()
        self._total_requests = 0
        self._active_requests = 0
        self._peak_active_requests = 0
        self._status_2xx = 0
        self._status_4xx = 0
        self._status_5xx = 0
        self._rate_limited = 0
        self._shed_overload = 0
        self._latencies_ms: Deque[float] = deque(maxlen=sample_window)

    def enter_request(self) -> bool:
        """Increment in-flight counter; returns False if over MAX_CONCURRENT_REQUESTS."""
        max_inflight = max(10, settings.MAX_CONCURRENT_REQUESTS)
        with self._lock:
            if self._active_requests >= max_inflight:
                self._shed_overload += 1
                self._total_requests += 1
                self._status_5xx += 1
                return False
            self._active_requests += 1
            if self._active_requests > self._peak_active_requests:
                self._peak_active_requests = self._active_requests
            return True

    def record_response(self, status_code: int, latency_ms: float) -> None:
        with self._lock:
            self._active_requests = max(0, self._active_requests - 1)
            self._total_requests += 1
            self._latencies_ms.append(latency_ms)
            if status_code >= 500:
                self._status_5xx += 1
            elif status_code >= 400:
                self._status_4xx += 1
            else:
                self._status_2xx += 1

    def record_rate_limited(self) -> None:
        with self._lock:
            self._total_requests += 1
            self._status_4xx += 1
            self._rate_limited += 1

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            samples = sorted(self._latencies_ms)
            count = len(samples)
            avg_ms = round(sum(samples) / count, 2) if count else 0.0
            p50_ms = round(samples[int(count * 0.50)], 2) if count else 0.0
            p95_ms = round(samples[min(count - 1, int(count * 0.95))], 2) if count else 0.0
            p99_ms = round(samples[min(count - 1, int(count * 0.99))], 2) if count else 0.0
            error_rate = (
                round((self._status_5xx / self._total_requests) * 100.0, 2)
                if self._total_requests > 0
                else 0.0
            )
            return {
                "uptime_seconds": round(time.time() - self._start_time, 1),
                "total_requests": self._total_requests,
                "active_requests": self._active_requests,
                "peak_active_requests": self._peak_active_requests,
                "status_2xx": self._status_2xx,
                "status_4xx": self._status_4xx,
                "status_5xx": self._status_5xx,
                "rate_limited_count": self._rate_limited,
                "shed_overload_count": self._shed_overload,
                "server_error_rate_pct": error_rate,
                "latency_ms": {
                    "avg": avg_ms,
                    "p50": p50_ms,
                    "p95": p95_ms,
                    "p99": p99_ms,
                    "sample_size": count,
                },
            }

    def reset(self) -> None:
        with self._lock:
            self._start_time = time.time()
            self._total_requests = 0
            self._active_requests = 0
            self._peak_active_requests = 0
            self._status_2xx = 0
            self._status_4xx = 0
            self._status_5xx = 0
            self._rate_limited = 0
            self._shed_overload = 0
            self._latencies_ms.clear()


rate_limiter = SlidingWindowRateLimiter(window_seconds=60)
telemetry = RequestTelemetry(sample_window=2000)
