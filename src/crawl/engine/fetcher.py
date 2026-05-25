from __future__ import annotations

import asyncio
import time
from fnmatch import fnmatch
from typing import Protocol, runtime_checkable

import httpx

from crawl.config import BrowserSettings, NetworkSettings
from crawl.models import CrawlRequest, CrawlResult, FetcherType
from crawl.net.middleware import decode_response_text, detect_content_type, fetch_with_retry
from crawl.utils.log import get_logger

logger = get_logger("engine.fetcher")


@runtime_checkable
class Fetcher(Protocol):
    async def fetch(self, request: CrawlRequest) -> CrawlResult: ...
    async def close(self) -> None: ...


class HttpxFetcher:
    def __init__(self, client: httpx.AsyncClient, settings: NetworkSettings) -> None:
        self._client = client
        self._settings = settings

    async def fetch(self, request: CrawlRequest) -> CrawlResult:
        start = time.monotonic()
        try:
            response = await fetch_with_retry(self._client, request.url, self._settings)
            elapsed = (time.monotonic() - start) * 1000

            return CrawlResult(
                request=request,
                status_code=response.status_code,
                headers=dict(response.headers),
                body=response.content,
                text=decode_response_text(response),
                content_type=detect_content_type(response),
                fetch_time_ms=elapsed,
                fetcher=FetcherType.HTTPX,
            )
        except Exception as e:
            elapsed = (time.monotonic() - start) * 1000
            logger.error("Lỗi fetch %s: %s", request.url, e)
            return CrawlResult(
                request=request,
                fetch_time_ms=elapsed,
                fetcher=FetcherType.HTTPX,
                error=str(e),
            )

    async def close(self) -> None:
        pass


class PlaywrightFetcher:
    def __init__(self, settings: BrowserSettings) -> None:
        self._settings = settings
        self._browser: object | None = None
        self._playwright: object | None = None
        self._semaphore = asyncio.Semaphore(settings.pool_size)

    async def _ensure_browser(self) -> None:
        if self._browser is not None:
            return

        try:
            from playwright.async_api import async_playwright
        except ImportError as e:
            raise RuntimeError(
                "Playwright chưa cài đặt. Chạy: pip install 'crawl[browser]' && playwright install"
            ) from e

        self._playwright = await async_playwright().start()
        launcher = getattr(self._playwright, self._settings.engine)
        self._browser = await launcher.launch()
        logger.info("Khởi tạo browser: %s", self._settings.engine)

    async def fetch(self, request: CrawlRequest) -> CrawlResult:
        await self._ensure_browser()
        start = time.monotonic()

        async with self._semaphore:
            try:
                context = await self._browser.new_context()  # type: ignore[union-attr]
                page = await context.new_page()

                try:
                    response = await page.goto(
                        request.url,
                        wait_until=self._settings.wait_for,
                        timeout=self._settings.wait_timeout * 1000,
                    )
                    content = await page.content()
                    elapsed = (time.monotonic() - start) * 1000

                    status = response.status if response else 0
                    headers = dict(response.headers) if response else {}

                    return CrawlResult(
                        request=request,
                        status_code=status,
                        headers=headers,
                        body=content.encode("utf-8"),
                        text=content,
                        content_type="text/html",
                        fetch_time_ms=elapsed,
                        fetcher=FetcherType.PLAYWRIGHT,
                    )
                finally:
                    await context.close()

            except Exception as e:
                elapsed = (time.monotonic() - start) * 1000
                logger.error("Lỗi browser fetch %s: %s", request.url, e)
                return CrawlResult(
                    request=request,
                    fetch_time_ms=elapsed,
                    fetcher=FetcherType.PLAYWRIGHT,
                    error=str(e),
                )

    async def close(self) -> None:
        if self._browser:
            await self._browser.close()  # type: ignore[union-attr]
        if self._playwright:
            await self._playwright.stop()  # type: ignore[union-attr]
        self._browser = None
        self._playwright = None


class FetcherRouter:
    def __init__(
        self,
        httpx_fetcher: HttpxFetcher,
        playwright_fetcher: PlaywrightFetcher | None,
        browser_settings: BrowserSettings,
    ) -> None:
        self._httpx = httpx_fetcher
        self._playwright = playwright_fetcher
        self._browser_settings = browser_settings

    def select(self, request: CrawlRequest) -> Fetcher:
        if request.use_browser and self._playwright:
            return self._playwright

        if self._browser_settings.enabled and self._playwright:
            for pattern in self._browser_settings.patterns:
                if fnmatch(request.url, pattern):
                    return self._playwright

        return self._httpx

    async def fetch(self, request: CrawlRequest) -> CrawlResult:
        fetcher = self.select(request)
        return await fetcher.fetch(request)

    async def close(self) -> None:
        await self._httpx.close()
        if self._playwright:
            await self._playwright.close()
