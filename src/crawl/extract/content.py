from __future__ import annotations

from bs4 import BeautifulSoup

from crawl.utils.log import get_logger

logger = get_logger("extract.content")

SKIP_TAGS = {"script", "style", "noscript", "header", "footer", "nav"}


def extract_title(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    title_tag = soup.find("title")
    if title_tag:
        return title_tag.get_text(strip=True)
    h1_tag = soup.find("h1")
    if h1_tag:
        return h1_tag.get_text(strip=True)
    return ""


def extract_metadata(html: str) -> dict[str, str]:
    soup = BeautifulSoup(html, "lxml")
    metadata: dict[str, str] = {}

    for meta in soup.find_all("meta"):
        name = meta.get("name", "") or meta.get("property", "")
        content = meta.get("content", "")
        if name and content:
            metadata[name.lower()] = content

    return metadata


def extract_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")

    for tag in soup.find_all(SKIP_TAGS):
        tag.decompose()

    text = soup.get_text(separator="\n", strip=True)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)
