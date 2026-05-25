import tempfile

from crawl.config import build_config_from_cli, load_config


class TestBuildConfigFromCli:
    def test_default_config(self) -> None:
        config = build_config_from_cli(seeds=["https://example.com"])
        assert config.seeds == ["https://example.com"]
        assert config.crawl.max_depth == 3
        assert config.crawl.max_pages == 1000
        assert config.network.concurrent_requests == 10

    def test_custom_values(self) -> None:
        config = build_config_from_cli(
            seeds=["https://example.com"],
            depth=5,
            max_pages=500,
            browser=True,
            mirror=True,
        )
        assert config.crawl.max_depth == 5
        assert config.crawl.max_pages == 500
        assert config.browser.enabled is True
        assert config.extraction.mirror is True


class TestLoadConfig:
    def test_load_yaml(self) -> None:
        yaml_content = """
seeds:
  - "https://example.com"
crawl:
  max_depth: 5
  max_pages: 2000
network:
  user_agent: "TestBot/1.0"
"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write(yaml_content)
            f.flush()
            config = load_config(f.name)

        assert config.seeds == ["https://example.com"]
        assert config.crawl.max_depth == 5
        assert config.crawl.max_pages == 2000
        assert config.network.user_agent == "TestBot/1.0"

    def test_load_with_extraction_rules(self) -> None:
        yaml_content = """
seeds:
  - "https://example.com"
extraction:
  content: true
  links: true
  rules:
    - name: "product"
      url_pattern: "*/products/*"
      fields:
        - name: "title"
          selector: "h1"
          type: "text"
        - name: "price"
          selector: ".price"
          type: "text"
"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write(yaml_content)
            f.flush()
            config = load_config(f.name)

        assert len(config.extraction.rules) == 1
        rule = config.extraction.rules[0]
        assert rule.name == "product"
        assert len(rule.fields) == 2
        assert rule.fields[0].name == "title"
        assert rule.fields[0].selector == "h1"
