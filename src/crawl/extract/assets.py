from __future__ import annotations

from bs4 import BeautifulSoup

from crawl.models import Asset
from crawl.net.url_utils import resolve_url
from crawl.utils.log import get_logger

logger = get_logger("extract.assets")

ASSET_MAP: dict[str, dict[str, str]] = {
    "img": {"attr": "src", "type": "image"},
    "script": {"attr": "src", "type": "js"},
    "video": {"attr": "src", "type": "video"},
    "audio": {"attr": "src", "type": "audio"},
    "source": {"attr": "src", "type": "media"},
}

LINK_REL_MAP: dict[str, str] = {
    "stylesheet": "css",
    "icon": "image",
    "shortcut icon": "image",
    "preload": "font",
}


def extract_assets(html: str, base_url: str) -> list[Asset]:
    soup = BeautifulSoup(html, "lxml")
    assets: list[Asset] = []
    seen: set[str] = set()

    for tag_name, info in ASSET_MAP.items():
        for tag in soup.find_all(tag_name, **{info["attr"]: True}):
            raw_url = tag.get(info["attr"], "")
            if not raw_url or raw_url.startswith("data:"):
                continue
            url = resolve_url(base_url, raw_url)
            if url not in seen:
                seen.add(url)
                assets.append(Asset(url=url, asset_type=info["type"]))

    for link in soup.find_all("link", href=True):
        rel = " ".join(link.get("rel", []))
        asset_type = LINK_REL_MAP.get(rel)
        if not asset_type:
            continue
        raw_url = link.get("href", "")
        if not raw_url:
            continue
        url = resolve_url(base_url, raw_url)
        if url not in seen:
            seen.add(url)
            assets.append(Asset(url=url, asset_type=asset_type))

    return assets
