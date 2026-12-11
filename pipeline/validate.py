"""Deterministic validation: schema, allow-list, evidence, 'appears in source'."""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

import yaml

from .models import Exam

ROOT = Path(__file__).resolve().parent.parent
MONTHS = ["january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december"]


def norm(text: str) -> str:
    """Collapse whitespace and unify quotes/dashes for verbatim matching."""
    text = text.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    text = text.replace("\u2013", "-").replace("\u2014", "-").replace("\u00a0", " ")
    return re.sub(r"\s+", " ", text).strip().lower()


def load_allowlist() -> dict:
    return yaml.safe_load((ROOT / "data" / "allowlist.yaml").read_text(encoding="utf-8"))


def host_allowed(url: str, allow: dict | None = None) -> bool:
    allow = allow or load_allowlist()
    host = (urlparse(url).hostname or "").lower()
    if host in allow.get("exact_hosts", []):
        return True
    return any(host == s.lstrip(".") or host.endswith(s) for s in allow.get("suffixes", []))


def date_in_text(d: date, text: str) -> bool:
    """True if the date appears in the text in a common day/month/year form."""
    t = norm(text)
    mon = MONTHS[d.month - 1]
    day = rf"0?{d.day}(?:st|nd|rd|th)?"
    month = rf"(?:0?{d.month}|{mon}|{mon[:3]})"
    year = rf"(?:{d.year}|{str(d.year)[2:]})"
    sep = r"[\s\-/.,]+"
    pats = [rf"\b{day}{sep}{month}{sep}{year}\b", rf"\b{month}{sep}{day}{sep}{year}\b",
            rf"\b{year}{sep}{month}{sep}{day}\b"]
    return any(re.search(p, t) for p in pats)


def number_in_text(n: int, text: str) -> bool:
    t = norm(text)
    forms = {str(n), f"{n:,}", f"{n:02d}"}
    return any(re.search(rf"(?<![\d,]){re.escape(f)}(?![\d,])", t) for f in forms)


def _walk_values(exam: Exam):
    """Yield (field_path, value) for every field that needs evidence."""
    for k, v in exam.dates.model_dump().items():
        if v is not None:
            yield f"dates.{k}", v
    if exam.total_vacancies is not None:
        yield "total_vacancies", exam.total_vacancies
    for i, f in enumerate(exam.fee):
        yield f"fee.{i}", f.amount_inr
    for k in ("min", "max", "as_on", "dob_from", "dob_to"):
        v = getattr(exam.age, k)
        if v is not None:
            yield f"age.{k}", v
    for i, p in enumerate(exam.posts):
        if p.vacancies is not None:
            yield f"posts.{i}.vacancies", p.vacancies


def _walk_text(exam: Exam):
    """Yield (field_path, text) for free-text fields that must be a substring of their evidence quote."""
    if exam.fee_note:
        yield "fee_note", exam.fee_note
    if exam.age.relaxation_note:
        yield "age.relaxation_note", exam.age.relaxation_note
    for i, c in enumerate(exam.caveats):
        yield f"caveats.{i}", c
    for i, p in enumerate(exam.posts):
        for k in ("eligibility", "age_note"):
            if getattr(p, k):
                yield f"posts.{i}.{k}", getattr(p, k)


def validate_exam(exam: Exam, source_text: str, allow: dict | None = None) -> list[str]:
    """Return a list of problems. Empty list means the record passed."""
    problems: list[str] = []
    allow = allow or load_allowlist()
    links = exam.links.model_dump()
    for k, url in links.items():
        if url and not host_allowed(url, allow):
            problems.append(f"links.{k}: host not on allow-list ({url})")
    if not host_allowed(exam.org.official_site, allow):
        problems.append("org.official_site: host not on allow-list")
    if not exam.links.notification_pdf and not exam.links.official_page:
        problems.append("links: need notification_pdf or official_page")

    src = norm(source_text)
    for path, value in _walk_values(exam):
        ev = exam.evidence.get(path)
        if ev is None:
            problems.append(f"{path}: no evidence")
            continue
        if norm(ev.quote) not in src:
            problems.append(f"{path}: quote not found verbatim in source")
            continue
        if isinstance(value, date):
            ok = date_in_text(value, ev.quote)
        else:
            ok = number_in_text(int(value), ev.quote)
        if not ok:
            problems.append(f"{path}: value {value} not present in its quote")
    for path, text in _walk_text(exam):
        ev = exam.evidence.get(path)
        if ev is None:
            problems.append(f"{path}: no evidence")
        elif norm(text) not in norm(ev.quote):
            problems.append(f"{path}: text is not contained in its quote")
    for path in exam.evidence:
        if norm(exam.evidence[path].quote) not in src:
            problems.append(f"evidence.{path}: quote not in source")
    return sorted(set(problems))
