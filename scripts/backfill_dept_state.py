"""Add state and dept to records published before those fields existed. Only the two new keys change; values come from the
source registry (state, dept) or the same classifier the pipeline now uses. Records keep every other byte-level field."""
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline import classify  # noqa: E402
from pipeline.stats import _source_of  # noqa: E402

srcs = yaml.safe_load((ROOT / "data" / "sources.yaml").read_text(encoding="utf-8"))["sources"]
by = {s["id"]: s for s in srcs}
LEVEL = {"university": "university", "psu": "psu", "bank": "bank", "railway": "railway", "defence": "defence"}
n = 0
for p in sorted((ROOT / "data" / "exams").glob("*.json")):
    raw = p.read_text(encoding="utf-8")
    rec = json.loads(raw)
    if "dept" in rec and "state" in rec:
        continue
    s = by.get(_source_of(rec, srcs), {})
    rec.setdefault("state", s.get("state") or classify.state_from_text(rec["title_en"]))
    rec.setdefault("dept", s.get("dept") or classify.dept_from_text(rec["title_en"], rec["org"]["short"]) or LEVEL.get(rec.get("level", ""), "other"))
    nl = "\r\n" if "\r\n" in raw else "\n"
    p.write_text(json.dumps(rec, indent=2, ensure_ascii=False).replace("\n", nl) + nl, encoding="utf-8", newline="")
    n += 1
print("updated", n)
