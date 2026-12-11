"""probe: try every source in data/sources.yaml (enabled or not) with the honest bot and report
what happens. Run it on the GitHub Actions runner (probe.yml); a result from a developer machine
says little about what the scheduled job will see.
Writes data/state/probe-report.json and docs/sources.md. ToS verdicts are hand-read and live in
data/sources.yaml (tos: {verdict, note}); this module only renders them."""
from __future__ import annotations
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
import httpx
from . import classify, fetch as fx, sources
from .validate import host_allowed, load_allowlist
ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "data" / "state" / "probe-report.json"
DOC = ROOT / "docs" / "sources.md"
MIN_ITEMS = 3
def probe_source(src: dict, fetcher, allow: dict | None = None, list_all: bool = False) -> dict:
    allow = allow or load_allowlist()
    r: dict = {"id": src["id"], "org": src["org"]["short"], "list_url": src["list_url"], "adapter": src.get("adapter", "listing"),
               "enabled": bool(src.get("enabled")), "robots": "n/a", "http": "n/a", "tls_ok": None, "item_count": 0,
               "samples": [], "hosts_allowed": None, "error": "", "seconds": 0.0}
    t0 = time.monotonic()
    if r["adapter"] == "manual":
        r["error"] = "manual-entry source, never fetched"
        return r
    try:
        r["robots"] = fetcher.robots_verdict(src["list_url"])
    except Exception as e:  # report and carry on, one bad host must not stop the probe
        r["robots"] = "error"
        r["error"] = f"robots: {type(e).__name__}: {e}"
    if r["robots"] != "allowed":
        r["error"] = r["error"] or ("robots.txt disallows our user agent for the list URL" if r["robots"] == "disallowed"
                                    else "robots.txt could not be fetched, treated as disallowed (RFC 9309)")
        r["seconds"] = round(time.monotonic() - t0, 1)
        return r
    try:
        items = sources.discover(src, fetcher)
        r["http"] = 200
        r["tls_ok"] = True
        r["item_count"] = len(items)
        if list_all:  # single-source probe: every item, to tune link_pattern from what the runner sees
            r["items"] = [{"url": i.url, "date": i.date_text, "title": i.title[:90]} for i in items]
        r["samples"] = [{"title": i.title[:90], "kind": classify.classify_kind(i.title) or "unclassified", "url": i.url} for i in items[:3]]
        r["hosts_allowed"] = all(host_allowed(i.url, allow) for i in items)
        r["off_allowlist_hosts"] = sorted({urlparse(i.url).hostname or "" for i in items if not host_allowed(i.url, allow)})
    except fx.Blocked as e:
        r["error"] = f"blocked: {e}"
        r["http"] = 403 if "403" in str(e) else "blocked"
    except sources.DiscoverError as e:
        r["http"] = 200
        r["tls_ok"] = True
        r["error"] = f"no items: {e}"
    except httpx.HTTPStatusError as e:
        r["http"] = e.response.status_code
        r["tls_ok"] = True
        r["error"] = f"HTTP {e.response.status_code}"
    except Exception as e:
        msg = f"{type(e).__name__}: {e}"
        r["error"] = msg[:300]
        r["tls_ok"] = False if ("CERTIFICATE" in msg.upper() or "SSL" in msg.upper()) else None
    r["seconds"] = round(time.monotonic() - t0, 1)
    return r
def passes(r: dict, src: dict) -> tuple[bool, str]:
    """Machine part of the enable rule (robots, >=3 items, hosts allow-listed); ToS is checked by hand."""
    if r["robots"] != "allowed":
        return False, f"robots {r['robots']}"
    if r["item_count"] < MIN_ITEMS:
        return False, f"{r['item_count']} items parsed"
    if not r["hosts_allowed"]:
        return False, "item hosts not allow-listed: " + ", ".join(r.get("off_allowlist_hosts", []))
    return True, "ok"
def run_probe(only: str | None = None, delay: float = 3.0, srcs: list[dict] | None = None, fetcher=None) -> list[dict]:
    from .runner import load_sources
    srcs = srcs if srcs is not None else load_sources()
    own = fetcher is None  # real run: one fetcher per source and 8 workers, hosts are all different (a dead host costs ~40 s)
    shared = fetcher or fx.Fetcher(delay=delay)
    todo = [s for s in srcs if not only or s["id"] == only]

    def one(s):
        return probe_source(s, fx.Fetcher(delay=delay) if own else shared, list_all=bool(only))

    if own and len(todo) > 1:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(8) as pool:
            results = list(pool.map(one, todo))
    else:
        results = [one(s) for s in todo]
    out = []
    for s, res in zip(todo, results):
        ok, why = passes(res, s) if res["adapter"] != "manual" else (False, "manual")
        res["machine_pass"] = ok
        res["machine_note"] = why
        print(f"{s['id']}: robots={res['robots']} items={res['item_count']} pass={ok} ({why}) {res['error']}")
        for i in res.get("items", []):
            print(f"  {i['date'] or '-'} | {i['title']} | {i['url']}")
        out.append(res)
    return out
def write_report(results: list[dict], srcs: list[dict] | None = None, report: Path = REPORT, doc: Path = DOC) -> None:
    from .runner import load_sources
    srcs = srcs if srcs is not None else load_sources()
    report.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    report.write_text(json.dumps({"probed_at": stamp, "user_agent": fx.UA, "results": results}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    by = {r["id"]: r for r in results}
    L = ["# Source registry and probe results", "",
         f"Generated by `python -m pipeline probe` on the GitHub Actions runner ({stamp}). ToS verdicts are read by hand and kept in `data/sources.yaml`.",
         f"A source is enabled only when robots.txt allows `{fx.UA.split()[0]}` for the list URL, its terms do not forbid automated access, "
         f"the probe parses at least {MIN_ITEMS} items and every item host is on the allow-list (`data/allowlist.yaml`).", "",
         "| Source | Robots | ToS | Probe (Actions runner) | Status | Note |", "|---|---|---|---|---|---|"]
    for s in srcs:
        r = by.get(s["id"])
        tos = s.get("tos") or {}
        probe = "not probed" if not r else ("manual entry" if r["adapter"] == "manual" else
                f"{r['item_count']} items, HTTP {r['http']}, TLS {'ok' if r['tls_ok'] else ('FAIL' if r['tls_ok'] is False else 'n/a')}")
        status = "**working (enabled)**" if s.get("enabled") else "blocked"
        note = (s.get("reason") or (r or {}).get("error") or "").replace("|", "/").replace("\n", " ")
        if s.get("enabled"):
            note = "; ".join(x["title"] for x in (r or {}).get("samples", [])[:1])
        L.append(f"| [{s['id']}]({s['list_url']}) ({s['org']['short']}) | {(r or {}).get('robots', 'n/a')} | "
                 f"{tos.get('verdict', 'not read')}: {str(tos.get('note', '')).replace('|', '/')} | {probe} | {status} | {note[:220]} |")
    L += ["", "## Sample items from enabled sources", ""]
    for s in srcs:
        r = by.get(s["id"])
        if s.get("enabled") and r:
            L.append(f"### {s['id']}")
            L += [f"- {x['kind']}: [{x['title']}]({x['url']})" for x in r["samples"]]
            L.append("")
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_text("\n".join(L) + "\n", encoding="utf-8")
