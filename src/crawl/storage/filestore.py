from __future__ import annotations

import mimetypes
from pathlib import Path
from urllib.parse import urlparse

from crawl.utils.log import get_logger

logger = get_logger("storage.filestore")


class FileStore:
    def __init__(self, base_path: str) -> None:
        self._base_path = Path(base_path)

    def _url_to_path(self, url: str, content_type: str = "") -> Path:
        parsed = urlparse(url)
        domain = parsed.netloc or "unknown"
        path = parsed.path.strip("/") or "index"

        if "." not in Path(path).name:
            ext = mimetypes.guess_extension(content_type.split(";")[0].strip()) or ".html"
            path = f"{path}{ext}"

        return self._base_path / domain / path

    async def save_mirror(self, url: str, body: bytes, content_type: str) -> str:
        file_path = self._url_to_path(url, content_type)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_bytes(body)
        logger.debug("Lưu mirror: %s → %s", url, file_path)
        return str(file_path)

    async def save_asset(self, url: str, body: bytes, content_type: str = "") -> str:
        file_path = self._url_to_path(url, content_type)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_bytes(body)
        logger.debug("Lưu asset: %s → %s", url, file_path)
        return str(file_path)

    async def save_text(self, filename: str, content: str) -> str:
        file_path = self._base_path / filename
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        return str(file_path)
