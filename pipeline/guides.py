"""Hand-written how-to guides (data/guides/*.json). They have no source event, so the originality gate does not apply;
they are checked for required fields, a short answer-first summary and official links on allow-listed hosts."""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from .validate import host_allowed, load_allowlist

ROOT = Path(__file__).resolve().parent.parent
GUIDES = ROOT / "data" / "guides"
REQUIRED = ("id", "title_en", "summary_en", "steps", "documents_needed", "fee_note", "official_links", "state_note", "faq", "last_verified")


def check_guide(g: dict, name: str, allow: dict | None = None) -> list[str]:
    allow = allow or load_allowlist()
    errs = [f"{name}: missing {k}" for k in REQUIRED if not g.get(k)]
    if errs:
        return errs
    if not re.fullmatch(r"[a-z0-9-]+", g["id"]) or name != f"{g['id']}.json":
        errs.append(f"{name}: id must be a slug equal to the file name")
    if len(g["summary_en"].split()) > 60:
        errs.append(f"{name}: summary_en is over 60 words")
    for l in g["official_links"]:
        if not l.get("label") or not host_allowed(l.get("url", ""), allow):
            errs.append(f"{name}: link host not on allow-list ({l.get('url')})")
    if not all(f.get("q") and f.get("a") for f in g["faq"]) or len(g["faq"]) < 2:
        errs.append(f"{name}: needs at least 2 FAQ entries with q and a")
    try:
        date.fromisoformat(g["last_verified"])
    except ValueError:
        errs.append(f"{name}: last_verified is not an ISO date")
    return errs


def check_all(folder: Path = GUIDES) -> list[str]:
    errs: list[str] = []
    allow = load_allowlist()
    for f in sorted(folder.glob("*.json")) if folder.exists() else []:
        errs += check_guide(json.loads(f.read_text(encoding="utf-8")), f.name, allow)
    return errs
