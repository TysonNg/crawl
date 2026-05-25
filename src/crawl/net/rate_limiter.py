from __future__ import annotations

import asyncio
import time

from crawl.utils.log import get_logger

logger = get_logger("net.rate_limiter")


class TokenBucket:
    def __init__(self, rate: float) -> None:
        self._rate = rate
        self._max_tokens = rate
        self._tokens = rate
        self._last_refill = time.monotonic()
        self._lock = asyncio.Lock()

    def _refill(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last_refill
        self._tokens = min(self._max_tokens, self._tokens + elapsed * self._rate)
        self._last_refill = now

    async def acquire(self) -> None:
        async with self._lock:
            self._refill()
            if self._tokens < 1.0:
                wait_time = (1.0 - self._tokens) / self._rate
                await asyncio.sleep(wait_time)
                self._refill()
            self._tokens -= 1.0


class RateLimiter:
    def __init__(self, default_rate: float = 2.0) -> None:
        self._default_rate = default_rate
        self._buckets: dict[str, TokenBucket] = {}
        self._overrides: dict[str, float] = {}

    def set_domain_rate(self, domain: str, rate: float) -> None:
        self._overrides[domain] = rate
        if domain in self._buckets:
            self._buckets[domain] = TokenBucket(rate)

    def _get_bucket(self, domain: str) -> TokenBucket:
        if domain not in self._buckets:
            rate = self._overrides.get(domain, self._default_rate)
            self._buckets[domain] = TokenBucket(rate)
        return self._buckets[domain]

    async def acquire(self, domain: str) -> None:
        bucket = self._get_bucket(domain)
        await bucket.acquire()
