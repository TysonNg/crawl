from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import aiosqlite

from crawl.models import CrawlStats, Page
from crawl.utils.log import get_logger

logger = get_logger("storage.database")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS crawl_runs (
    id              TEXT PRIMARY KEY,
    started_at      TEXT NOT NULL,
    finished_at     TEXT,
    status          TEXT NOT NULL DEFAULT 'running',
    config_hash     TEXT NOT NULL,
    config_yaml     TEXT NOT NULL,
    pages_crawled   INTEGER DEFAULT 0,
    pages_failed    INTEGER DEFAULT 0,
    pages_skipped   INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS pages (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id          TEXT NOT NULL REFERENCES crawl_runs(id),
    url             TEXT NOT NULL,
    url_hash        TEXT NOT NULL,
    parent_url      TEXT,
    depth           INTEGER NOT NULL,
    status_code     INTEGER,
    content_type    TEXT,
    title           TEXT,
    text_content    TEXT,
    html_length     INTEGER,
    fetch_time_ms   REAL,
    fetched_at      TEXT,
    error           TEXT,
    fetcher         TEXT,
    UNIQUE(run_id, url_hash)
);

CREATE INDEX IF NOT EXISTS idx_pages_run_url ON pages(run_id, url_hash);
CREATE INDEX IF NOT EXISTS idx_pages_run_status ON pages(run_id, status_code);

CREATE TABLE IF NOT EXISTS extracted_data (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id          TEXT NOT NULL REFERENCES crawl_runs(id),
    page_id         INTEGER NOT NULL REFERENCES pages(id),
    rule_name       TEXT NOT NULL,
    data_json       TEXT NOT NULL,
    extracted_at    TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_extracted_run_rule ON extracted_data(run_id, rule_name);

CREATE TABLE IF NOT EXISTS assets (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id          TEXT NOT NULL REFERENCES crawl_runs(id),
    page_id         INTEGER NOT NULL REFERENCES pages(id),
    url             TEXT NOT NULL,
    url_hash        TEXT NOT NULL,
    asset_type      TEXT NOT NULL,
    local_path      TEXT,
    downloaded      INTEGER DEFAULT 0,
    UNIQUE(run_id, url_hash)
);

CREATE TABLE IF NOT EXISTS frontier (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id          TEXT NOT NULL,
    url             TEXT NOT NULL,
    url_hash        TEXT NOT NULL,
    depth           INTEGER NOT NULL,
    parent_url      TEXT,
    priority        REAL DEFAULT 0.0,
    status          TEXT DEFAULT 'pending',
    created_at      TEXT NOT NULL,
    UNIQUE(run_id, url_hash)
);

CREATE INDEX IF NOT EXISTS idx_frontier_pending ON frontier(run_id, status, priority);

CREATE TABLE IF NOT EXISTS visited (
    run_id          TEXT NOT NULL,
    url_hash        TEXT NOT NULL,
    PRIMARY KEY (run_id, url_hash)
);
"""


class Database:
    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        self._conn: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = await aiosqlite.connect(self._db_path)
        await self._conn.execute("PRAGMA journal_mode=WAL")
        await self._conn.execute("PRAGMA foreign_keys=ON")
        await self._conn.executescript(SCHEMA_SQL)
        await self._conn.commit()
        logger.info("Kết nối database: %s", self._db_path)

    async def close(self) -> None:
        if self._conn:
            await self._conn.close()
            self._conn = None

    @property
    def conn(self) -> aiosqlite.Connection:
        if not self._conn:
            raise RuntimeError("Database chưa kết nối. Gọi connect() trước.")
        return self._conn

    async def create_run(self, run_id: str, config_hash: str, config_yaml: str) -> None:
        await self.conn.execute(
            "INSERT INTO crawl_runs (id, started_at, status, config_hash, config_yaml) "
            "VALUES (?, ?, 'running', ?, ?)",
            (run_id, datetime.now().isoformat(), config_hash, config_yaml),
        )
        await self.conn.commit()

    async def finish_run(self, run_id: str, stats: CrawlStats) -> None:
        await self.conn.execute(
            "UPDATE crawl_runs SET finished_at=?, status='completed', "
            "pages_crawled=?, pages_failed=?, pages_skipped=? WHERE id=?",
            (
                datetime.now().isoformat(),
                stats.pages_crawled,
                stats.pages_failed,
                stats.pages_skipped,
                run_id,
            ),
        )
        await self.conn.commit()

    async def fail_run(self, run_id: str, stats: CrawlStats) -> None:
        await self.conn.execute(
            "UPDATE crawl_runs SET finished_at=?, status='failed', "
            "pages_crawled=?, pages_failed=?, pages_skipped=? WHERE id=?",
            (
                datetime.now().isoformat(),
                stats.pages_crawled,
                stats.pages_failed,
                stats.pages_skipped,
                run_id,
            ),
        )
        await self.conn.commit()

    async def save_page(
        self,
        run_id: str,
        page: Page,
        url_hash: str,
        parent_url: str | None,
        depth: int,
        status_code: int | None,
        content_type: str,
        fetch_time_ms: float,
        fetcher: str,
        error: str | None = None,
    ) -> int:
        cursor = await self.conn.execute(
            "INSERT OR IGNORE INTO pages "
            "(run_id, url, url_hash, parent_url, depth, status_code, content_type, "
            "title, text_content, html_length, fetch_time_ms, fetched_at, error, fetcher) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                run_id,
                page.url,
                url_hash,
                parent_url,
                depth,
                status_code,
                content_type,
                page.title,
                page.text,
                len(page.html),
                fetch_time_ms,
                datetime.now().isoformat(),
                error,
                fetcher,
            ),
        )
        await self.conn.commit()
        return cursor.lastrowid or 0

    async def save_extracted(
        self, run_id: str, page_id: int, rule_name: str, data: dict[str, Any]
    ) -> None:
        await self.conn.execute(
            "INSERT INTO extracted_data (run_id, page_id, rule_name, data_json, extracted_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                run_id,
                page_id,
                rule_name,
                json.dumps(data, ensure_ascii=False),
                datetime.now().isoformat(),
            ),
        )
        await self.conn.commit()

    async def save_frontier_batch(self, run_id: str, entries: list[dict[str, Any]]) -> None:
        await self.conn.executemany(
            "INSERT OR IGNORE INTO frontier "
            "(run_id, url, url_hash, depth, parent_url, priority, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)",
            [
                (
                    run_id,
                    e["url"],
                    e["url_hash"],
                    e["depth"],
                    e.get("parent_url"),
                    e.get("priority", 0.0),
                    datetime.now().isoformat(),
                )
                for e in entries
            ],
        )
        await self.conn.commit()

    async def save_visited_batch(self, run_id: str, url_hashes: set[str]) -> None:
        await self.conn.executemany(
            "INSERT OR IGNORE INTO visited (run_id, url_hash) VALUES (?, ?)",
            [(run_id, h) for h in url_hashes],
        )
        await self.conn.commit()

    async def load_frontier(self, run_id: str) -> list[dict[str, Any]]:
        cursor = await self.conn.execute(
            "SELECT url, url_hash, depth, parent_url, priority "
            "FROM frontier WHERE run_id=? AND status IN ('pending', 'in_progress') "
            "ORDER BY priority",
            (run_id,),
        )
        rows = await cursor.fetchall()
        return [
            {"url": r[0], "url_hash": r[1], "depth": r[2], "parent_url": r[3], "priority": r[4]}
            for r in rows
        ]

    async def load_visited(self, run_id: str) -> set[str]:
        cursor = await self.conn.execute("SELECT url_hash FROM visited WHERE run_id=?", (run_id,))
        rows = await cursor.fetchall()
        return {r[0] for r in rows}

    async def get_run(self, run_id: str) -> dict[str, Any] | None:
        cursor = await self.conn.execute("SELECT * FROM crawl_runs WHERE id=?", (run_id,))
        row = await cursor.fetchone()
        if not row:
            return None
        cols = [d[0] for d in cursor.description]
        return dict(zip(cols, row, strict=False))

    async def list_runs(self) -> list[dict[str, Any]]:
        cursor = await self.conn.execute(
            "SELECT id, started_at, finished_at, status, pages_crawled, pages_failed "
            "FROM crawl_runs ORDER BY started_at DESC"
        )
        rows = await cursor.fetchall()
        cols = [d[0] for d in cursor.description]
        return [dict(zip(cols, row, strict=False)) for row in rows]

    async def get_extracted_data(
        self, run_id: str, rule_name: str | None = None
    ) -> list[dict[str, Any]]:
        if rule_name:
            cursor = await self.conn.execute(
                "SELECT data_json FROM extracted_data WHERE run_id=? AND rule_name=?",
                (run_id, rule_name),
            )
        else:
            cursor = await self.conn.execute(
                "SELECT rule_name, data_json FROM extracted_data WHERE run_id=?",
                (run_id,),
            )
        rows = await cursor.fetchall()
        if rule_name:
            return [json.loads(r[0]) for r in rows]
        return [{"rule": r[0], **json.loads(r[1])} for r in rows]
