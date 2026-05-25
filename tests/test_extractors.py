from crawl.extract.assets import extract_assets
from crawl.extract.content import extract_metadata, extract_text, extract_title
from crawl.extract.links import extract_links, extract_page_links
from crawl.extract.structured import extract_tables

BASE_URL = "https://example.com"


class TestExtractTitle:
    def test_from_title_tag(self, sample_html: str) -> None:
        assert extract_title(sample_html) == "Trang mẫu"

    def test_fallback_to_h1(self) -> None:
        html = "<html><body><h1>Heading</h1></body></html>"
        assert extract_title(html) == "Heading"

    def test_empty_html(self) -> None:
        assert extract_title("<html></html>") == ""


class TestExtractText:
    def test_strips_scripts_and_styles(self) -> None:
        html = "<html><style>body{}</style><script>alert(1)</script><p>Hello</p></html>"
        text = extract_text(html)
        assert "Hello" in text
        assert "alert" not in text
        assert "body{}" not in text

    def test_extracts_paragraphs(self, sample_html: str) -> None:
        text = extract_text(sample_html)
        assert "Nội dung trang mẫu" in text


class TestExtractMetadata:
    def test_extracts_description(self, sample_html: str) -> None:
        meta = extract_metadata(sample_html)
        assert meta["description"] == "Mô tả trang mẫu"


class TestExtractLinks:
    def test_finds_page_links(self, sample_html: str) -> None:
        links = extract_page_links(sample_html, BASE_URL)
        assert "https://example.com/page1" in links
        assert "https://example.com/page2" in links

    def test_resolves_relative_urls(self, sample_html: str) -> None:
        links = extract_page_links(sample_html, BASE_URL)
        assert all(link.startswith("https://") for link in links)

    def test_skips_javascript_and_mailto(self, sample_html: str) -> None:
        links = extract_page_links(sample_html, BASE_URL)
        assert not any("javascript:" in link for link in links)
        assert not any("mailto:" in link for link in links)

    def test_includes_assets_when_requested(self, sample_html: str) -> None:
        links = extract_links(sample_html, BASE_URL, include_assets=True)
        assert any("/js/app.js" in link for link in links)


class TestExtractTables:
    def test_extracts_table_data(self, sample_html: str) -> None:
        tables = extract_tables(sample_html)
        assert len(tables) == 1
        assert tables[0][0]["Tên"] == "Sản phẩm A"
        assert tables[0][0]["Giá"] == "100"
        assert tables[0][1]["Tên"] == "Sản phẩm B"


class TestExtractAssets:
    def test_finds_images(self, sample_html: str) -> None:
        assets = extract_assets(sample_html, BASE_URL)
        image_urls = [a.url for a in assets if a.asset_type == "image"]
        assert any("logo.png" in u for u in image_urls)

    def test_finds_css(self, sample_html: str) -> None:
        assets = extract_assets(sample_html, BASE_URL)
        css_urls = [a.url for a in assets if a.asset_type == "css"]
        assert any("style.css" in u for u in css_urls)

    def test_finds_js(self, sample_html: str) -> None:
        assets = extract_assets(sample_html, BASE_URL)
        js_urls = [a.url for a in assets if a.asset_type == "js"]
        assert any("app.js" in u for u in js_urls)
