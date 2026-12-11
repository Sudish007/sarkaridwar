"""Polite fetcher: robots.txt, conditional GET, per-host delay, retries."""
from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from urllib import robotparser
from urllib.parse import urlparse

import httpx

log = logging.getLogger("pipeline.fetch")
ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "data" / "state"
UA = "SarkariDwarBot/1.0 (+https://sudish007.github.io/sarkaridwar/how-we-verify/)"  # honest bot identity; never replaced per source
HOST_DELAY = 3.0


@dataclass
class Fetched:
    url: str
    status: int
    content: bytes
    content_type: str
    etag: str | None
    sha256: str
    not_modified: bool = False


class Blocked(Exception):
    """robots.txt disallows, or the host returned 403 (possible geo-block)."""
class ManualOnly(Blocked):
    """The host is registered as manual-entry only (data/sources.yaml); the pipeline never fetches it."""
def manual_hosts() -> set[str]:
    """Hosts of sources with adapter: manual. These block bots, so they are entered by hand (design D11)."""
    import yaml
    src = yaml.safe_load((ROOT / "data" / "sources.yaml").read_text(encoding="utf-8"))["sources"]
    out: set[str] = set()
    for s in src:
        if s.get("adapter") == "manual":
            out.add((urlparse(s["org"]["official_site"]).hostname or "").lower().removeprefix("www."))
    return out
def _is_manual(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower().removeprefix("www.")
    return host in manual_hosts()


class Fetcher:
    def __init__(self, delay: float = HOST_DELAY, client: httpx.Client | None = None):
        self.delay = delay
        self.client = client or httpx.Client(headers={"User-Agent": UA}, timeout=40, follow_redirects=True)
        self._last: dict[str, float] = {}
        self._robots: dict[str, robotparser.RobotFileParser | None] = {}
        self._robots_err: dict[str, str] = {}

    def _wait(self, host: str) -> None:
        gap = time.monotonic() - self._last.get(host, 0)
        if gap < self.delay:
            time.sleep(self.delay - gap)
        self._last[host] = time.monotonic()

    def _allowed(self, url: str) -> bool:
        p = urlparse(url)
        base = f"{p.scheme}://{p.netloc}"
        if base not in self._robots:
            rp = robotparser.RobotFileParser()
            try:
                self._wait(p.netloc)
                r = self.client.get(base + "/robots.txt")
                if r.status_code == 200 and "text/plain" in r.headers.get("content-type", ""):
                    rp.parse(r.text.splitlines())
                    self._robots[base] = rp
                elif r.status_code >= 500:
                    rp.parse(["User-agent: *", "Disallow: /"])  # RFC 9309: robots.txt unreachable, do not crawl
                    self._robots[base] = rp
                else:
                    self._robots[base] = None  # 4xx or no robots file means allowed
            except httpx.HTTPError as e:
                log.warning("robots.txt fetch failed for %s: %s; treating host as disallowed", base, e)
                rp.parse(["User-agent: *", "Disallow: /"])
                self._robots[base] = rp
                self._robots_err[base] = f"{type(e).__name__}: {e}"[:160]
        rp = self._robots[base]
        return True if rp is None else rp.can_fetch(UA, url)

    def robots_verdict(self, url: str) -> str:
        """allowed, disallowed (robots.txt says no, or robots.txt unreachable/5xx), for the probe report."""
        if self._allowed(url):
            return "allowed"
        p = urlparse(url)
        err = self._robots_err.get(f"{p.scheme}://{p.netloc}")
        return f"unreachable ({err})" if err else "disallowed"

    def get(self, url: str, etag: str | None = None) -> Fetched:
        if _is_manual(url):
            raise ManualOnly(f"{urlparse(url).hostname} is manual-entry only (design D11); not fetched")
        if not self._allowed(url):
            raise Blocked(f"robots.txt disallows {url}")
        host = urlparse(url).netloc
        headers = {"If-None-Match": etag} if etag else {}
        last_err: Exception | None = None
        for attempt in range(3):
            self._wait(host)
            try:
                r = self.client.get(url, headers=headers)
            except httpx.HTTPError as e:
                last_err = e
                time.sleep(2 ** attempt)
                continue
            if r.status_code == 304:
                return Fetched(url, 304, b"", "", etag, "", True)
            if r.status_code == 403:
                raise Blocked(f"403 from {host} (possible geo-block; mark needs_proxy)")
            if r.status_code in (429, 500, 502, 503, 504):
                last_err = RuntimeError(f"HTTP {r.status_code}")
                time.sleep(2 ** attempt)
                continue
            r.raise_for_status()
            return Fetched(url, r.status_code, r.content, r.headers.get("content-type", ""),
                           r.headers.get("etag"), hashlib.sha256(r.content).hexdigest())
        raise RuntimeError(f"fetch failed after 3 tries: {url}: {last_err}")


def load_state(source_id: str) -> dict:
    f = STATE / f"{source_id}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def save_state(source_id: str, state: dict) -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    (STATE / f"{source_id}.json").write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
