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


ADAPTERS: dict[str, Callable] = {"listing": _listing}


def discover(src: dict, fetcher) -> list[Item]:
    fn = ADAPTERS.get(src.get("adapter", "listing"))
    if fn is None:
        raise DiscoverError(f"no adapter named {src.get('adapter')!r}")
    return fn(src, fetcher)
