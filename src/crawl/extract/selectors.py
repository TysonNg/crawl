from __future__ import annotations

from fnmatch import fnmatch
from typing import Any

from bs4 import BeautifulSoup
from lxml import etree

from crawl.config import ExtractionRule, FieldRule
from crawl.utils.log import get_logger

logger = get_logger("extract.selectors")


def _extract_by_css(soup: BeautifulSoup, rule: FieldRule) -> Any:
    if rule.multiple:
        elements = soup.select(rule.selector)
        return [_get_value(el, rule) for el in elements]

    element = soup.select_one(rule.selector)
    if element is None:
        return None
    return _get_value(element, rule)


def _extract_by_xpath(html: str, rule: FieldRule) -> Any:
    try:
        tree = etree.HTML(html)
    except Exception:
        return None

    results = tree.xpath(rule.xpath)
    if not results:
        return None

    if rule.multiple:
        return [_xpath_value(r, rule) for r in results]

    return _xpath_value(results[0], rule)


def _get_value(element: Any, rule: FieldRule) -> str:
    if rule.type == "attribute" and rule.attribute:
        return element.get(rule.attribute, "")
    if rule.type == "html":
        return str(element)
    return element.get_text(strip=True)


def _xpath_value(result: Any, rule: FieldRule) -> str:
    if isinstance(result, str):
        return result
    if hasattr(result, "text"):
        if rule.type == "html":
            return etree.tostring(result, encoding="unicode")
        return result.text or ""
    return str(result)


def apply_rules(
    html: str, url: str, rules: list[ExtractionRule]
) -> dict[str, list[dict[str, Any]]]:
    extracted: dict[str, list[dict[str, Any]]] = {}
    soup = BeautifulSoup(html, "lxml")

    for rule in rules:
        if rule.url_pattern != "*" and not fnmatch(url, rule.url_pattern):
            continue

        data: dict[str, Any] = {}
        for field_rule in rule.fields:
            try:
                if field_rule.xpath:
                    value = _extract_by_xpath(html, field_rule)
                elif field_rule.selector:
                    value = _extract_by_css(soup, field_rule)
                else:
                    value = None
                data[field_rule.name] = value
            except Exception as e:
                logger.warning(
                    "Lỗi extract field '%s' rule '%s' trên %s: %s",
                    field_rule.name,
                    rule.name,
                    url,
                    e,
                )
                data[field_rule.name] = None

        if any(v is not None for v in data.values()):
            if rule.name not in extracted:
                extracted[rule.name] = []
            extracted[rule.name].append(data)

    return extracted
