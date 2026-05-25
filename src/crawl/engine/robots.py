from __future__ import annotations

import asyncio
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from crawl.utils.log import get_logger

logger = get_logger("engine.robots")


class RobotsChecker:
    def __init__(self, client: httpx.AsyncClient, user_agent: str) -> None:
        self._client = client
        self._user_agent = user_agent
        self._cache: dict[str, RobotFileParser] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._failed_domains: set[str] = set()

    def _get_robots_url(self, url: str) -> str:
        parsed = urlparse(url)
        return f"{parsed.scheme}://{parsed.netloc}/robots.txt"

    def _get_domain(self, url: str) -> str:
        return urlparse(url).netloc.lower()

    async def _fetch_robots(self, domain: str, robots_url: str) -> RobotFileParser:
        parser = RobotFileParser()
        try:
            response = await self._client.get(robots_url, timeout=10)
            if response.status_code == 200:
                parser.parse(response.text.splitlines())
                logger.debug("Tải robots.txt thành công: %s", robots_url)
            else:
                parser.allow_all = True
                logger.debug(
                    "Không tìm thấy robots.txt: %s (HTTP %d)",
                    robots_url,
                    response.status_code,
                )
        except Exception as e:
            parser.allow_all = True
            self._failed_domains.add(domain)
            logger.debug("Lỗi tải robots.txt %s: %s", robots_url, e)
        return parser

    async def _get_parser(self, url: str) -> RobotFileParser:
        domain = self._get_domain(url)

        if domain not in self._locks:
            self._locks[domain] = asyncio.Lock()

        if domain in self._cache:
            return self._cache[domain]

        async with self._locks[domain]:
            if domain in self._cache:
                return self._cache[domain]

            robots_url = self._get_robots_url(url)
            parser = await self._fetch_robots(domain, robots_url)
            self._cache[domain] = parser
            return parser

    async def is_allowed(self, url: str) -> bool:
        parser = await self._get_parser(url)
        return parser.can_fetch(self._user_agent, url)

    async def get_crawl_delay(self, url: str) -> float | None:
        parser = await self._get_parser(url)
        delay = parser.crawl_delay(self._user_agent)
        if delay is not None:
            return float(delay)
        return None
