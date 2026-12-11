"""Replay the enabled sources against a COPY of data/ (nothing in the repo changes) with the current extractor and gates, and
report how many quarantined items now publish. Laptop run, honest bot UA, robots honoured; indicative only."""
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline import runner  # noqa: E402

tmp = Path(tempfile.mkdtemp())
shutil.copytree(ROOT / "data", tmp / "data")
before = len(list((tmp / "data" / "exams").glob("*.json")))
qbefore = len([p for p in (tmp / "data" / "quarantine").glob("*.json") if p.name != "report.json"])
s = runner.run(root=tmp, no_llm=True, delay=3.0)
after = len(list((tmp / "data" / "exams").glob("*.json")))
qafter = len([p for p in (tmp / "data" / "quarantine").glob("*.json") if p.name != "report.json"])
print(json.dumps({"published_before": before, "published_after": after, "quarantined_before": qbefore,
                  "quarantined_after": qafter, "summary": s}, indent=1))
reasons = {}
for p in (tmp / "data" / "quarantine").glob("*.json"):
    if p.name != "report.json":
        for r in json.loads(p.read_text(encoding="utf-8")).get("reasons", []):
            reasons[r[:60]] = reasons.get(r[:60], 0) + 1
print(json.dumps(reasons, indent=1))
shutil.copytree(tmp / "data" / "exams", ROOT / ".cache" / "replay-exams", dirs_exist_ok=True)
