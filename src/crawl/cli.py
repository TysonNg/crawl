from __future__ import annotations

import asyncio
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

from crawl.config import build_config_from_cli, load_config
from crawl.engine.crawler import CrawlEngine
from crawl.models import CrawlStats
from crawl.storage.database import Database
from crawl.storage.exporters import create_exporter
from crawl.utils.log import setup_logging

console = Console()


@click.group()
@click.version_option(package_name="crawl")
def main() -> None:
    """Crawl - Web crawler tool."""


@main.command()
@click.argument("urls", nargs=-1)
@click.option(
    "-c",
    "--config",
    "config_path",
    type=click.Path(exists=True),
    help="File config YAML",
)
@click.option("-d", "--depth", default=3, show_default=True, help="Max crawl depth")
@click.option("-n", "--max-pages", default=1000, show_default=True, help="Max pages to crawl")
@click.option("-o", "--output", default="./output", show_default=True, help="Output directory")
@click.option(
    "-f",
    "--format",
    "formats",
    default="json",
    show_default=True,
    help="Output formats: json,csv,jsonl",
)
@click.option("--browser", is_flag=True, help="Enable Playwright for JS rendering")
@click.option("--mirror", is_flag=True, help="Download full mirror (HTML + assets)")
@click.option("--rate-limit", default=2.0, show_default=True, help="Requests/sec/domain")
@click.option("--concurrency", default=10, show_default=True, help="Max concurrent requests")
@click.option("--user-agent", default="CrawlBot/1.0", show_default=True, help="User-Agent string")
@click.option("--no-robots", is_flag=True, help="Ignore robots.txt")
@click.option("--strategy", type=click.Choice(["bfs", "dfs"]), default="bfs", show_default=True)
@click.option("--resume", "resume_id", help="Resume a previous crawl run")
@click.option("--db", "db_path", help="SQLite database path")
@click.option("-v", "--verbose", count=True, help="Increase log verbosity (-v, -vv)")
@click.option("-q", "--quiet", is_flag=True, help="Suppress progress output")
def run(
    urls: tuple[str, ...],
    config_path: str | None,
    depth: int,
    max_pages: int,
    output: str,
    formats: str,
    browser: bool,
    mirror: bool,
    rate_limit: float,
    concurrency: int,
    user_agent: str,
    no_robots: bool,
    strategy: str,
    resume_id: str | None,
    db_path: str | None,
    verbose: int,
    quiet: bool,
) -> None:
    """Start crawling one or more URLs."""
    if config_path:
        config = load_config(config_path)
    elif urls:
        format_list = [f.strip() for f in formats.split(",")]
        config = build_config_from_cli(
            seeds=list(urls),
            depth=depth,
            max_pages=max_pages,
            output=output,
            formats=format_list,
            browser=browser,
            mirror=mirror,
            rate_limit=rate_limit,
            concurrency=concurrency,
            user_agent=user_agent,
            no_robots=no_robots,
            strategy=strategy,
            db_path=db_path,
            verbose=verbose,
        )
    else:
        raise click.UsageError("Need at least 1 URL or --config file")

    level = "WARNING" if quiet else ("DEBUG" if verbose >= 2 else "INFO")
    setup_logging(level=level, log_file=config.logging.file, fmt=config.logging.format)

    Path(config.output.directory).mkdir(parents=True, exist_ok=True)

    engine = CrawlEngine(config)
    stats = asyncio.run(engine.run(resume_id=resume_id))

    if not quiet:
        console.print()
        _print_stats(stats)


def _print_stats(stats: CrawlStats) -> None:

    table = Table(title="Kết quả crawl", show_header=False)
    table.add_column("Metric", style="bold cyan")
    table.add_column("Value", style="green")
    table.add_row("Trang đã crawl", str(stats.pages_crawled))
    table.add_row("Trang lỗi", str(stats.pages_failed))
    table.add_row("Trang bỏ qua", str(stats.pages_skipped))
    table.add_row("Dung lượng", f"{stats.bytes_downloaded / 1024 / 1024:.1f} MB")
    table.add_row("Thời gian", f"{stats.duration_seconds:.1f}s")
    table.add_row("Tốc độ", f"{stats.pages_per_second:.1f} trang/s")
    console.print(table)


@main.group()
def config() -> None:
    """Manage config files."""


@config.command("init")
@click.option(
    "-o",
    "--output",
    default="crawl.yaml",
    show_default=True,
    help="Output file path",
)
def config_init(output: str) -> None:
    """Generate a starter config file."""
    import shutil

    example = Path(__file__).parent.parent.parent / "crawl.example.yaml"
    if example.exists():
        shutil.copy(example, output)
    else:
        import yaml

        from crawl.config import CrawlConfig

        default = CrawlConfig(seeds=["https://example.com"])
        Path(output).write_text(
            yaml.dump(default.__dict__, default_flow_style=False, allow_unicode=True),
            encoding="utf-8",
        )
    console.print(f"[green]Tạo file config: {output}[/green]")


@config.command("validate")
@click.argument("path", type=click.Path(exists=True))
def config_validate(path: str) -> None:
    """Validate a config file."""
    try:
        cfg = load_config(path)
        console.print("[green]Config hợp lệ![/green]")
        console.print(f"  Seeds: {len(cfg.seeds)}")
        console.print(f"  Max depth: {cfg.crawl.max_depth}")
        console.print(f"  Max pages: {cfg.crawl.max_pages}")
        console.print(f"  Browser: {'Có' if cfg.browser.enabled else 'Không'}")
        console.print(f"  Extraction rules: {len(cfg.extraction.rules)}")
    except Exception as e:
        console.print(f"[red]Config không hợp lệ: {e}[/red]")
        raise SystemExit(1) from e


@main.command()
@click.argument("run_id")
@click.option("--format", "fmt", default="json", type=click.Choice(["json", "csv", "jsonl"]))
@click.option("--rule", help="Extraction rule name to export")
@click.option("-o", "--output", "output_path", required=True, help="Output file path")
@click.option(
    "--db",
    "db_path",
    default="./output/crawl.db",
    show_default=True,
    help="Database path",
)
def export(run_id: str, fmt: str, rule: str | None, output_path: str, db_path: str) -> None:
    """Export data from a completed crawl run."""

    async def _export() -> None:
        db = Database(db_path)
        await db.connect()
        try:
            data = await db.get_extracted_data(run_id, rule)
            if not data:
                console.print("[yellow]Không có data để export[/yellow]")
                return

            exporter = create_exporter(fmt, output_path)
            await exporter.write(data)
            await exporter.flush()
            console.print(f"[green]Xuất {len(data)} bản ghi → {output_path}[/green]")
        finally:
            await db.close()

    asyncio.run(_export())


@main.command()
@click.option(
    "--db",
    "db_path",
    default="./output/crawl.db",
    show_default=True,
    help="Database path",
)
def status(db_path: str) -> None:
    """Show crawl run history."""

    async def _status() -> None:
        db = Database(db_path)
        await db.connect()
        try:
            runs = await db.list_runs()
            if not runs:
                console.print("[yellow]Chưa có crawl run nào[/yellow]")
                return

            table = Table(title="Crawl Runs")
            table.add_column("ID", style="cyan", max_width=8)
            table.add_column("Bắt đầu", style="green")
            table.add_column("Kết thúc")
            table.add_column("Trạng thái", style="bold")
            table.add_column("Trang", justify="right")
            table.add_column("Lỗi", justify="right", style="red")

            for r in runs:
                table.add_row(
                    r["id"][:8],
                    r["started_at"][:19],
                    (r["finished_at"] or "")[:19],
                    r["status"],
                    str(r["pages_crawled"]),
                    str(r["pages_failed"]),
                )

            console.print(table)
        finally:
            await db.close()

    asyncio.run(_status())
