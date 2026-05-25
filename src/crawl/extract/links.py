from __future__ import annotations

from bs4 import BeautifulSoup

from crawl.net.url_utils import is_valid_crawl_url, resolve_url
from crawl.utils.log import get_logger

logger = get_logger("extract.links")

LINK_TAGS = {
    "a": "href",
    "area": "href",
}

ASSET_LINK_TAGS = {
    "link": "href",
    "script": "src",
    "img": "src",
    "source": "src",
    "video": "src",
    "audio": "src",
    "iframe": "src",
}


def extract_links(
    html: str,
    base_url: str,
    include_assets: bool = False,
) -> list[str]:
    soup = BeautifulSoup(html, "lxml")
    urls: set[str] = set()

    tags_to_check = dict(LINK_TAGS)
    if include_assets:
        tags_to_check.update(ASSET_LINK_TAGS)

    for tag_name, attr_name in tags_to_check.items():
        for tag in soup.find_all(tag_name, **{attr_name: True}):
            raw_url = tag.get(attr_name, "")
            if not raw_url or raw_url.startswith(("#", "javascript:", "mailto:", "tel:", "data:")):
                continue

            resolved = resolve_url(base_url, raw_url)
            if is_valid_crawl_url(resolved):
                urls.add(resolved)

    return sorted(urls)


def extract_page_links(html: str, base_url: str) -> list[str]:
    return extract_links(html, base_url, include_assets=False)
