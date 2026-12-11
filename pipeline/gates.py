"""Gates that replace human review: date sanity, URL resolves, originality, confidence score.

Everything here is deterministic. The LLM never scores its own output.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Callable

from .validate import host_allowed, norm

CORE_DATES = ("notification", "apply_start", "apply_end", "fee_last", "exam", "admit_card", "result", "receipt_last")


def check_dates(rec: dict, today: date, back: int = 1, forward: int = 3) -> list[str]:
    """Problems with the dates of a record (plain dict, ISO date strings). Every problem is a hard fail."""
    out: list[str] = []
    d: dict[str, date] = {}
    for k, v in (rec.get("dates") or {}).items():
        if not v:
            continue
        try:
            d[k] = date.fromisoformat(str(v))
        except ValueError:
            out.append(f"date: dates.{k} is not a valid date ({v})")
    for k, v in d.items():
        if not (today.year - back <= v.year <= today.year + forward):
            out.append(f"date: dates.{k} {v.isoformat()} is outside {today.year - back}..{today.year + forward}")
    end, start = d.get("apply_end"), d.get("apply_start")
    if end and rec.get("status") == "open" and end < today:
        out.append(f"date: status is open but apply_end {end.isoformat()} is in the past")
    if end and end < today and rec.get("status") != "closed":
        out.append(f"date: apply_end {end.isoformat()} is in the past, status must be closed")
    if end and start and end < start:
        out.append("date: apply_end is before apply_start")
    note = d.get("notification")
    for k in ("exam", "result", "admit_card"):
        if note and d.get(k) and d[k] < note:
            out.append(f"date: {k} {d[k].isoformat()} is before notification {note.isoformat()}")
    return out


def check_url_resolves(url: str, fetcher, ok: set[str] | None = None) -> tuple[bool, str]:
    """True when the URL answers 2xx after redirects (honest UA, robots.txt honoured by the fetcher).
    A PDF link must really be a PDF (content type or %PDF magic). URLs in `ok` were already fetched this run."""
    if ok and url in ok:
        return True, ""
    try:
        got = fetcher.get(url)
    except Exception as e:  # blocked, TLS, timeout, 4xx/5xx: all mean the link does not resolve for us
        return False, f"url: {url} does not resolve ({type(e).__name__}: {str(e)[:120]})"
    if not (200 <= got.status < 300):
        return False, f"url: {url} answered {got.status}"
    if url.lower().split("?")[0].endswith(".pdf") and not (
            "pdf" in got.content_type.lower() or got.content[:5] == b"%PDF-"):
        return False, f"url: {url} is not a PDF"
    if ok is not None:
        ok.add(url)
    return True, ""


def _grams(text: str, n: int) -> set[tuple[str, ...]]:
    w = norm(text).split()
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def originality_ok(summary: str, source_text: str, run: int = 8) -> bool:
    """False when the summary copies `run` or more consecutive words from the source text."""
    if not summary or not summary.strip():
        return False
    return not (_grams(summary, run) & _grams(source_text, run))


def score(rec: dict, flags: list[str], *, classified: bool, urls_ok: bool, has_pdf_text: bool,
          summary_ok: bool) -> float:
    """0..1. +0.25 title and kind classified from the notice, +0.25 official links resolve on allowed hosts,
    +0.15 per core date with a validated quote (max 0.30), +0.10 PDF text, +0.10 summary original,
    -0.10 per field the validator stripped."""
    ev = rec.get("evidence") or {}
    dated = [k for k in (rec.get("dates") or {}) if f"dates.{k}" in ev]
    s = 0.25 * bool(classified and len(rec.get("title_en") or "") > 0)
    s += 0.25 * bool(urls_ok)
    s += 0.15 * min(len(dated), 2)
    s += 0.10 * bool(has_pdf_text)
    s += 0.10 * bool(summary_ok)
    s -= 0.10 * len(flags)
    return round(max(0.0, min(1.0, s)), 2)


def title_is_link(title: str) -> bool:
    """'https://x/Notice.pdf' or 'Notice.pdf' is not a title a reader can use."""
    t = title.strip()
    return bool(re.match(r"(?i)^(?:https?://|www\.)", t) or re.fullmatch(r"(?i)\S+\.(?:pdf|html?|aspx?|php|docx?|jpe?g|png)", t))


def decide(rec: dict, problems: list[str], flags: list[str], *, today: date, classified: bool, kind_known: bool,
           urls_ok: bool, url_reasons: list[str], has_pdf_text: bool, summary_ok: bool,
           cfg: dict) -> tuple[str, list[str], float]:
    """("publish"|"quarantine", reasons, score). `problems` are the validator problems left after stripping."""
    reasons: list[str] = [f"validation: {p}" for p in problems]
    reasons += url_reasons
    if len(rec.get("title_en") or "") < cfg.get("min_title_chars", 12):
        reasons.append("title: shorter than the minimum length")
    if title_is_link(rec.get("title_en") or ""):
        reasons.append("title: is a URL or file name, not a notice title")
    if not kind_known:
        reasons.append("kind: unknown, no keyword matched the title and the source has no default kind")
    win = cfg.get("date_window_years", {})
    reasons += check_dates(rec, today, win.get("back", 1), win.get("forward", 3))
    for u in (rec.get("links") or {}).values():
        if u and not host_allowed(u):
            reasons.append(f"validation: host not on allow-list ({u})")
    sc = score(rec, flags, classified=classified, urls_ok=urls_ok and not url_reasons, has_pdf_text=has_pdf_text,
               summary_ok=summary_ok)
    hard = bool(reasons)
    if not hard and sc < cfg.get("threshold", 0.60):
        reasons.append(f"score: {sc:.2f} is below the threshold {cfg.get('threshold', 0.60):.2f}")
    return ("quarantine" if reasons else "publish"), sorted(set(reasons)), sc
