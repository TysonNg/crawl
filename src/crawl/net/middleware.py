from __future__ import annotations

import asyncio

import httpx

from crawl.config import NetworkSettings
from crawl.utils.log import get_logger

logger = get_logger("net.middleware")

HTTP_RETRY_CODES = {429, 500, 502, 503, 504}


def build_default_headers(settings: NetworkSettings) -> dict[str, str]:
    headers = {
        "User-Agent": settings.user_agent,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
    }
    headers.update(settings.headers)
    return headers


def build_httpx_client(settings: NetworkSettings) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        headers=build_default_headers(settings),
        timeout=httpx.Timeout(settings.request_timeout),
        follow_redirects=True,
        http2=True,
        proxy=settings.proxy,
        limits=httpx.Limits(
            max_connections=settings.concurrent_requests * 2,
            max_keepalive_connections=settings.concurrent_requests,
        ),
    )


async def fetch_with_retry(
    client: httpx.AsyncClient,
    url: str,
    settings: NetworkSettings,
) -> httpx.Response:
    last_error: Exception | None = None

    for attempt in range(settings.retry_attempts):
        try:
            response = await client.get(url)

            if response.status_code not in HTTP_RETRY_CODES:
                return response

            delay = _calculate_retry_delay(response, settings, attempt)
            logger.warning(
                "HTTP %d cho %s, thử lại sau %.1fs (lần %d/%d)",
                response.status_code,
                url,
                delay,
                attempt + 1,
                settings.retry_attempts,
            )
            await asyncio.sleep(delay)

        except (httpx.TimeoutException, httpx.ConnectError, httpx.ReadError) as e:
            last_error = e
            if attempt < settings.retry_attempts - 1:
                delay = settings.retry_backoff**attempt
                logger.warning(
                    "Lỗi kết nối %s cho %s, thử lại sau %.1fs (lần %d/%d)",
                    type(e).__name__,
                    url,
                    delay,
                    attempt + 1,
                    settings.retry_attempts,
                )
                await asyncio.sleep(delay)

    if last_error:
        raise last_error
    return response  # type: ignore[possibly-undefined]


def _calculate_retry_delay(
    response: httpx.Response,
    settings: NetworkSettings,
    attempt: int,
) -> float:
    if response.status_code == 429:
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                return float(retry_after)
            except ValueError:
                pass
    return settings.retry_backoff**attempt


def detect_content_type(response: httpx.Response) -> str:
    return response.headers.get("content-type", "").split(";")[0].strip().lower()


def decode_response_text(response: httpx.Response) -> str:
    content_type = response.headers.get("content-type", "")
    if "charset=" in content_type:
        charset = content_type.split("charset=")[-1].strip().strip('"')
        try:
            return response.content.decode(charset)
        except (UnicodeDecodeError, LookupError):
            pass
    return response.text
