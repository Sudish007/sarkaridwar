import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
rep = json.loads((ROOT / "data" / "state" / "probe-report.json").read_text(encoding="utf-8"))["results"]
new = [r for r in rep]
allowed = [r for r in rep if r["robots"] == "allowed"]
unreach = [r for r in rep if r["robots"].startswith("unreachable")]
ok3 = [r for r in allowed if r["item_count"] >= 3]
text = f"""
## Probe on the Actions runner, rework v2 (A4)

Probe run [48776218046](https://github.com/Sudish007/sarkaridwar/actions/runs/48776218046) on branch `feat/rework-v2` probed all {len(rep)} registered sources in parallel with the honest bot user agent. The table above is that run. (An earlier sequential run, 48771376335, hit the 30 minute job limit, so the probe now runs 8 sources at a time.)

- Robots allowed the bot: {len(allowed)}. Unreachable from the runner (DNS, timeout, TLS): {len(unreach)}. Disallowed: {sum(1 for r in rep if r['robots'] == 'disallowed')}.
- Parsed at least 3 items: {len(ok3)}. Most of those are navigation, forms or static documents, not dated notices.
- Enabled after reading the samples and the terms: **csbc-bihar** (Bihar Police constable notices and results), **nta-ugcnet** (UGC NET public notices, results, answer keys, admit cards) and **ssc-er** (the Commission notice board PDFs on ssc.gov.in, listed from the SSC Eastern Region page). None of the three sites links a terms page, and robots.txt is absent (404) on each; nothing forbids automated reading.
- Not enabled although they parse: **uppbpb** (its Terms and Conditions page forbids any robot or spider), **rrc-wr** (row titles begin with "Click here", which the title gate rejects), and the university, board and ministry pages whose rows are not notices.
- Every other candidate stays `enabled: false` with the runner result as its reason.
"""
d = ROOT / "docs" / "sources.md"
d.write_text(d.read_text(encoding="utf-8").rstrip("\n") + "\n" + text, encoding="utf-8", newline="\n")
