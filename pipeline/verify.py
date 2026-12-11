"""Daily verification: re-fetch the notification of each published exam and compare hashes."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from . import fetch as fx
from .runner import EXAMS, ROOT, write_json

log = logging.getLogger("pipeline.verify")




def verify_all(delay: float = 3.0) -> int:
    fetcher = fx.Fetcher(delay=delay)
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "unchanged": [], "changed": [], "errors": [], "manual_only": []}
    for f in sorted(EXAMS.glob("*.json")):
        rec = json.loads(f.read_text(encoding="utf-8"))
        url = rec["links"].get("notification_pdf") or rec["links"].get("official_page")
        try:
            got = fetcher.get(url)
        except fx.ManualOnly:
            report["manual_only"].append(rec["id"])  # re-check by hand (docs/verification.md, manual entry)
            continue
        except Exception as e:
            report["errors"].append({"id": rec["id"], "error": str(e)[:200]})
            continue
        if got.sha256 == rec["review"]["source_sha256"]:
            report["unchanged"].append(rec["id"])
        else:
            report["changed"].append({"id": rec["id"], "url": url, "old": rec["review"]["source_sha256"], "new": got.sha256})
    write_json(ROOT / "data" / "state" / "verify-report.json", report)
    print(json.dumps(report, indent=2))
    return 0  # reports only; a human decides whether a changed hash is a corrigendum
