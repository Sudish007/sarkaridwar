"""Source adapters. Every adapter has the same interface: discover(src, fetcher) -> list[Item].
New adapters (rss, notice-table) register in ADAPTERS; the runner does not change."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

from . import parse


@dataclass(frozen=True)
class Item:
    url: str                  # official page (or PDF) of the notice; the dedupe key
    title: str = ""           # anchor or row text when the list shows one
    date_text: str = ""       # date shown in the list, when there is one
    source_id: str = ""


DEFAULT_MAX_ITEMS = 40  # a list is cut to this many rows (page order, newest first on most sites); src["max_items"] overrides


class DiscoverError(RuntimeError):
    """The list page parsed to nothing; the layout probably changed."""


def _listing(src: dict, fetcher) -> list[Item]:
    """List page -> detail page links matching src["link_pattern"]."""
    lst = fetcher.get(src["list_url"])
    html = lst.content.decode("utf-8", "replace")
    pat = re.compile(src["link_pattern"])
    seen: dict[str, str] = {}
    for u, text in parse.html_links(html, src["list_url"]):
        u = u.split("#")[0]
        if pat.search(u) and u not in seen:
            seen[u] = text
    if not seen:
        raise DiscoverError("zero links parsed")
    return [Item(url=u, title=seen[u], source_id=src["id"]) for u in sorted(seen)]


DATE_IN_TEXT = re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\b|\b\d{1,2}\s+[A-Z][a-z]{2,8},?\s+\d{4}\b")
def _rss(src: dict, fetcher) -> list[Item]:
    """RSS 2.0 or Atom feed at list_url (xml.etree, no feedparser)."""
    import xml.etree.ElementTree as ET
    body = fetcher.get(src["list_url"]).content
    try:
        root = ET.fromstring(body)
    except ET.ParseError as e:
        raise DiscoverError(f"feed is not XML: {e}") from e
    def local(tag: str) -> str:
        return tag.rsplit("}", 1)[-1]
    items: dict[str, Item] = {}
    for el in root.iter():
        if local(el.tag) not in ("item", "entry"):
            continue
        kids = {local(c.tag): c for c in el}
        link = ""
        if "link" in kids:
            link = (kids["link"].get("href") or kids["link"].text or "").strip()
        title = re.sub(r"\s+", " ", (kids["title"].text or "") if "title" in kids else "").strip()
        when = ""
        for k in ("pubDate", "published", "updated", "date"):
            if k in kids and kids[k].text:
                when = kids[k].text.strip()
                break
        if link and link not in items:
            items[link] = Item(url=link, title=title, date_text=when, source_id=src["id"])
    if not items:
        raise DiscoverError("zero feed items parsed")
    return list(items.values())
def _notice_table(src: dict, fetcher) -> list[Item]:
    """List page where every link is a candidate notice; its text is the title and a date in the surrounding row (tr, li or parent element) is the date.
    Optional src keys: link_pattern, exclude_pattern (regex on url), min_title (default 12). Links to hosts that are
    not allow-listed (share buttons, vendors) are dropped."""
    from selectolax.lexbor import LexborHTMLParser
    from urllib.parse import urljoin
    lst = fetcher.get(src["list_url"])
    tree = LexborHTMLParser(lst.content.decode("utf-8", "replace"))
    pat = re.compile(src["link_pattern"]) if src.get("link_pattern") else None
    bad = re.compile(src["exclude_pattern"]) if src.get("exclude_pattern") else None
    min_title = int(src.get("min_title", 12))
    from .validate import host_allowed, load_allowlist
    allow = load_allowlist()
    items: dict[str, Item] = {}
    for a in tree.css("a[href]"):
        row = a.parent or a
        up = row
        for _ in range(3):  # nearest table row or list item, else the direct parent
            if up is None or up.tag in ("tr", "li"):
                break
            up = up.parent
        if up is not None and up.tag in ("tr", "li"):
            row = up
        href = (a.attributes.get("href") or "").strip()
        if not href or href.startswith(("#", "javascript:", "mailto:")):
            continue
        url = urljoin(src["list_url"], href).split("#")[0]
        title = re.sub(r"\s+", " ", a.text()).strip()
        if len(title) < min_title or (pat and not pat.search(url)) or (bad and bad.search(url)):
            continue
        if not host_allowed(url, allow):  # share buttons, third-party vendors: they could never pass the official-host gate
            continue
        m = DATE_IN_TEXT.search(re.sub(r"\s+", " ", row.text(separator=" ")))
        if url not in items:
            items[url] = Item(url=url, title=title, date_text=m.group(0) if m else "", source_id=src["id"])
    if not items:
        raise DiscoverError("zero notice rows parsed")
    return list(items.values())
ADAPTERS: dict[str, Callable] = {"listing": _listing, "rss": _rss, "notice-table": _notice_table}


def discover(src: dict, fetcher) -> list[Item]:
    fn = ADAPTERS.get(src.get("adapter", "listing"))
    if fn is None:
        raise DiscoverError(f"no adapter named {src.get('adapter')!r}")
    return fn(src, fetcher)[: int(src.get("max_items", DEFAULT_MAX_ITEMS))]
