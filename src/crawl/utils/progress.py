from __future__ import annotations

from rich.live import Live
from rich.table import Table

from crawl.models import CrawlStats


class ProgressDisplay:
    def __init__(self) -> None:
        self._live: Live | None = None

    def start(self) -> None:
        self._live = Live(self._build_table(CrawlStats(), 0), refresh_per_second=2)
        self._live.start()

    def update(self, stats: CrawlStats, queue_size: int) -> None:
        if self._live:
            self._live.update(self._build_table(stats, queue_size))

    def stop(self) -> None:
        if self._live:
            self._live.stop()
            self._live = None

    def _build_table(self, stats: CrawlStats, queue_size: int) -> Table:
        table = Table(show_header=False, box=None, pad_edge=False)
        table.add_column("key", style="bold cyan", width=16)
        table.add_column("value", style="green")
        table.add_row("Đã crawl", str(stats.pages_crawled))
        table.add_row("Lỗi", str(stats.pages_failed))
        table.add_row("Bỏ qua", str(stats.pages_skipped))
        table.add_row("Hàng đợi", str(queue_size))
        table.add_row("Tốc độ", f"{stats.pages_per_second:.1f} trang/s")
        table.add_row("Dung lượng", f"{stats.bytes_downloaded / 1024:.0f} KB")
        return table
