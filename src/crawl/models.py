from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class FetcherType(Enum):
    HTTPX = "httpx"
    PLAYWRIGHT = "playwright"


@dataclass
class CrawlRequest:
    url: str
    depth: int = 0
    parent_url: str | None = None
    retry_count: int = 0
    use_browser: bool = False


@dataclass
class CrawlResult:
    request: CrawlRequest
    status_code: int | None = None
    headers: dict[str, str] = field(default_factory=dict)
    body: bytes = b""
    text: str = ""
    content_type: str = ""
    fetched_at: datetime = field(default_factory=datetime.now)
    fetch_time_ms: float = 0.0
    fetcher: FetcherType = FetcherType.HTTPX
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None and self.status_code is not None and self.status_code < 400

    @property
    def is_html(self) -> bool:
        return "text/html" in self.content_type


@dataclass
class Asset:
    url: str
    asset_type: str  # css, js, image, font, document
    local_path: str | None = None


@dataclass
class Page:
    url: str
    title: str = ""
    text: str = ""
    html: str = ""
    links: list[str] = field(default_factory=list)
    assets: list[Asset] = field(default_factory=list)
    extracted: dict[str, list[dict]] = field(default_factory=dict)
    tables: list[list[dict]] = field(default_factory=list)
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass
class CrawlStats:
    pages_crawled: int = 0
    pages_failed: int = 0
    pages_skipped: int = 0
    bytes_downloaded: int = 0
    start_time: datetime | None = None
    end_time: datetime | None = None

    @property
    def duration_seconds(self) -> float:
        if self.start_time and self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return 0.0

    @property
    def pages_per_second(self) -> float:
        if self.duration_seconds > 0:
            return self.pages_crawled / self.duration_seconds
        return 0.0
