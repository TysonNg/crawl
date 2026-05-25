from __future__ import annotations

import asyncio
import hashlib
import signal
from datetime import datetime
from uuid import uuid4

import httpx
import yaml

from crawl.config import CrawlConfig
from crawl.engine.fetcher import (
    FetcherRouter,
    HttpxFetcher,
    PlaywrightFetcher,
)
from crawl.engine.robots import RobotsChecker
from crawl.engine.scheduler import Scheduler
from crawl.extract.assets import extract_assets
from crawl.extract.content import extract_metadata, extract_text, extract_title
from crawl.extract.links import extract_page_links
from crawl.extract.selectors import apply_rules
from crawl.extract.structured import extract_tables
from crawl.models import CrawlRequest, CrawlResult, CrawlStats, Page
from crawl.net.middleware import build_httpx_client
from crawl.net.rate_limiter import RateLimiter
from crawl.net.url_utils import get_domain, url_fingerprint
from crawl.storage.database import Database
from crawl.storage.exporters import DomainExporterGroup
from crawl.storage.filestore import FileStore
from crawl.utils.log import get_logger

logger = get_logger("engine.crawler")

SAVE_INTERVAL_SECONDS = 30


class CrawlEngine:
    def __init__(self, config: CrawlConfig) -> None:
        self._config = config
        self._stats = CrawlStats()
        self._shutdown_event = asyncio.Event()
        self._db: Database | None = None
        self._scheduler: Scheduler | None = None
        self._fetcher_router: FetcherRouter | None = None
        self._robots: RobotsChecker | None = None
        self._rate_limiter: RateLimiter | None = None
        self._filestore: FileStore | None = None
        self._domain_exporters: DomainExporterGroup | None = None
        self._client: httpx.AsyncClient | None = None

    async def run(self, resume_id: str | None = None) -> CrawlStats:
        self._stats.start_time = datetime.now()
        run_id = resume_id or str(uuid4())

        try:
            await self._init_components(run_id, is_resume=resume_id is not None)
            self._setup_signal_handlers()

            logger.info("Bắt đầu crawl run: %s", run_id)
            logger.info("Seeds: %s", self._config.seeds)

            if not resume_id:
                for seed_url in self._config.seeds:
                    await self._scheduler.push(CrawlRequest(url=seed_url, depth=0))  # type: ignore[union-attr]

            workers = [
                asyncio.create_task(self._worker(run_id, i))
                for i in range(self._config.network.concurrent_requests)
            ]
            save_task = asyncio.create_task(self._periodic_save(run_id))

            await self._wait_for_completion()

            self._scheduler.mark_finished()  # type: ignore[union-attr]
            for w in workers:
                w.cancel()
            save_task.cancel()
            await asyncio.gather(*workers, save_task, return_exceptions=True)

            await self._finalize(run_id)

        except Exception as e:
            logger.error("Crawl thất bại: %s", e)
            if self._db:
                await self._db.fail_run(run_id, self._stats)
            raise
        finally:
            await self._cleanup()

        return self._stats

    async def _init_components(self, run_id: str, is_resume: bool) -> None:
        self._client = build_httpx_client(self._config.network)

        if self._config.output.database:
            self._db = Database(self._config.output.database_path)
            await self._db.connect()

            if not is_resume:
                config_yaml = yaml.dump(self._config.__dict__, default_flow_style=False)
                config_hash = hashlib.sha256(config_yaml.encode()).hexdigest()
                await self._db.create_run(run_id, config_hash, config_yaml)

        seed_domains = [get_domain(url) for url in self._config.seeds]
        self._scheduler = Scheduler(
            self._config.crawl,
            seed_domains,
            self._config.crawl.allowed_domains,
        )

        if is_resume and self._db:
            frontier = await self._db.load_frontier(run_id)
            visited = await self._db.load_visited(run_id)
            self._scheduler.load_state(frontier, visited)

        httpx_fetcher = HttpxFetcher(self._client, self._config.network)
        playwright_fetcher = None
        if self._config.browser.enabled:
            playwright_fetcher = PlaywrightFetcher(self._config.browser)

        self._fetcher_router = FetcherRouter(
            httpx_fetcher, playwright_fetcher, self._config.browser
        )

        self._robots = RobotsChecker(self._client, self._config.network.user_agent)
        self._rate_limiter = RateLimiter(self._config.network.rate_limit)

        if self._config.extraction.mirror:
            self._filestore = FileStore(self._config.output.mirror_directory)

        self._domain_exporters = DomainExporterGroup(
            self._config.output.directory,
            self._config.output.formats,
        )

    async def _worker(self, run_id: str, worker_id: int) -> None:
        assert self._scheduler is not None
        assert self._fetcher_router is not None
        assert self._robots is not None
        assert self._rate_limiter is not None

        while not self._shutdown_event.is_set():
            request = await self._scheduler.pop()
            if request is None:
                break

            try:
                if self._config.network.respect_robots_txt:
                    if not await self._robots.is_allowed(request.url):
                        self._stats.pages_skipped += 1
                        self._scheduler.task_done()
                        continue

                    crawl_delay = await self._robots.get_crawl_delay(request.url)
                    if crawl_delay:
                        domain = get_domain(request.url)
                        self._rate_limiter.set_domain_rate(domain, 1.0 / crawl_delay)

                domain = get_domain(request.url)
                await self._rate_limiter.acquire(domain)

                result = await self._fetcher_router.fetch(request)

                if result.ok and result.is_html:
                    page = self._extract(result)
                    await self._store(run_id, page, result)

                    for link in page.links:
                        child = CrawlRequest(
                            url=link,
                            depth=request.depth + 1,
                            parent_url=request.url,
                        )
                        await self._scheduler.push(child)

                    self._stats.pages_crawled += 1
                elif result.error:
                    self._stats.pages_failed += 1
                    logger.warning("Lỗi crawl %s: %s", request.url, result.error)
                else:
                    self._stats.pages_skipped += 1

                self._stats.bytes_downloaded += len(result.body)

            except Exception as e:
                self._stats.pages_failed += 1
                logger.error("Worker %d lỗi xử lý %s: %s", worker_id, request.url, e)
            finally:
                self._scheduler.task_done()

    def _extract(self, result: CrawlResult) -> Page:
        html = result.text
        url = result.request.url

        title = extract_title(html) if self._config.extraction.content else ""
        text = extract_text(html) if self._config.extraction.content else ""
        metadata = extract_metadata(html) if self._config.extraction.content else {}
        links = extract_page_links(html, url) if self._config.extraction.links else []
        tables = extract_tables(html) if self._config.extraction.tables else []

        assets_list = []
        if self._config.extraction.assets or self._config.extraction.mirror:
            assets_list = extract_assets(html, url)

        extracted = {}
        if self._config.extraction.rules:
            extracted = apply_rules(html, url, self._config.extraction.rules)

        return Page(
            url=url,
            title=title,
            text=text,
            html=html,
            links=links,
            assets=assets_list,
            extracted=extracted,
            tables=tables,
            metadata=metadata,
        )

    async def _store(self, run_id: str, page: Page, result: CrawlResult) -> None:
        fp = url_fingerprint(page.url)
        page_id = 0

        if self._db:
            page_id = await self._db.save_page(
                run_id=run_id,
                page=page,
                url_hash=fp,
                parent_url=result.request.parent_url,
                depth=result.request.depth,
                status_code=result.status_code,
                content_type=result.content_type,
                fetch_time_ms=result.fetch_time_ms,
                fetcher=result.fetcher.value,
                error=result.error,
            )

            for rule_name, items in page.extracted.items():
                for item in items:
                    await self._db.save_extracted(run_id, page_id, rule_name, item)

        if self._filestore and self._config.extraction.mirror:
            await self._filestore.save_mirror(page.url, result.body, result.content_type)

        if self._domain_exporters:
            domain = get_domain(page.url)
            export_data = {"url": page.url, "title": page.title, "text": page.text[:500]}
            export_data.update(page.metadata)
            await self._domain_exporters.write(domain, [export_data])

    async def _wait_for_completion(self) -> None:
        assert self._scheduler is not None
        idle_count = 0

        while not self._shutdown_event.is_set():
            await asyncio.sleep(1)
            if self._scheduler.is_empty:
                idle_count += 1
                if idle_count >= 3:
                    break
            else:
                idle_count = 0

    async def _periodic_save(self, run_id: str) -> None:
        while not self._shutdown_event.is_set():
            await asyncio.sleep(SAVE_INTERVAL_SECONDS)
            await self._save_state(run_id)

    async def _save_state(self, run_id: str) -> None:
        if not self._db or not self._scheduler:
            return
        state = self._scheduler.get_state()
        await self._db.save_frontier_batch(run_id, state["queue"])
        await self._db.save_visited_batch(run_id, state["visited"])
        logger.debug(
            "Lưu state: %d frontier, %d visited",
            len(state["queue"]),
            len(state["visited"]),
        )

    async def _finalize(self, run_id: str) -> None:
        self._stats.end_time = datetime.now()

        if self._domain_exporters:
            await self._domain_exporters.flush()

        await self._save_state(run_id)

        if self._db:
            await self._db.finish_run(run_id, self._stats)

        logger.info(
            "Crawl hoàn thành: %d trang, %d lỗi, %d bỏ qua, %.1fs",
            self._stats.pages_crawled,
            self._stats.pages_failed,
            self._stats.pages_skipped,
            self._stats.duration_seconds,
        )

    async def _cleanup(self) -> None:
        if self._fetcher_router:
            await self._fetcher_router.close()
        if self._client:
            await self._client.aclose()
        if self._db:
            await self._db.close()

    def _setup_signal_handlers(self) -> None:
        import contextlib

        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            with contextlib.suppress(NotImplementedError):
                loop.add_signal_handler(sig, self._handle_shutdown)

    def _handle_shutdown(self) -> None:
        logger.info("Nhận tín hiệu dừng, đang shutdown gracefully...")
        self._shutdown_event.set()
        if self._scheduler:
            self._scheduler.mark_finished()
