"""Manual entry: add an exam by hand (used for sources that block bots, e.g. UPSC, decision D11).

The intake file goes through the same schema, allow-list and evidence checks as an automated candidate
and lands in data/pending for review. Nothing is published here.
"""
from __future__ import annotations
import hashlib
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from .models import Exam
from .publish import _fill_evidence
from .runner import EXAMS, PENDING, save_pending
from .validate import host_allowed, validate_exam

REQUIRED = ("official_url", "last_verified", "record")


def intake(path: str, who: str) -> tuple[list[str], str | None]:
    """Return (problems, record id). Writes to data/pending only when there are no problems."""
    f = Path(path)
    raw = json.loads(f.read_text(encoding="utf-8"))
    problems = [f"missing required key: {k}" for k in REQUIRED if not raw.get(k)]
    if problems:
        return problems, None
    url = raw["official_url"]
    if not re.match(r"^https://", url) or not host_allowed(url):
        return [f"official_url must be an https URL on the allow-list: {url}"], None
    try:
        verified = date.fromisoformat(raw["last_verified"])
    except (TypeError, ValueError):
        return ["last_verified must be a date, YYYY-MM-DD"], None
    if verified > datetime.now(timezone.utc).date():
        return ["last_verified is in the future"], None
    text = raw.get("source_text")
    if not text and raw.get("source_text_file"):
        text = (f.parent / raw["source_text_file"]).read_text(encoding="utf-8")
    if not text or not text.strip():
        return ["source_text or source_text_file is required: paste the official notice text so every quote can be checked"], None
    rec = raw["record"]
    links = rec.get("links") or {}
    if url not in (links.get("notification_pdf"), links.get("official_page")):
        return ["official_url must equal record.links.notification_pdf or record.links.official_page"], None
    stamp = datetime(verified.year, verified.month, verified.day, tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")
    rec["first_published"] = stamp
    rec["last_verified"] = stamp
    rec["review"] = {"reviewer": "unreviewed", "status": "pending", "extractor": "manual-entry",
                     "source_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}
    rec.setdefault("evidence", {})
    try:
        _fill_evidence(rec, text)
        exam = Exam.model_validate(rec)
    except Exception as e:  # pydantic ValidationError or malformed evidence
        return [f"schema: {str(e)[:400]}"], None
    problems = validate_exam(exam, text)
    if problems:
        return problems, None
    rec = exam.model_dump(mode="json", exclude_none=True)
    notes = [f"Manual entry by {who}; official notification {url}; last verified {verified.isoformat()}.",
             "Entered by hand because the source blocks automated fetching (decision D11)."]
    if (EXAMS / f"{rec['id']}.json").exists():
        notes.append("Possible update to a published exam; compare with data/exams before merging.")
    entry = {"candidate": {"source_id": "manual", "url": url, "found_at": datetime.now(timezone.utc).isoformat()},
             "record": rec, "validation": [], "flags": [], "notes": notes}
    save_pending(entry, text)
    return [], rec["id"]