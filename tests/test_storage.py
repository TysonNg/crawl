import pytest

from crawl.models import Page
from crawl.storage.database import Database


@pytest.fixture
async def db(tmp_path):
    database = Database(str(tmp_path / "test.db"))
    await database.connect()
    yield database
    await database.close()


@pytest.mark.asyncio
async def test_create_and_get_run(db: Database) -> None:
    await db.create_run("run-1", "hash123", "config: test")
    run = await db.get_run("run-1")
    assert run is not None
    assert run["id"] == "run-1"
    assert run["status"] == "running"


@pytest.mark.asyncio
async def test_save_and_list_pages(db: Database) -> None:
    await db.create_run("run-1", "hash123", "config: test")

    page = Page(url="https://example.com", title="Test", text="Content", html="<p>Content</p>")
    page_id = await db.save_page(
        run_id="run-1",
        page=page,
        url_hash="abc123",
        parent_url=None,
        depth=0,
        status_code=200,
        content_type="text/html",
        fetch_time_ms=100.0,
        fetcher="httpx",
    )
    assert page_id > 0


@pytest.mark.asyncio
async def test_frontier_save_and_load(db: Database) -> None:
    await db.create_run("run-1", "hash123", "config: test")

    entries = [
        {"url": "https://example.com/page1", "url_hash": "hash1", "depth": 1, "parent_url": None},
        {"url": "https://example.com/page2", "url_hash": "hash2", "depth": 1, "parent_url": None},
    ]
    await db.save_frontier_batch("run-1", entries)

    frontier = await db.load_frontier("run-1")
    assert len(frontier) == 2


@pytest.mark.asyncio
async def test_visited_save_and_load(db: Database) -> None:
    await db.create_run("run-1", "hash123", "config: test")

    visited = {"hash1", "hash2", "hash3"}
    await db.save_visited_batch("run-1", visited)

    loaded = await db.load_visited("run-1")
    assert loaded == visited


@pytest.mark.asyncio
async def test_list_runs(db: Database) -> None:
    await db.create_run("run-1", "hash123", "config: test")
    await db.create_run("run-2", "hash456", "config: test2")

    runs = await db.list_runs()
    assert len(runs) == 2
