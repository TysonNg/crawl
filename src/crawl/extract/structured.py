from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup

from crawl.utils.log import get_logger

logger = get_logger("extract.structured")


def extract_tables(html: str) -> list[list[dict[str, Any]]]:
    soup = BeautifulSoup(html, "lxml")
    tables: list[list[dict[str, Any]]] = []

    for table in soup.find_all("table"):
        rows = _parse_table(table)
        if rows:
            tables.append(rows)

    return tables


def _parse_table(table: Any) -> list[dict[str, Any]]:
    headers: list[str] = []
    header_row = table.find("thead")
    if header_row:
        for th in header_row.find_all(["th", "td"]):
            headers.append(th.get_text(strip=True))

    body = table.find("tbody") or table
    rows: list[dict[str, Any]] = []

    for tr in body.find_all("tr"):
        cells = tr.find_all(["td", "th"])
        if not cells:
            continue

        if not headers:
            headers = [c.get_text(strip=True) for c in cells]
            continue

        row: dict[str, Any] = {}
        for i, cell in enumerate(cells):
            key = headers[i] if i < len(headers) else f"col_{i}"
            row[key] = cell.get_text(strip=True)
        rows.append(row)

    return rows


def extract_lists(html: str) -> list[list[str]]:
    soup = BeautifulSoup(html, "lxml")
    result: list[list[str]] = []

    for ul in soup.find_all(["ul", "ol"]):
        items = [li.get_text(strip=True) for li in ul.find_all("li", recursive=False)]
        if items:
            result.append(items)

    return result
