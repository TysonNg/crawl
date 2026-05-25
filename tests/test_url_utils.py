from crawl.net.url_utils import (
    get_base_domain,
    get_domain,
    is_same_domain,
    is_valid_crawl_url,
    normalize_url,
    resolve_url,
    url_fingerprint,
)


class TestNormalizeUrl:
    def test_lowercase_scheme_and_host(self) -> None:
        assert normalize_url("HTTP://Example.COM/path") == "http://example.com/path"

    def test_remove_fragment(self) -> None:
        result = normalize_url("https://example.com/page#section")
        assert "#" not in result

    def test_remove_trailing_slash(self) -> None:
        assert normalize_url("https://example.com/path/") == "https://example.com/path"

    def test_keep_root_slash(self) -> None:
        assert normalize_url("https://example.com/") == "https://example.com/"

    def test_sort_query_params(self) -> None:
        result = normalize_url("https://example.com/page?b=2&a=1")
        assert "a=1" in result
        assert result.index("a=1") < result.index("b=2")

    def test_strip_tracking_params(self) -> None:
        result = normalize_url(
            "https://example.com/page?id=1&utm_source=google",
            strip_params=["utm_source"],
        )
        assert "utm_source" not in result
        assert "id=1" in result


class TestUrlFingerprint:
    def test_same_url_same_fingerprint(self) -> None:
        assert url_fingerprint("https://example.com") == url_fingerprint("https://example.com")

    def test_different_url_different_fingerprint(self) -> None:
        assert url_fingerprint("https://a.com") != url_fingerprint("https://b.com")


class TestDomain:
    def test_get_domain(self) -> None:
        assert get_domain("https://www.example.com/path") == "www.example.com"

    def test_get_base_domain(self) -> None:
        assert get_base_domain("https://sub.example.com/path") == "example.com"

    def test_is_same_domain_strict(self) -> None:
        assert is_same_domain("https://example.com/a", "https://example.com/b")
        assert not is_same_domain("https://sub.example.com", "https://example.com")

    def test_is_same_domain_relaxed(self) -> None:
        assert is_same_domain("https://sub.example.com", "https://example.com", strict=False)


class TestResolveUrl:
    def test_relative_path(self) -> None:
        result = resolve_url("https://example.com/dir/page", "other")
        assert result == "https://example.com/dir/other"

    def test_absolute_path(self) -> None:
        result = resolve_url("https://example.com/dir/page", "/root")
        assert result == "https://example.com/root"

    def test_full_url(self) -> None:
        result = resolve_url("https://example.com", "https://other.com/page")
        assert result == "https://other.com/page"


class TestIsValidCrawlUrl:
    def test_valid_http(self) -> None:
        assert is_valid_crawl_url("https://example.com/page")

    def test_invalid_scheme(self) -> None:
        assert not is_valid_crawl_url("ftp://example.com/file")

    def test_skip_binary(self) -> None:
        assert not is_valid_crawl_url("https://example.com/file.pdf")
        assert not is_valid_crawl_url("https://example.com/file.zip")

    def test_no_netloc(self) -> None:
        assert not is_valid_crawl_url("/relative/path")
