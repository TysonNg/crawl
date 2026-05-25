from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Protocol

from crawl.utils.log import get_logger

logger = get_logger("storage.exporters")


class Exporter(Protocol):
    async def write(self, data: list[dict[str, Any]]) -> None: ...
    async def flush(self) -> None: ...


class JsonExporter:
    def __init__(self, output_path: str) -> None:
        self._path = Path(output_path)
        self._buffer: list[dict[str, Any]] = []

    async def write(self, data: list[dict[str, Any]]) -> None:
        self._buffer.extend(data)

    async def flush(self) -> None:
        if not self._buffer:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(
            json.dumps(self._buffer, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info("Xuất JSON: %d bản ghi → %s", len(self._buffer), self._path)


class JsonlExporter:
    def __init__(self, output_path: str) -> None:
        self._path = Path(output_path)
        self._buffer: list[dict[str, Any]] = []

    async def write(self, data: list[dict[str, Any]]) -> None:
        self._buffer.extend(data)

    async def flush(self) -> None:
        if not self._buffer:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._path, "w", encoding="utf-8") as f:
            for item in self._buffer:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
        logger.info("Xuất JSONL: %d bản ghi → %s", len(self._buffer), self._path)


class CsvExporter:
    def __init__(self, output_path: str) -> None:
        self._path = Path(output_path)
        self._buffer: list[dict[str, Any]] = []

    async def write(self, data: list[dict[str, Any]]) -> None:
        self._buffer.extend(data)

    async def flush(self) -> None:
        if not self._buffer:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)

        fieldnames: list[str] = []
        for item in self._buffer:
            for key in item:
                if key not in fieldnames:
                    fieldnames.append(key)

        with open(self._path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(self._buffer)
        logger.info("Xuất CSV: %d bản ghi → %s", len(self._buffer), self._path)


class DomainExporterGroup:
    """Tự động tạo exporter riêng cho mỗi domain."""

    def __init__(self, output_dir: str, formats: list[str]) -> None:
        self._output_dir = Path(output_dir)
        self._formats = formats
        self._exporters: dict[str, list[Exporter]] = {}

    def _get_exporters(self, domain: str) -> list[Exporter]:
        if domain not in self._exporters:
            domain_dir = self._output_dir / domain
            self._exporters[domain] = [
                create_exporter(fmt, str(domain_dir / f"crawl_data.{fmt}"))
                for fmt in self._formats
            ]
        return self._exporters[domain]

    async def write(self, domain: str, data: list[dict[str, Any]]) -> None:
        for exporter in self._get_exporters(domain):
            await exporter.write(data)

    async def flush(self) -> None:
        for exporters in self._exporters.values():
            for exporter in exporters:
                await exporter.flush()


def create_exporter(fmt: str, output_path: str) -> Exporter:
    exporters: dict[str, type] = {
        "json": JsonExporter,
        "jsonl": JsonlExporter,
        "csv": CsvExporter,
    }
    exporter_cls = exporters.get(fmt)
    if not exporter_cls:
        raise ValueError(f"Định dạng không hỗ trợ: {fmt}. Chọn: {', '.join(exporters)}")
    return exporter_cls(output_path)
