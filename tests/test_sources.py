"""rss and notice-table adapters on canned documents, and the probe's enable rule."""
import pytest
from pipeline import probe, sources
class FakeFetcher:
    def __init__(self, body: str):
        self.body = body.encode()
    def get(self, url, etag=None):
        class R:
            content = self.body
        return R()
    def robots_verdict(self, url):
        return "allowed"
RSS = """<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>
<item><title>Recruitment of Junior Engineer 2026</title><link>https://example.gov.in/a.pdf</link><pubDate>Mon, 01 Jun 2026 10:00:00 GMT</pubDate></item>
<item><title>Admit Card for CGL 2026</title><link>https://example.gov.in/b</link></item>
<item><title>No link</title></item></channel></rss>"""
ATOM = """<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Result of Tier I</title><link href="https://example.gov.in/r"/><updated>2026-06-02T00:00:00Z</updated></entry></feed>"""
TABLE = """<table><tr><td>01/06/2026</td><td><a href="/files/adv-01.pdf">Advertisement No. 01/2026 for Clerk posts</a></td></tr>
<tr><td><a href="/files/adv-02.pdf">Advertisement No. 02/2026 Staff Nurse</a></td><td>2 June, 2026</td></tr>
<tr><td><a href="https://www.facebook.com/share.pdf">Share this notice on facebook</a></td></tr>
<tr><td><a href="/home">Home</a></td></tr></table>"""
SRC = {"id": "t", "list_url": "https://example.gov.in/notices/", "org": {"short": "T"}}
def test_rss_items_and_atom():
    items = sources.discover({**SRC, "adapter": "rss"}, FakeFetcher(RSS))
    assert [i.url for i in items] == ["https://example.gov.in/a.pdf", "https://example.gov.in/b"]
    assert items[0].title == "Recruitment of Junior Engineer 2026" and items[0].date_text.startswith("Mon, 01 Jun")
    atom = sources.discover({**SRC, "adapter": "rss"}, FakeFetcher(ATOM))
    assert atom[0].url == "https://example.gov.in/r" and atom[0].title == "Result of Tier I"
def test_rss_garbage_raises():
    with pytest.raises(sources.DiscoverError):
        sources.discover({**SRC, "adapter": "rss"}, FakeFetcher("<html><body>not a feed"))
def test_notice_table_rows_dates_and_host_filter():
    items = sources.discover({**SRC, "adapter": "notice-table", "link_pattern": r"\.pdf$"}, FakeFetcher(TABLE))
    assert [i.url for i in items] == ["https://example.gov.in/files/adv-01.pdf", "https://example.gov.in/files/adv-02.pdf"]
    assert items[0].date_text == "01/06/2026" and items[1].date_text == "2 June, 2026"
def test_notice_table_empty_raises():
    with pytest.raises(sources.DiscoverError):
        sources.discover({**SRC, "adapter": "notice-table"}, FakeFetcher("<ul><li><a href='/x'>Home</a></li></ul>"))
def test_probe_source_and_enable_rule():
    src = {**SRC, "adapter": "notice-table", "link_pattern": r"\.pdf$", "enabled": False}
    res = probe.probe_source(src, FakeFetcher(TABLE))
    assert res["item_count"] == 2 and res["robots"] == "allowed"
    assert probe.passes(res, src)[0] is False  # needs >= 3 items
    ok = {**res, "item_count": 3, "hosts_allowed": True}
    assert probe.passes(ok, src)[0] is True
    assert probe.passes({**ok, "robots": "disallowed"}, src)[0] is False
def test_no_tls_bypass_or_ua_spoof_in_code():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    for p in list((root / "pipeline").glob("*.py")):
        t = p.read_text(encoding="utf-8")
        assert "verify=False" not in t and "Mozilla" not in t, p.name
def test_notice_table_div_cards():
    html = '<div class="card"><a href="/file/1/result">Declaration of final result for various posts</a><span>2026-11-20</span></div>'
    items = sources.discover({**SRC, "adapter": "notice-table", "link_pattern": "/file/"}, FakeFetcher(html))
    assert items[0].url == "https://example.gov.in/file/1/result" and items[0].date_text == "2026-11-20"


def test_registry_enabled_sources_are_allowed_attributed_and_candidates_are_off():
    from pipeline.runner import load_sources
    from pipeline.validate import host_allowed, load_allowlist
    allow = load_allowlist()
    srcs = load_sources()
    assert len({s['id'] for s in srcs}) == len(srcs)
    for s in srcs:
        assert host_allowed(s['org']['official_site'], allow) or not s.get('enabled'), s['id']
        if s.get('enabled'):
            assert s['tos']['verdict'] == 'allowed' and s.get('dept') and host_allowed(s['list_url'], allow), s['id']
            if s.get('level') == 'state':
                assert s.get('state'), s['id']
        else:
            assert s.get('reason'), s['id']
    assert sum(1 for s in srcs if not s.get('enabled')) >= 100


def test_every_candidate_host_is_allow_listed():
    from pipeline.runner import load_sources
    from pipeline.validate import host_allowed, load_allowlist
    allow = load_allowlist()
    assert [s['id'] for s in load_sources() if not host_allowed(s['org']['official_site'], allow)] == []

