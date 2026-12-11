"""One-off: notices titled '... Admission Certificate' are admit cards (classifier fixed in rework v2); correct already published kinds."""
import glob
import json
import re
from pathlib import Path

n = 0
for p in glob.glob(str(Path(__file__).resolve().parent.parent / "data" / "exams" / "*.json")):
    raw = open(p, encoding="utf-8", newline="").read()
    d = json.loads(raw)
    if d.get("kind") == "admission" and re.search(r"admission\s*certificate", d["title_en"], re.I):
        new = raw.replace('"kind": "admission"', '"kind": "admit-card"', 1)
        assert new != raw
        open(p, "w", encoding="utf-8", newline="").write(new)
        n += 1
print("fixed", n)
