from __future__ import annotations

import asyncio
from collections import deque
from typing import Any

from crawl.config import CrawlSettings
from crawl.models import CrawlRequest
from crawl.net.url_utils import get_domain, is_same_domain, normalize_url, url_fingerprint
from crawl.utils.log import get_logger

logger = get_logger("engine.scheduler")


class Scheduler:
    def __init__(
        self,
        settings: CrawlSettings,
        seed_domains: list[str],
        allowed_domains: list[str] | None = None,
    ) -> None:
        self._settings = settings
        self._seed_domains = seed_domains
        self._allowed_domains = set(allowed_domains or [])
        self._queue: deque[CrawlRequest] = deque()
        self._visited: set[str] = set()
        self._total_pushed: int = 0
        self._total_done: int = 0
        self._event = asyncio.Event()
        self._finished = False
        self._strip_params = settings.strip_query_params

    @property
    def queue_size(self) -> int:
        return len(self._queue)

    @property
    def visited_count(self) -> int:
        return len(self._visited)

    @property
    def is_empty(self) -> bool:
        return len(self._queue) == 0

    async def push(self, request: CrawlRequest) -> bool:
        normalized = normalize_url(request.url, self._strip_params)
        fp = url_fingerprint(normalized)

        if fp in self._visited:
            return False

        if not self._is_allowed(normalized, request.depth):
            return False

        self._visited.add(fp)
        request = CrawlRequest(
            url=normalized,
            depth=request.depth,
            parent_url=request.parent_url,
            retry_count=request.retry_count,
            use_browser=request.use_browser,
        )

        if self._settings.strategy == "dfs":
            self._queue.appendleft(request)
        else:
            self._queue.append(request)

        self._total_pushed += 1
        self._event.set()
        return True

    async def pop(self) -> CrawlRequest | None:
        while True:
            if self._finished:
                return None
            if self._queue:
                return self._queue.popleft()
            self._event.clear()
            await self._event.wait()
            if self._finished:
                return None

    def task_done(self) -> None:
        self._total_done += 1

    def mark_finished(self) -> None:
        self._finished = True
        self._event.set()

    def _is_allowed(self, url: str, depth: int) -> bool:
        if self._settings.max_depth >= 0 and depth > self._settings.max_depth:
            return False

        if self._settings.max_pages > 0 and self._total_pushed >= self._settings.max_pages:
            return False

        if self._settings.stay_on_domain:
            url_domain = get_domain(url)
            if url_domain not in self._allowed_domains:
                is_seed = any(
                    is_same_domain(url, f"https://{d}", strict=False) for d in self._seed_domains
                )
                if not is_seed:
                    return False

        for pattern in self._settings.excluded_paths:
            from fnmatch import fnmatch

            if fnmatch(url, f"*{pattern}"):
                return False

        return True

    def get_state(self) -> dict[str, Any]:
        return {
            "queue": [
                {
                    "url": r.url,
                    "url_hash": url_fingerprint(r.url),
                    "depth": r.depth,
                    "parent_url": r.parent_url,
                }
                for r in self._queue
            ],
            "visited": self._visited.copy(),
        }

    def load_state(
        self,
        frontier: list[dict[str, Any]],
        visited: set[str],
    ) -> None:
        self._visited = visited
        self._queue.clear()
        for entry in frontier:
            self._queue.append(
                CrawlRequest(
                    url=entry["url"],
                    depth=entry["depth"],
                    parent_url=entry.get("parent_url"),
                )
            )
        self._total_pushed = len(visited)
        logger.info(
            "Khôi phục state: %d URL trong hàng đợi, %d đã visit",
            len(self._queue),
            len(self._visited),
        )
