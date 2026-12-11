"""Extraction: Gemini free tier first, rule-based fallback when unavailable.

Both extractors return the same shape ("extracted"): partial Exam fields as plain
JSON plus an `evidence` map of field path -> {"quote": verbatim text}. Nothing here
decides what gets published; validate.py checks every quote against the source.
"""
from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timezone

import httpx

from . import budget
from .validate import MONTHS, norm

log = logging.getLogger("pipeline.extract")


class FatalAuth(Exception):
    """401/403 from the LLM API. The job must fail so the owner is emailed."""


class ExtractError(Exception):
    pass


@dataclass
class SourceBundle:
    source_id: str
    page_url: str
    title: str
    page_text: str
    pdf_url: str | None = None
    pdf_url_hi: str | None = None
    pdf_pages: list[str] = field(default_factory=list)
    pdf_sha256: str = ""
    page_sha256: str = ""
    needs_ocr: bool = False

    @property
    def text(self) -> str:
        pdf = "\n".join(f"\n[[PDF PAGE {i}]]\n{p}" for i, p in enumerate(self.pdf_pages, 1))
        return f"{self.page_text}\n{pdf}"

    def page_of(self, quote: str) -> int | None:
        q = norm(quote)
        for i, p in enumerate(self.pdf_pages, 1):
            if q in norm(p):
                return i
        return None

    def url_of(self, quote: str) -> str:
        if self.pdf_url and self.page_of(quote):
            return self.pdf_url
        return self.page_url


# ---------------------------------------------------------------- date helpers
_MON = {m[:3]: i + 1 for i, m in enumerate(MONTHS)}
DATE_RE = r"\d{1,2}(?:st|nd|rd|th)?[\s.\-/]+(?:\d{1,2}|[A-Za-z]{3,9})[\s.\-/,]+\d{4}"


def parse_date(s: str) -> date | None:
    m = re.match(r"(\d{1,2})(?:st|nd|rd|th)?[\s.\-/]+(\d{1,2}|[A-Za-z]{3,9})[\s.\-/,]+(\d{4})", s.strip())
    if not m:
        return None
    d, mon, y = int(m.group(1)), m.group(2), int(m.group(3))
    mo = int(mon) if mon.isdigit() else _MON.get(mon[:3].lower())
    try:
        return date(y, mo, d) if mo else None
    except ValueError:
        return None


def _first(patterns: list[str], text: str, flags=re.I):
    for p in patterns:
        m = re.search(p, text, flags)
        if m:
            return m
    return None


# ------------------------------------------------------------ fallback (rules)
def fallback_extract(b: SourceBundle) -> dict:
    """Regex extractor. Fills only what it can quote; never guesses."""
    pdf = "\n".join(b.pdf_pages)
    pools = [pdf, b.page_text] if pdf else [b.page_text]
    out: dict = {"dates": {}, "evidence": {}, "fee": [], "posts": [], "age": {}}
    ev = out["evidence"]

    def note(path: str, quote: str):
        ev[path] = {"quote": re.sub(r"\s+", " ", quote).strip()}

    for text in pools:
        flat = re.sub(r"[ \t]+", " ", text)
        if "title_en" not in out and b.title:
            out["title_en"] = b.title
        if "notice_no" not in out:
            m = _first([r"EXAMINATION NOTICE NO\.?\s*:?\s*(\d+\s*/\s*\d{4}[A-Za-z0-9\- ]*)"], flat)
            if m:
                out["notice_no"] = re.sub(r"\s+", " ", m.group(1)).strip().rstrip("-")
        rules = {
            "notification": [rf"Date of Notification(?: of Examination)?\s*[:\-]?\s*({DATE_RE})"],
            "apply_end": [rf"Last date for (?:filling up|submission) of Application\s*[:\-]?\s*({DATE_RE})"],
            "exam": [rf"Date of (?:Commencement of )?Examination\s*[:\-]?\s*({DATE_RE})"],
        }
        for key, pats in rules.items():
            if key in out["dates"]:
                continue
            m = _first(pats, flat)
            d = parse_date(m.group(1)) if m else None
            if m and d:
                out["dates"][key] = d.isoformat()
                note(f"dates.{key}", m.group(0))
        if "apply_start" not in out["dates"]:
            m = _first([rf"application\s+window\s+i\.?e\.?,?\s+(?:from\s+)?({DATE_RE})\s+to\s+({DATE_RE})",
                        rf"can\s+be\s+filled\s+from\s+({DATE_RE})\s+to\s+({DATE_RE})"], flat)
            d = parse_date(m.group(1)) if m else None
            if m and d:
                out["dates"]["apply_start"] = d.isoformat()
                note("dates.apply_start", m.group(0))
        if "receipt_last" not in out["dates"]:
            m = _first([rf"hard copy[^.]{{0,200}}?on or before ({DATE_RE})"], flat)
            d = parse_date(m.group(1)) if m else None
            if m and d:
                out["dates"]["receipt_last"] = d.isoformat()
                note("dates.receipt_last", m.group(0))
        if not out["fee"]:
            m = _first([r"fee of Rs\.?\s*(\d[\d,]*)\s*/?-?"], flat)
            if m:
                out["fee"].append({"category": "Fee payable by candidates who are not exempt (see notice)", "amount_inr": int(m.group(1).replace(",", ""))})
                note("fee.0", m.group(0))
        if "total_vacancies" not in out:
            m = _first([r"tentative number of vacancies[^.]{0,120}?will be (\d+)\b[^.]{0,40}"], flat)
            if m:
                out["total_vacancies"] = int(m.group(1))
                note("total_vacancies", m.group(0))
            else:
                blk = _first([r"(?:number|no\.) of vacancies[\s\S]{0,1200}?\bTotal\s+((?:\d+\s+)*\d+)\b(?!\s*marks)"], flat)
                if blk:
                    tail = re.search(r"\bTotal\s+((?:\d+\s+)*\d+)\b(?!\s*marks)", blk.group(0), re.I)
                    nums = tail.group(1).split()
                    out["total_vacancies"] = int(nums[-1])
                    note("total_vacancies", "Total " + tail.group(1))
        if not out["age"]:
            both = set(re.findall(rf"born not earlier than ({DATE_RE})\s+and not later than ({DATE_RE})", flat, re.I))
            single = set(re.findall(rf"born not earlier than ({DATE_RE})", flat, re.I))
            if len(both) == 1:
                lo, hi = next(iter(both))
                out["age"] = {"dob_from": parse_date(lo).isoformat(), "dob_to": parse_date(hi).isoformat()}
                note("age.dob_from", f"born not earlier than {lo}")
                note("age.dob_to", f"not later than {hi}")
            elif len(single) == 1:
                lo = next(iter(single))
                out["age"] = {"dob_from": parse_date(lo).isoformat()}
                note("age.dob_from", f"born not earlier than {lo}")
            m = _first([rf"must not have attained the age of (\d+) years on the ({DATE_RE})"], flat)
            if m:
                out["age"]["max"] = int(m.group(1))
                out["age"]["as_on"] = parse_date(m.group(2)).isoformat()
                note("age.max", m.group(0))
                note("age.as_on", m.group(0))
    return out


# ------------------------------------------------------------------ Gemini
PROMPT = """You extract facts from an Indian government recruitment/exam notification.
Return ONLY JSON with this shape (use null or [] when the text does not state a field; never guess):
{"title_en": str|null, "notice_no": str|null, "total_vacancies": int|null,
 "posts": [{"name": str, "vacancies": int|null, "eligibility": str|null}],
 "dates": {"notification": "YYYY-MM-DD"|null, "apply_start": ..., "apply_end": ..., "exam": ..., "receipt_last": ...},
 "fee": [{"category": str, "amount_inr": int}], "fee_note": str|null,
 "age": {"min": int|null, "max": int|null, "as_on": "YYYY-MM-DD"|null, "dob_from": "YYYY-MM-DD"|null, "dob_to": "YYYY-MM-DD"|null},
 "selection_stages": [str], "qualification_tags": [one of "10th","12th","graduate","iti","diploma","btech"],
 "evidence": {"<field path e.g. dates.apply_end, total_vacancies, fee.0, age.max, posts.0.vacancies>": {"quote": "<exact verbatim text copied from the source that contains the value>"}}}
Every non-null date, fee, age and vacancy value MUST have an evidence entry whose quote is copied character for character from the source.
SOURCE:
"""


def gemini_extract(b: SourceBundle, cfg: dict, model: str | None = None, client: httpx.Client | None = None) -> dict:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise ExtractError("GEMINI_API_KEY not set")
    from .parse import slice_sections
    model = model or cfg["default_model"]
    body = {
        "contents": [{"parts": [{"text": PROMPT + slice_sections(b.text)}]}],
        "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    c = client or httpx.Client(timeout=90)
    last: Exception | None = None
    for attempt in range(2):
        budget.reserve(model, cfg)  # raises BudgetExhausted when the day's allowance is gone
        r = c.post(url, json=body, headers={"x-goog-api-key": key})
        if r.status_code == 429:
            budget.mark_blocked(model)
            raise budget.BudgetExhausted(f"429 from {model}; stopping for the UTC day")
        if r.status_code in (401, 403):
            raise FatalAuth(f"{r.status_code} from Gemini API")
        if r.status_code >= 400:
            last = ExtractError(f"HTTP {r.status_code}")
            continue
        try:
            text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            data = json.loads(text)
            if not isinstance(data, dict):
                raise ValueError("not an object")
            return data
        except (KeyError, IndexError, ValueError) as e:
            last = ExtractError(f"bad JSON from model: {e}")
    raise last or ExtractError("extraction failed")


# ------------------------------------------------------------ record builder
def slugify(s: str) -> str:
    return re.sub(r"-{2,}", "-", re.sub(r"[^a-z0-9]+", "-", s.lower())).strip("-")


def make_id(org_short: str, title: str, abbrevs: dict[str, str] | None = None) -> str:
    t = title
    for long, short in (abbrevs or {}).items():
        t = re.sub(re.escape(long), short, t, flags=re.I)
    return slugify(f"{org_short} {t}")[:70].strip("-")


def build_record(extracted: dict, b: SourceBundle, src: dict, extractor: str, today: date | None = None) -> dict:
    today = today or datetime.now(timezone.utc).date()
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    title = extracted.get("title_en") or b.title
    dates = {k: v for k, v in (extracted.get("dates") or {}).items() if v}
    end = dates.get("apply_end")
    status = "upcoming"
    if end:
        status = "open" if date.fromisoformat(end) >= today else "closed"
    evidence = {}
    for path, e in (extracted.get("evidence") or {}).items():
        q = (e or {}).get("quote")
        if q:
            evidence[path] = {"quote": q, "page": b.page_of(q), "source_url": b.url_of(q)}
    rec = {
        "id": make_id(src["org"]["short"], title, src.get("abbrevs")),
        "org": src["org"],
        "title_en": title,
        "notice_no": extracted.get("notice_no"),
        "level": src.get("level", "central"),
        "qualification_tags": extracted.get("qualification_tags") or [],
        "total_vacancies": extracted.get("total_vacancies"),
        "posts": extracted.get("posts") or [],
        "dates": dates,
        "fee": extracted.get("fee") or [],
        "fee_note": extracted.get("fee_note"),
        "age": extracted.get("age") or {},
        "selection_stages": extracted.get("selection_stages") or [],
        "links": {
            "notification_pdf": b.pdf_url,
            "notification_pdf_hi": b.pdf_url_hi,
            "apply": src.get("apply_url"),
            "official_page": b.page_url,
            "official_site": src["org"]["official_site"],
        },
        "evidence": evidence,
        "status": status,
        "first_published": now,
        "last_verified": now,
        "partial": not (dates.get("apply_end") or dates.get("exam")),
        "review": {"reviewer": "unreviewed", "status": "pending", "extractor": extractor,
                   "source_sha256": b.pdf_sha256 or b.page_sha256},
    }
    return rec
