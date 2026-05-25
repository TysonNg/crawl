from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class CrawlSettings:
    max_depth: int = 3
    max_pages: int = 1000
    strategy: str = "bfs"
    stay_on_domain: bool = True
    allowed_domains: list[str] = field(default_factory=list)
    excluded_paths: list[str] = field(default_factory=list)
    follow_redirects: bool = True
    strip_query_params: list[str] = field(
        default_factory=lambda: ["utm_source", "utm_medium", "utm_campaign", "ref"]
    )


@dataclass(frozen=True)
class NetworkSettings:
    user_agent: str = "CrawlBot/1.0"
    concurrent_requests: int = 10
    rate_limit: float = 2.0
    request_timeout: int = 30
    respect_robots_txt: bool = True
    retry_attempts: int = 3
    retry_backoff: float = 2.0
    proxy: str | None = None
    headers: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class BrowserSettings:
    enabled: bool = False
    engine: str = "chromium"
    wait_for: str = "networkidle"
    wait_timeout: int = 10
    pool_size: int = 3
    patterns: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class FieldRule:
    name: str
    selector: str = ""
    xpath: str = ""
    type: str = "text"
    attribute: str = ""
    multiple: bool = False
    transform: str | None = None


@dataclass(frozen=True)
class ExtractionRule:
    name: str
    url_pattern: str = "*"
    description: str = ""
    fields: list[FieldRule] = field(default_factory=list)


@dataclass(frozen=True)
class ExtractionSettings:
    content: bool = True
    links: bool = True
    assets: bool = False
    tables: bool = False
    mirror: bool = False
    rules: list[ExtractionRule] = field(default_factory=list)


@dataclass(frozen=True)
class OutputSettings:
    directory: str = "./output"
    formats: list[str] = field(default_factory=lambda: ["json"])
    database: bool = True
    database_path: str = "./output/crawl.db"
    mirror_directory: str = "./output/mirror"


@dataclass(frozen=True)
class LoggingSettings:
    level: str = "INFO"
    file: str | None = None
    format: str = "text"


@dataclass(frozen=True)
class CrawlConfig:
    seeds: list[str] = field(default_factory=list)
    crawl: CrawlSettings = field(default_factory=CrawlSettings)
    network: NetworkSettings = field(default_factory=NetworkSettings)
    browser: BrowserSettings = field(default_factory=BrowserSettings)
    extraction: ExtractionSettings = field(default_factory=ExtractionSettings)
    output: OutputSettings = field(default_factory=OutputSettings)
    logging: LoggingSettings = field(default_factory=LoggingSettings)


def _parse_field_rule(data: dict[str, Any]) -> FieldRule:
    return FieldRule(
        name=data["name"],
        selector=data.get("selector", ""),
        xpath=data.get("xpath", ""),
        type=data.get("type", "text"),
        attribute=data.get("attribute", ""),
        multiple=data.get("multiple", False),
        transform=data.get("transform"),
    )


def _parse_extraction_rules(rules_data: list[dict[str, Any]]) -> list[ExtractionRule]:
    result: list[ExtractionRule] = []
    for rule in rules_data:
        fields = [_parse_field_rule(f) for f in rule.get("fields", [])]
        result.append(
            ExtractionRule(
                name=rule["name"],
                url_pattern=rule.get("url_pattern", "*"),
                description=rule.get("description", ""),
                fields=fields,
            )
        )
    return result


def load_config(path: str | Path) -> CrawlConfig:
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return _build_config(data)


def _build_config(data: dict[str, Any]) -> CrawlConfig:
    crawl_data = data.get("crawl", {})
    network_data = data.get("network", {})
    browser_data = data.get("browser", {})
    extraction_data = data.get("extraction", {})
    output_data = data.get("output", {})
    logging_data = data.get("logging", {})

    rules = _parse_extraction_rules(extraction_data.pop("rules", []))

    return CrawlConfig(
        seeds=data.get("seeds", []),
        crawl=CrawlSettings(**crawl_data),
        network=NetworkSettings(**network_data),
        browser=BrowserSettings(**browser_data),
        extraction=ExtractionSettings(rules=rules, **extraction_data),
        output=OutputSettings(**output_data),
        logging=LoggingSettings(**logging_data),
    )


def build_config_from_cli(
    seeds: list[str],
    depth: int = 3,
    max_pages: int = 1000,
    output: str = "./output",
    formats: list[str] | None = None,
    browser: bool = False,
    mirror: bool = False,
    rate_limit: float = 2.0,
    concurrency: int = 10,
    user_agent: str = "CrawlBot/1.0",
    no_robots: bool = False,
    strategy: str = "bfs",
    db_path: str | None = None,
    verbose: int = 0,
) -> CrawlConfig:
    level = "DEBUG" if verbose >= 2 else ("INFO" if verbose <= 0 else "DEBUG")

    return CrawlConfig(
        seeds=seeds,
        crawl=CrawlSettings(max_depth=depth, max_pages=max_pages, strategy=strategy),
        network=NetworkSettings(
            user_agent=user_agent,
            concurrent_requests=concurrency,
            rate_limit=rate_limit,
            respect_robots_txt=not no_robots,
        ),
        browser=BrowserSettings(enabled=browser),
        extraction=ExtractionSettings(mirror=mirror),
        output=OutputSettings(
            directory=output,
            formats=formats or ["json"],
            database_path=db_path or f"{output}/crawl.db",
            mirror_directory=f"{output}/mirror",
        ),
        logging=LoggingSettings(level=level),
    )


def merge_config_with_cli(config: CrawlConfig, **overrides: Any) -> CrawlConfig:
    data: dict[str, Any] = {
        "seeds": config.seeds,
        "crawl": {},
        "network": {},
        "browser": {},
        "extraction": {},
        "output": {},
        "logging": {},
    }

    cli_mapping = {
        "depth": ("crawl", "max_depth"),
        "max_pages": ("crawl", "max_pages"),
        "strategy": ("crawl", "strategy"),
        "concurrency": ("network", "concurrent_requests"),
        "rate_limit": ("network", "rate_limit"),
        "user_agent": ("network", "user_agent"),
        "browser": ("browser", "enabled"),
        "mirror": ("extraction", "mirror"),
        "output": ("output", "directory"),
        "formats": ("output", "formats"),
    }

    for cli_key, (section, field_name) in cli_mapping.items():
        if cli_key in overrides and overrides[cli_key] is not None:
            data[section][field_name] = overrides[cli_key]

    return config
