"""Write the Actions-runner probe result (artifact of probe run 48776218046) into the reasons of the disabled candidates in
data/sources.yaml and regenerate docs/sources.md with probe.write_report."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
RUN = "48776218046"
rep = json.loads(next((ROOT / ".cache" / "probe").rglob("probe-report.json")).read_text(encoding="utf-8"))
res = rep["results"]
by = {r["id"]: r for r in res}


def why(r):
    rb = r["robots"]
    if rb == "disallowed":
        return "robots.txt disallows SarkariDwarBot"
    if rb != "allowed":
        m = re.search(r"\((\w+): (.*)\)", rb)
        msg = m.group(2) if m else rb
        for pat, nice in (("Name or service not known", "host does not resolve"), ("getaddrinfo", "host does not resolve"),
                          ("timed out", "connection timed out"), ("Hostname mismatch", "TLS certificate does not match the host"),
                          ("LEGACY_RENEGOTIATION", "server needs unsafe TLS renegotiation"), ("HANDSHAKE_FAILURE", "TLS handshake failure"),
                          ("CERTIFICATE_VERIFY", "TLS certificate not trusted"), ("unreachable", "network unreachable"),
                          ("refused", "connection refused"), ("reset", "connection reset")):
            if pat in msg:
                return f"unreachable from the runner ({nice}); treated as disallowed, no workaround"
        return f"unreachable from the runner ({msg[:70]})"
    if r["http"] == 403 or "403" in (r["error"] or ""):
        return "answers 403 to the bot user agent; not worked around"
    if r["item_count"] >= 3:
        return f"{r['item_count']} items parsed, but the rows are site navigation, forms or documents rather than dated notices"
    return f"0-2 items parsed ({(r['error'] or '').replace('no items: ', '')[:60]})"


p = ROOT / "data" / "sources.yaml"
t = p.read_text(encoding="utf-8")
pat = re.compile(r'(  - id: ([a-z0-9-]+)\n    enabled: false\n    reason: )"Local pre-screen from a laptop[^\n]*"')


def sub(m):
    sid = m.group(2)
    if sid == "uppbpb":
        note = ("Runner probe %s: 5 notice rows, but the site terms forbid using any robot, spider or automatic device to access the service. Not enabled." % RUN)
    else:
        note = f"Actions runner probe {RUN}: {why(by[sid])}."
    return m.group(1) + '"' + note.replace('"', "'") + '"'


t = pat.sub(sub, t)
t = t.replace('''    tos: {verdict: not read, note: "candidate; read the terms once the probe passes."}
    link_pattern: '(?i)\\.pdf(\\?|$)'
    exclude_pattern: '(?i)tender|annual|rti|calendar|bulletin|compendium|newsletter|brochure'
    adapter: notice-table
    list_url: https://uppbpb.gov.in/''', '''    tos: {verdict: forbidden, note: "Terms and Conditions page (uppbpb.gov.in/Home/Terms_Conditions) says not to use any robot, spider or other automatic device to access the service."}
    link_pattern: '(?i)\\.pdf(\\?|$)'
    exclude_pattern: '(?i)tender|annual|rti|calendar|bulletin|compendium|newsletter|brochure'
    adapter: notice-table
    list_url: https://uppbpb.gov.in/''')
p.write_text(t, encoding="utf-8", newline="\n")

from pipeline import probe  # noqa: E402
probe.write_report(res)
print("ok; probe-report.json and docs/sources.md rewritten")
