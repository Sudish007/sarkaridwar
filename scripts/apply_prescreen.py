"""Write local pre-screen results (.cache/prescreen.json) into the candidates' reason in data/sources.yaml and into
docs/sources.md. Candidates stay enabled: false; only the Actions-runner probe can enable them (plan A4)."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
res = json.loads((ROOT / ".cache" / "prescreen.json").read_text(encoding="utf-8"))


def short_err(r):
    rb = r["robots"]
    if rb == "allowed":
        return "" if r["item_count"] >= 3 else (r["error"] or "0 items").replace("no items: ", "")
    m = re.search(r"\((\w+): (.*)\)", rb)
    msg = m.group(2) if m else rb
    for pat, nice in (("getaddrinfo", "host does not resolve"), ("timed out", "connection timed out"),
                      ("Hostname mismatch", "TLS certificate does not match the host"),
                      ("LEGACY_RENEGOTIATION", "server needs unsafe TLS renegotiation"),
                      ("HANDSHAKE_FAILURE", "TLS handshake failure"), ("CERTIFICATE_VERIFY", "TLS certificate not trusted"),
                      ("forcibly closed", "connection reset"), ("illegal header", "malformed HTTP headers")):
        if pat in msg:
            return nice
    return msg[:80]


def verdict(r):
    if r["robots"] == "disallowed":
        return "robots disallows SarkariDwarBot"
    if r["robots"] != "allowed":
        return f"unreachable: {short_err(r)}"
    if r["item_count"] >= 3:
        return f"robots allowed, {r['item_count']} items parsed" + ("" if r["hosts_allowed"] else ", item hosts NOT all allow-listed")
    return f"robots allowed, {r['item_count']} items parsed ({short_err(r)})"


by = {r["id"]: r for r in res}
p = ROOT / "data" / "sources.yaml"
t = p.read_text(encoding="utf-8")
for sid, r in by.items():
    pat = re.compile(rf"(  - id: {re.escape(sid)}\n    enabled: false\n    reason: )not yet probed on the Actions runner")
    note = f"Local pre-screen from a laptop (not evidence): {verdict(r)}. Runner probe pending; do not enable before it passes and the terms are read."
    t, n = pat.subn(lambda m: m.group(1) + '"' + note.replace('"', "'") + '"', t)
    assert n == 1, sid
p.write_text(t, encoding="utf-8", newline="\n")

names = {}
import yaml
for s in yaml.safe_load(t)["sources"]:
    names[s["id"]] = s
rows = ["", "## Rework v2 candidates: local pre-screen", "",
        "Added in rework v2 (plan A3). Checked once from a developer laptop with the honest `SarkariDwarBot` user agent, robots.txt honoured and TLS verified. "
        "This is **not** enabling evidence (a laptop is not the Actions runner); every candidate below stays `enabled: false` until `probe.yml` passes on the runner "
        "and its terms page has been read. 'Items parsed' uses the generic `notice-table` adapter with a PDF link pattern, so a low count can also mean the list needs a tuned pattern or a JavaScript-free page.", "",
        "| Source | Dept | State | Local pre-screen | Enabled |", "|---|---|---|---|---|"]
for r in res:
    s = names[r["id"]]
    rows.append(f"| [{r['id']}]({s['list_url']}) ({s['org']['short']}) | {s.get('dept', '')} | {s.get('state', '')} | {verdict(r)} | no |")
ok = [r for r in res if r["robots"] == "allowed" and r["item_count"] >= 3]
rows += ["", f"Summary of the pre-screen: {len(res)} candidates, {len(ok)} parse at least 3 items locally, "
         f"{sum(1 for r in res if r['robots'] == 'allowed')} allow our user agent, "
         f"{sum(1 for r in res if r['robots'].startswith('unreachable'))} were unreachable (DNS, timeout or TLS), "
         f"{sum(1 for r in res if r['robots'] == 'disallowed')} disallow it.", ""]
d = ROOT / "docs" / "sources.md"
doc = d.read_text(encoding="utf-8")
doc = doc.split("\n## Rework v2 candidates: local pre-screen")[0].rstrip("\n") + "\n"
d.write_text(doc + "\n".join(rows), encoding="utf-8", newline="\n")
print("ok", len(ok))
