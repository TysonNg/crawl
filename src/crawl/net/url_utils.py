from __future__ import annotations

import hashlib
from urllib.parse import parse_qs, urlencode, urljoin, urlparse, urlunparse


def normalize_url(url: str, strip_params: list[str] | None = None) -> str:
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()

    if not scheme:
        scheme = "https"
    if not netloc:
        return url

    path = parsed.path or "/"
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")

    query_params = parse_qs(parsed.query, keep_blank_values=True)
    if strip_params:
        for param in strip_params:
            query_params.pop(param, None)

    sorted_query = urlencode(sorted(query_params.items()), doseq=True)

    return urlunparse((scheme, netloc, path, "", sorted_query, ""))


def url_fingerprint(url: str) -> str:
    normalized = normalize_url(url)
    return hashlib.sha256(normalized.encode()).hexdigest()


def get_domain(url: str) -> str:
    return urlparse(url).netloc.lower()


def get_base_domain(url: str) -> str:
    domain = get_domain(url)
    parts = domain.split(".")
    if len(parts) >= 2:
        return ".".join(parts[-2:])
    return domain


def is_same_domain(url1: str, url2: str, strict: bool = True) -> bool:
    if strict:
        return get_domain(url1) == get_domain(url2)
    return get_base_domain(url1) == get_base_domain(url2)


def resolve_url(base_url: str, relative_url: str) -> str:
    resolved = urljoin(base_url, relative_url)
    return normalize_url(resolved)


def is_valid_crawl_url(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https", ""):
        return False
    if not parsed.netloc:
        return False
    skip_extensions = {
        ".pdf",
        ".zip",
        ".tar",
        ".gz",
        ".rar",
        ".exe",
        ".dmg",
        ".msi",
        ".mp3",
        ".mp4",
        ".avi",
        ".mov",
        ".wmv",
        ".doc",
        ".docx",
        ".xls",
        ".xlsx",
        ".ppt",
        ".pptx",
    }
    path_lower = parsed.path.lower()
    return all(not path_lower.endswith(ext) for ext in skip_extensions)
