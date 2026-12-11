"""Extraction: Gemini free tier first, rule-based fallback when unavailable.

Both extractors return the same shape ("extracted"): partial Exam fields as plain
JSON plus an `evidence` map of field path -> {"quote": verbatim text}. Nothing here
decides what gets published; validate.py checks every quote against the source.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timezone

import httpx

from . import budget, classify
from .gates import originality_ok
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
DATE_RE = r"\d{1,2}(?:st|nd|rd|th)?[\s.\-/]+(?:\d{1,2}|[A-Za-z]{3,9})[\s.\-/,]+(?:\d{4}|\d{2}(?!\d))"


def parse_date(s: str) -> date | None:
    m = re.match(r"(\d{1,2})(?:st|nd|rd|th)?[\s.\-/]+(\d{1,2}|[A-Za-z]{3,9})[\s.\-/,]+(\d{4}|\d{2}(?!\d))", s.strip())
    if not m:
        return None
    d, mon, y = int(m.group(1)), m.group(2), int(m.group(3))
    if y < 100:
        y += 2000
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
                    if _vacancy_ok(int(nums[-1])):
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


def _vacancy_ok(n: int) -> bool:
    """A vacancy count is positive, below ten million and not a calendar year (1990-2100)."""
    return 0 < n < 10_000_000 and not 1990 <= n <= 2100
# ------------------------------------------------------- generic rules (any site)
_W = r"(?:(?!fee|payment)[A-Za-z]+\s*){0,6}"
LABELS = {
    "notification": r"(?:date of (?:notification|advertisement|publication)|(?:notification|advertisement|notice) date)",
    "apply_start": r"(?:(?:online )?applications? (?:start|starts|begin|begins|open|opens|commence|commences)(?: on)?|start(?:ing)? date(?: of (?:online )?applications?)?|date of start of (?:online )?applications?|apply(?:ing)? (?:online )?from)",
    "apply_end": rf"(?:last date(?: (?:to|for|of) {_W})?|closing date|(?:online )?applications? (?:close|closes|end|ends)(?: on)?)",
    "exam": r"(?:date of (?:the )?(?:written |online |main |preliminary |computer based )?exam(?:ination)?|exam(?:ination)? date|exam(?:ination)? (?:will be|is to be) held on)",
    "admit_card": r"(?:admit card(?: release| available| download)?(?: date)?|date of (?:release of )?admit card)",
    "result": r"(?:result(?: declaration)?(?: date)?|date of (?:declaration of )?result)",
}
_AMOUNT = r"(?:Rs\.?|\u20b9|INR)\s*(\d[\d,]*)"
_FEE_CATS = (r"(?:General|Unreserved|UR|EWS|OBC(?:\s*\(?(?:NCL|Non[\s-]*Creamy[^)]*)\)?)?|SC|ST|PwBD|PwD|PH|Female|Women|"
             r"Ex-?Servicem[ae]n|Transgender|All\s+(?:other\s+)?(?:categories|candidates))")
# one fee-table line: a category list ("General / OBC / EWS") then an amount, on the same line
_FEE_ROW = re.compile(rf"(?im)^[ \t]*(?P<cat>{_FEE_CATS}(?:[ \t]*(?:/|,|&|and|or)[ \t]*{_FEE_CATS})*)[ \t]*[:\-\u2013.]*[ \t]*"
                      rf"[ \t]*(?:Rs\.?|\u20b9|INR)\s*(?P<amt>\d[\d,]*)\b[ \t]*(?:/-|only)?")


def generic_extract(b: SourceBundle) -> dict:
    """Site-independent rules: dated labels, one vacancy number, one fee amount, maximum age.
    Every value carries the verbatim quote it came from; ambiguous text yields nothing."""
    pdf = "\n".join(b.pdf_pages)
    pools = [pdf, b.page_text] if pdf else [b.page_text]
    out: dict = {"dates": {}, "evidence": {}, "fee": [], "posts": [], "age": {}}
    ev = out["evidence"]
    if b.title:
        out["title_en"] = b.title

    def note(path: str, quote: str):
        ev[path] = {"quote": re.sub(r"\s+", " ", quote).strip()}

    for text in pools:
        flat = re.sub(r"[ \t]+", " ", text)
        for key, label in LABELS.items():
            if key in out["dates"]:
                continue
            # a line break between label and date is allowed only after an explicit ':' or '-' (PDF tables put
            # unrelated cells on the next line, e.g. "As per Admit Card\n30.11.2026" is a PST date)
            m = re.search(rf"{label}[ \t]*(?:[:\-\u2013][ \t]*\n?[ \t]*)?(?:is\s+|on\s+)?({DATE_RE})", flat, re.I)
            d = parse_date(m.group(1)) if m else None
            if m and d:
                out["dates"][key] = d.isoformat()
                note(f"dates.{key}", m.group(0))
        if "notification" not in out["dates"]:  # signature-block "Dated: 20.11.2026" is the notice's own date
            m = re.search(rf"(?im)^[^\n]{{0,40}}?\b(Dated?\s*:\s*({DATE_RE}))", flat)
            d = parse_date(m.group(2)) if m else None
            if m and d:
                out["dates"]["notification"] = d.isoformat()
                note("dates.notification", m.group(1))
        if "total_vacancies" not in out:
            hits = [m for m in re.finditer(
                r"(?<![\d,])(\d{1,3}(?:,\d{3})+|\d+)\s+(?:vacanc(?:y|ies)|posts?)\b"
                r"|\b(?:vacanc(?:y|ies)|posts?)\s*[:\-]\s*(\d{1,3}(?:,\d{3})+|\d+)"
                r"|\b(?:total|no\.?\s+of)\s+(?:no\.?\s+of\s+)?(?:vacanc(?:y|ies)|posts?)\s*[:\-]?\s*(\d{1,3}(?:,\d{3})+|\d+)\b",
                flat, re.I)]
            vals = {int((m.group(1) or m.group(2) or m.group(3)).replace(",", "")) for m in hits}
            if len(vals) == 1 and _vacancy_ok(next(iter(vals))):
                out["total_vacancies"] = next(iter(vals))
                note("total_vacancies", hits[0].group(0))
        if not out["fee"]:
            rows: list[tuple[str, int, str]] = []
            for m in _FEE_ROW.finditer(flat):  # "General / OBC ... Rs. 500" lines of a fee table
                cat = re.sub(r"\s+", " ", m.group("cat")).strip(" :-\u2013/")
                if cat and not any(cat.lower() == r[0].lower() for r in rows):
                    rows.append((cat, int(m.group("amt").replace(",", "")), m.group(0)))
            if rows:
                for i, (cat, amt, quote) in enumerate(rows[:8]):
                    out["fee"].append({"category": cat, "amount_inr": amt})
                    note(f"fee.{i}", quote)
            else:
                hits = list(re.finditer(rf"fee[^.\n]{{0,60}}?{_AMOUNT}", flat, re.I))
                vals = {int(m.group(1).replace(",", "")) for m in hits}
                if len(vals) == 1:
                    out["fee"].append({"category": "Application fee (see the notice for categories)", "amount_inr": next(iter(vals))})
                    note("fee.0", hits[0].group(0))
        if "max" not in out["age"]:
            m = re.search(r"not\s+(?:exceed|more than|be more than)\s+(\d{2})\s+years", flat, re.I)
            if m:
                out["age"]["max"] = int(m.group(1))
                note("age.max", m.group(0))
            else:
                m = re.search(r"\b(\d{2})\s*(?:to|-|\u2013)\s*(\d{2})\s*years\b", flat, re.I)
                if m and 14 <= int(m.group(1)) < int(m.group(2)) <= 70:
                    out["age"]["min"], out["age"]["max"] = int(m.group(1)), int(m.group(2))
                    note("age.min", m.group(0))
                    note("age.max", m.group(0))
    return out


def rules_extract(b: SourceBundle) -> dict:
    """UPSC-phrased rules first, then the generic rules fill whatever those missed."""
    out, gen = fallback_extract(b), generic_extract(b)
    for k, v in gen["dates"].items():
        if k not in out["dates"]:
            out["dates"][k] = v
            out["evidence"][f"dates.{k}"] = gen["evidence"][f"dates.{k}"]
    if "total_vacancies" not in out and "total_vacancies" in gen:
        out["total_vacancies"] = gen["total_vacancies"]
        out["evidence"]["total_vacancies"] = gen["evidence"]["total_vacancies"]
    if not out["fee"] and gen["fee"]:
        out["fee"] = gen["fee"]
        for i in range(len(gen["fee"])):
            out["evidence"][f"fee.{i}"] = gen["evidence"][f"fee.{i}"]
    for k, v in gen["age"].items():
        if k not in out["age"]:
            out["age"][k] = v
            out["evidence"][f"age.{k}"] = gen["evidence"][f"age.{k}"]
    out.setdefault("title_en", gen.get("title_en"))
    return out


# ------------------------------------------------------------------ Gemini
PROMPT = """You extract facts from an Indian government recruitment/exam notification.
Return ONLY JSON with this shape (use null or [] when the text does not state a field; never guess):
{"title_en": str|null, "notice_no": str|null, "total_vacancies": int|null,
 "posts": [{"name": str, "vacancies": int|null, "eligibility": str|null}],
 "kind": "job"|"result"|"admit-card"|"answer-key"|"syllabus"|"admission"|"scholarship"|"yojana"|null,
 "summary_en": str|null,
 "dates": {"notification": "YYYY-MM-DD"|null, "apply_start": ..., "apply_end": ..., "exam": ..., "admit_card": ..., "result": ..., "receipt_last": ...},
 "fee": [{"category": str, "amount_inr": int}], "fee_note": str|null,
 "age": {"min": int|null, "max": int|null, "as_on": "YYYY-MM-DD"|null, "dob_from": "YYYY-MM-DD"|null, "dob_to": "YYYY-MM-DD"|null},
 "selection_stages": [str], "qualification_tags": [any of "8th","10th","12th","graduate","pg","iti","diploma","btech","engineering","medical"],
 "evidence": {"<field path e.g. dates.apply_end, total_vacancies, fee.0, age.max, posts.0.vacancies>": {"quote": "<exact verbatim text copied from the source that contains the value>"}}}
"summary_en" is at most 60 words, in your own words, with no run of 8 or more consecutive words copied from the source.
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


def make_id(org_short: str, title: str, abbrevs: dict[str, str] | None = None, kind: str = "job",
            notice_no: str | None = None, url: str | None = None) -> str:
    """Stable id: slug(org + kind + title), kind omitted for jobs. A title with too little Latin text (Hindi-only
    titles slug to nothing) falls back to the notice number, else to a hash of the official URL, so two such
    notices never share an id. Slugs over 70 chars are cut and get an 8-char hash of the full slug."""
    t = title
    for long, short in (abbrevs or {}).items():
        t = re.sub(re.escape(long), short, t, flags=re.I)
    if len(slugify(t)) >= 8:
        body = t
    elif notice_no:
        body = notice_no
    elif url:
        body = f"{slugify(t)} {hashlib.sha1(url.encode()).hexdigest()[:10]}"
    else:
        body = t
    full = slugify(f"{org_short} {kind if kind != 'job' else ''} {body}")
    if len(full) <= 70:
        return full
    return f"{full[:61].strip('-')}-{hashlib.sha1(full.encode()).hexdigest()[:8]}"


KIND_LEAD = {"job": "recruitment notice", "result": "result notice", "admit-card": "admit card notice",
             "answer-key": "answer key notice", "syllabus": "syllabus notice", "admission": "admission notice",
             "scholarship": "scholarship notice", "yojana": "scheme notice"}


def _long(d: str) -> str:
    x = date.fromisoformat(d)
    return f"{x.day} {x.strftime('%B %Y')}"


def template_summary(rec: dict, max_words: int = 60) -> str:
    """Original summary built only from the record's own facts (no source prose)."""
    d = rec.get("dates") or {}
    s = f"{rec['org']['name']} has published a {KIND_LEAD.get(rec.get('kind', 'job'), 'notice')}: {rec['title_en']}."
    for key, text in (("apply_end", "Last date to apply is {}."), ("exam", "Exam date is {}."),
                      ("admit_card", "Admit card date is {}."), ("result", "Result date is {}.")):
        if d.get(key):
            s += " " + text.format(_long(d[key]))
    if rec.get("total_vacancies"):
        s += f" Total vacancies: {rec['total_vacancies']}."
    return " ".join(s.split()[:max_words])


def choose_summary(llm_summary: str | None, source_text: str, rec: dict, max_words: int = 60, run: int = 8) -> str:
    """The LLM summary only when short enough and not copied from the source; else the fact template."""
    if llm_summary and len(llm_summary.split()) <= max_words and originality_ok(llm_summary, source_text, run):
        return llm_summary.strip()
    return template_summary(rec, max_words)


def _qual_tags(kind: str, title: str, b: SourceBundle) -> list[str]:
    """Tags from the title; the notice text is read only for recruitment notices (see classify.qual_tags_for)."""
    body = ("\n".join(b.pdf_pages) or b.page_text) if kind == "job" else ""
    return classify.qual_tags_for(kind, title, body)
def build_record(extracted: dict, b: SourceBundle, src: dict, extractor: str, today: date | None = None,
                 kind: str | None = None) -> dict:
    today = today or datetime.now(timezone.utc).date()
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    title = extracted.get("title_en") or b.title
    llm_kind = extracted.get("kind")
    kind = kind or (llm_kind if llm_kind in classify.KINDS else None) or src.get("default_kind") or "job"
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
    notice_no = extracted.get("notice_no")
    rec = {
        "id": make_id(src["org"]["short"], title, src.get("abbrevs"), kind, notice_no, url=b.page_url),
        "kind": kind,
        "org": src["org"],
        "title_en": title,
        "notice_no": notice_no,
        "level": src.get("level", "central"),
        "state": src.get("state") or classify.state_from_text(title),
        "dept": (src.get("dept") or classify.dept_from_text(title, src["org"]["short"])
                 or {"university": "university", "psu": "psu", "bank": "bank", "railway": "railway",
                     "defence": "defence"}.get(src.get("level", ""), "other")),
        "qualification_tags": extracted.get("qualification_tags") or _qual_tags(kind, title, b),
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
        "partial": not any(dates.get(k) for k in ("apply_end", "exam", "admit_card", "result")),
        "review": {"reviewer": "unreviewed", "status": "pending", "extractor": extractor,
                   "source_sha256": b.pdf_sha256 or b.page_sha256},
    }
    rec["summary_en"] = choose_summary(extracted.get("summary_en"), b.text, rec)
    return rec