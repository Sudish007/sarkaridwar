"""Local pre-screen of candidate sources: robots verdict, parse count, error. Honest bot UA, robots honoured, TLS verified.
A laptop result is NOT evidence for enabling a source (docs/operations.md); it only shows which candidates are dead or blocked.
Usage: python scripts/prescreen.py <out.json> [id ...]"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline import fetch as fx, probe  # noqa: E402
from pipeline.runner import load_sources  # noqa: E402

out = Path(sys.argv[1])
ids = set(sys.argv[2:])
srcs = [s for s in load_sources() if not s.get("enabled") and s.get("adapter") != "manual"
        and s.get("reason") == "not yet probed on the Actions runner" and (not ids or s["id"] in ids)]


def one(s):
    f = fx.Fetcher(delay=1.0, client=None)
    f.client.timeout = 15
    try:
        r = probe.probe_source(s, f)
    except Exception as e:  # keep the batch going
        r = {"id": s["id"], "robots": "error", "item_count": 0, "error": f"{type(e).__name__}: {e}"[:200], "http": "n/a", "tls_ok": None}
    return {k: r.get(k) for k in ("id", "robots", "http", "tls_ok", "item_count", "hosts_allowed", "error", "samples")}


with ThreadPoolExecutor(8) as ex:
    res = list(ex.map(one, srcs))
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
print(len(res), "screened")
