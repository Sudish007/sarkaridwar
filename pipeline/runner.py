"""discover -> fetch -> extract -> validate -> gates -> publish or quarantine."""
from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from collections import deque
from datetime import date, datetime, timezone
from html import unescape
from pathlib import Path

import yaml

import httpx

from . import autopublish as ap, budget, caps as capmod, classify, extract as ex, fetch as fx, gates, parse, sources
from .models import Exam
from .validate import validate_exam, norm

log = logging.getLogger("pipeline.run")
ROOT = Path(__file__).resolve().parent.parent
PENDING = ROOT / "data" / "pending"
EXAMS = ROOT / "data" / "exams"
CACHE = ROOT / ".cache" / "source"


def load_sources() -> list[dict]:
    return yaml.safe_load((ROOT / "data" / "sources.yaml").read_text(encoding="utf-8"))["sources"]


def published_pages() -> set[str]:
    """Official pages of already published exams; these are not new candidates."""
    out: set[str] = set()
    for f in EXAMS.glob("*.json"):
        page = json.loads(f.read_text(encoding="utf-8"))["links"].get("official_page")
        if page:
            out.add(page)
    return out


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def strip_failed(rec: dict, problems: list[str]) -> list[str]:
    """Null every field whose evidence failed, so a bad value never reaches the queue."""
    flags = []
    for p in problems:
        path = p.split(":")[0]
        if path.startswith("evidence."):
            rec.get("evidence", {}).pop(path[len("evidence."):], None)
            flags.append(f"{path} removed: {p.split(':', 1)[1].strip()}")
            continue
        if path.startswith(("links", "org")) or " " in path:
            continue
        parts = path.split(".")
        cur = rec
        try:
            for k in parts[:-1]:
                cur = cur[int(k)] if isinstance(cur, list) else cur[k]
            last = parts[-1]
            if isinstance(cur, list):
                cur[int(last)] = None
            elif last in cur:
                cur[last] = None
            flags.append(f"{path} removed: {p.split(':', 1)[1].strip()}")
        except (KeyError, IndexError, ValueError):
            continue
        rec.get("evidence", {}).pop(path, None)
    rec["fee"] = [f for f in rec.get("fee", []) if f]
    rec["dates"] = {k: v for k, v in rec.get("dates", {}).items() if v}
    rec["age"] = {k: v for k, v in rec.get("age", {}).items() if v}
    if rec.get("posts"):
        rec["posts"] = [{k: v for k, v in p.items() if v is not None} for p in rec["posts"]]
    return flags


def review_sheet(entry: dict) -> str:
    rec, probs, flags = entry["record"], entry["validation"], entry["flags"]
    L = [f"# Review: {rec['title_en']}", ""]
    if probs or rec.get("partial") or flags:
        L += ["> **ATTENTION**: "
              + ("record is PARTIAL (core dates missing). " if rec.get("partial") else "")
              + (f"{len(probs)} validation problem(s). " if probs else "")
              + (f"{len(flags)} field(s) removed by validator. " if flags else ""), ""]
    L += [f"- id: `{rec['id']}`", f"- extractor: {rec['review']['extractor']}",
          f"- source sha256: `{rec['review']['source_sha256']}`", f"- official page: {rec['links'].get('official_page')}",
          f"- notification PDF: {rec['links'].get('notification_pdf')}", ""]
    for n in entry.get("notes", []):
        L.append(f"- note: {n}")
    L += ["", "| Field | Value | Evidence quote | Page |", "|---|---|---|---|"]
    for path, e in rec["evidence"].items():
        val = rec
        try:
            for k in path.split("."):
                val = val[int(k)] if isinstance(val, list) else val[k]
        except (KeyError, IndexError, ValueError):
            val = "?"
        if isinstance(val, dict):
            val = val.get("amount_inr", val)
        q = e["quote"].replace("|", "\\|")
        L.append(f"| {path} | {val} | {q} | {e.get('page') or 'web page'} |")
    if probs:
        L += ["", "## Validation problems", *[f"- {p}" for p in probs]]
    if flags:
        L += ["", "## Removed fields", *[f"- {f}" for f in flags]]
    return "\n".join(L) + "\n"


def save_pending(entry: dict, source_text: str) -> None:
    rec = entry["record"]
    write_json(PENDING / f"{rec['id']}.json", entry)
    (PENDING / f"{rec['id']}.md").write_text(review_sheet(entry), encoding="utf-8")
    CACHE.mkdir(parents=True, exist_ok=True)
    (CACHE / f"{rec['id']}.txt").write_text(source_text, encoding="utf-8")


class Unchanged(Exception):
    """The page content is the same as when the item was quarantined; nothing to redo."""


# Bump when extraction changes so items quarantined by an older extractor are tried again.
EXTRACTOR_VERSION = 4


def clean_item_title(t: str) -> str:
    """List-row link text -> notice title: drop upload-date tails, '| 2026-11-20' suffixes and 'New' badges."""
    t = re.sub(r"\s+", " ", t or "").strip()
    t = re.sub(r"(?i)(release|notice)(regarding)", r"\1 \2", t)
    for _ in range(2):
        t = re.sub(r"(?i)[\s|,(\-]*\buploaded\s*date\b\s*[:\-]*\s*\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\)?\s*$", "", t)
        t = re.sub(r"\s*\|\s*\d{4}-\d{2}-\d{2}\s*$", "", t)
        t = re.sub(r"\s*\(\s*\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\s*\)\s*$", "", t)
        t = re.sub(r"(?i)\s+new$", "", t)
        t = re.sub(r"(?i)\s*[\(\[]\s*(?:pdf|file)?[\s,:-]*[\d.,]+\s*[km]b\s*[\)\]]\s*$", "", t)  # "(PDF 1.2 MB)", "[345 KB]"
        t = re.sub(r"(?i)\s*[\(\[]\s*pdf\s*[\)\]]\s*$", "", t)
        t = re.sub(r"(?i)\s*\buploaded\s*(?:on|date)?\b\s*[:\-]*\s*\d{1,2}[\s./-]+(?:\d{1,2}|[a-z]{3,9})[\s./,-]+\d{2,4}\s*$", "", t)
        t = re.sub(r"\s*(?:हेतु|के लिए)?\s*क्लिक\s*करें\s*$", "", t)  # "click here" tails on Hindi rows
    return t.strip(" -|,:")


def content_sha(page) -> str:
    """Change-detection hash. PDFs: the bytes. HTML: the visible text, because pages carry per-request
    CSP nonces and tokens that change the bytes on every fetch while the notice is the same."""
    if _is_pdf(page):
        return page.sha256
    return hashlib.sha256(parse.html_to_text(page.content.decode("utf-8", "replace")).encode("utf-8")).hexdigest()


def _is_pdf(page) -> bool:
    return "pdf" in (page.content_type or "").lower() or page.content[:5] == b"%PDF-"


def _pdf_bundle(url: str, page, src: dict, item_title: str, summary: dict, notes: list[str]) -> ex.SourceBundle:
    """The candidate itself is a PDF (list pages that link notices straight to PDFs). The list-row link text is
    the title; the PDF text is the source every quote is checked against."""
    title = clean_item_title(item_title) or url
    b = ex.SourceBundle(source_id=src["id"], page_url=url, title=title, page_text=title, page_sha256=page.sha256,
                        pdf_url=url, pdf_sha256=page.sha256)
    try:
        b.pdf_pages = parse.pdf_to_pages(page.content)
    except parse.NeedsOCR:
        b.needs_ocr = True
        notes.append("PDF has no text layer (needs_ocr); queued for manual entry.")
        summary["needs_ocr"] += 1
    except Exception as e:  # damaged PDF: keep the link, no text
        notes.append(f"PDF could not be read: {str(e)[:120]}")
    return b


def process_candidate(url: str, src: dict, fetcher: fx.Fetcher, cfg: dict, use_llm: bool, summary: dict, *,
                      model: str | None = None, unchanged_sha: str | None = None, item_title: str = "",
                      today: date | None = None, list_date: str = ""):
    page = fetcher.get(url)
    if unchanged_sha and content_sha(page) == unchanged_sha:
        raise Unchanged(url)
    if _is_pdf(page):
        notes: list[str] = []
        b = _pdf_bundle(url, page, src, item_title, summary, notes)
        return _finish(b, url, src, cfg, use_llm, summary, notes, [url], page.sha256, model, item_title, today, list_date)
    html = page.content.decode("utf-8", "replace")
    tree_title = ""
    m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S | re.I)
    if m:
        tree_title = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(1))).strip()
    if not tree_title:
        t = re.search(r"<title>(.*?)</title>", html, re.S | re.I)
        tree_title = re.sub(r"\s+", " ", t.group(1)).strip() if t else url
    tree_title = unescape(tree_title)
    text = parse.html_to_text(html)
    pdfs = parse.content_pdf_links(html, url)
    hi = [p for p in pdfs if re.search(r"hindi|hin", p.rsplit("/", 1)[-1], re.I)]
    en = [p for p in pdfs if p not in hi]
    en.sort(key=lambda p: 0 if re.search(r"notif|notice|advt", p.rsplit("/", 1)[-1], re.I) else 1)
    b = ex.SourceBundle(source_id=src["id"], page_url=url, title=tree_title, page_text=text, page_sha256=content_sha(page),
                        pdf_url=en[0] if en else None, pdf_url_hi=hi[0] if hi else None)
    notes: list[str] = []
    fetched = [url]
    if b.pdf_url and not re.search(r"notif|notice|advt", b.pdf_url.rsplit("/", 1)[-1], re.I):
        notes.append("The PDF file name does not look like a notification; check it is the right document.")
    if b.pdf_url:
        try:
            pdf = fetcher.get(b.pdf_url)
            fetched.append(b.pdf_url)
            b.pdf_sha256 = pdf.sha256
            b.pdf_pages = parse.pdf_to_pages(pdf.content)
        except parse.NeedsOCR:
            b.needs_ocr = True
            notes.append("PDF has no text layer (needs_ocr); queued for manual entry.")
            summary["needs_ocr"] += 1
        except (fx.Blocked, RuntimeError, httpx.HTTPError) as e:
            notes.append(f"PDF fetch failed, link dropped: {e}")
            b.pdf_url = None
    return _finish(b, url, src, cfg, use_llm, summary, notes, fetched, b.page_sha256, model, item_title, today, list_date)


def listed_date(text: str) -> tuple[date, str] | None:
    """The date a notice-list row shows, with the exact substring it came from; None when there is no clear date."""
    text = re.sub(r"\s+", " ", text or "").strip()
    for m in re.finditer(r"\d{4}-\d{2}-\d{2}", text):
        try:
            return date.fromisoformat(m.group(0)), m.group(0)
        except ValueError:
            continue
    m = re.search(ex.DATE_RE, text)
    d = ex.parse_date(m.group(0)) if m else None
    return (d, m.group(0)) if m and d else None


def _add_listed_date(extracted: dict, b: ex.SourceBundle, list_date: str) -> None:
    """The official list shows a date next to the notice. Record it as the notification date, quoted from the list
    row, when the notice text gave none and no later-dated event contradicts it. Never guessed: no clear date, no entry."""
    got = listed_date(list_date)
    dates = extracted.setdefault("dates", {})
    if not got or dates.get("notification"):
        return
    d, quote = got
    for k in ("exam", "result", "admit_card"):
        if dates.get(k) and str(dates[k]) < d.isoformat():
            return
    b.page_text = f"{b.page_text}\nDate shown in the official notice list: {quote}"
    dates["notification"] = d.isoformat()
    extracted.setdefault("evidence", {})["dates.notification"] = {"quote": quote}


def _finish(b: ex.SourceBundle, url: str, src: dict, cfg: dict, use_llm: bool, summary: dict, notes: list[str],
            fetched: list[str], page_sha256: str, model: str | None, item_title: str, today: date | None,
            list_date: str = ""):
    extracted, extractor = None, "rules-fallback"
    if use_llm:
        try:
            extracted = ex.gemini_extract(b, cfg, model=model)
            extractor = model or cfg["default_model"]
        except budget.BudgetExhausted as e:
            notes.append(f"LLM skipped: {e}")
            summary["budget_exhausted"] = True
        except ex.ExtractError as e:
            notes.append(f"LLM failed, used fallback: {e}")
    else:
        notes.append("GEMINI_API_KEY not set or LLM disabled: used rule-based extractors (design.md section 5).")
    if extracted is None:
        extracted = ex.rules_extract(b)
    _add_listed_date(extracted, b, list_date)
    title = extracted.get("title_en") or b.title
    kind, kind_source = classify.classify_kind(title), "title"
    if not kind and item_title:
        kind = classify.classify_kind(item_title)
    if not kind and extracted.get("kind") in classify.KINDS:
        kind, kind_source = extracted["kind"], "llm"
    if not kind and src.get("default_kind") in classify.KINDS:
        kind, kind_source = src["default_kind"], "source"
    if not kind:
        kind_source = None
    rec = ex.build_record(extracted, b, src, extractor, today=today, kind=kind)
    problems = validate_exam(Exam.model_validate(rec), b.text) if _schema_ok(rec) else ["schema: invalid record"]
    flags = strip_failed(rec, problems) if problems else []
    problems2 = validate_exam(Exam.model_validate(rec), b.text) if _schema_ok(rec) else problems
    return {"candidate": {"source_id": src["id"], "url": url, "found_at": datetime.now(timezone.utc).isoformat()},
            "record": rec, "validation": problems2, "flags": flags, "notes": notes, "fetched": fetched,
            "page_sha256": page_sha256, "kind_source": kind_source, "extractor_version": EXTRACTOR_VERSION,
            "has_pdf_text": bool(b.pdf_pages) and parse.readable("\n".join(b.pdf_pages)),
            "summary_original": bool(extracted.get("summary_en")) and rec["summary_en"] == extracted["summary_en"].strip()}, b.text


def _schema_ok(rec: dict) -> bool:
    try:
        Exam.model_validate(rec)
        return True
    except Exception as e:  # pydantic ValidationError
        log.warning("schema error: %s", str(e)[:300])
        return False


def _gate(entry: dict, fetcher, pcfg: dict, today: date) -> tuple[str, list[str], float]:
    rec = entry["record"]
    ok = set(entry["fetched"])
    url_reasons = []
    for k in ("official_page", "notification_pdf"):
        u = rec["links"].get(k)
        if u:
            good, why = gates.check_url_resolves(u, fetcher, ok)
            if not good:
                url_reasons.append(why)
    verdict, reasons, sc = gates.decide(rec, entry["validation"], entry["flags"], today=today,
                                        classified=entry["kind_source"] == "title", kind_known=entry["kind_source"] is not None,
                                        urls_ok=not url_reasons, url_reasons=url_reasons, has_pdf_text=entry["has_pdf_text"],
                                        summary_ok=entry["summary_original"], cfg=pcfg)
    if rec.get("kind") == "job" and classify.is_candidate_list(
            rec.get("title_en", ""), (rec["links"].get("notification_pdf") or "").rsplit("/", 1)[-1]):
        reasons = sorted(set(reasons) | {"kind: document is a list of candidates, not a recruitment notice"})
        verdict = "quarantine"
    listed = _list_date(entry.get("list_date", ""))
    back = pcfg.get("date_window_years", {}).get("back", 1)
    if listed and listed.year < today.year - back:  # an old notice still linked from the list page is not news
        reasons = sorted(set(reasons) | {f"date: list date {listed.isoformat()} is older than {today.year - back}"})
        verdict = "quarantine"
    return verdict, reasons, sc


def _list_date(text: str) -> date | None:
    got = listed_date(text)
    return got[0] if got else None


def _id_taken(rid: str, url: str, index: dict[str, str], quar: dict[str, dict]) -> bool:
    """True when `rid` already belongs to a different notice URL (published or quarantined)."""
    q = quar.get(rid)
    if q and q["url"] != url:
        return True
    urls = {u for u, i in index.items() if i == rid}
    return bool(urls) and url not in urls


def _known_urls(store: ap.Store, index: dict[str, str]) -> set[str]:
    known = set(index)
    for n in store.names(ap.EXAMS_DIR):
        links = (store.read_json(f"{ap.EXAMS_DIR}/{n}") or {}).get("links", {})
        known |= {u for u in (links.get("official_page"), links.get("notification_pdf")) if u}
    return known


def run(only: str | None = None, match: str | None = None, max_candidates: int | None = None,
        no_llm: bool = False, delay: float = fx.HOST_DELAY, *, root: Path | None = None, fetcher=None,
        sources_list: list[dict] | None = None, now: datetime | None = None, cfg: dict | None = None,
        pcfg: dict | None = None, clock=None) -> dict:
    """One auto-publish pass. Every write is buffered in a Store and flushed once at the very end,
    so an exception anywhere leaves data/ exactly as it was."""
    import os
    root = Path(root or ROOT)
    now = now or datetime.now(timezone.utc)
    today = now.date()
    cfg = cfg or budget.load_config()
    pcfg = pcfg or ap.load_config()
    clock = clock or time.monotonic
    started = clock()
    budget_s = float(pcfg.get("run_time_budget_s") or 0)  # 0 = no wall-clock limit
    per_src = int(pcfg.get("per_source_max_new") or 0)    # 0 = no per-source share
    fetcher = fetcher or fx.Fetcher(delay=delay)
    use_llm = bool(os.environ.get("GEMINI_API_KEY", "").strip()) and not no_llm
    summary = {"sources": 0, "candidates": 0, "published": 0, "updated": 0, "unchanged": 0, "skipped_manual": 0,
               "quarantined": 0, "quarantine_unchanged": 0, "deferred": 0, "skipped_known": 0, "failed": [],
               "needs_ocr": 0, "budget_exhausted": False, "llm": use_llm}
    store = ap.Store(root)
    caps = capmod.Caps(store, pcfg, now)
    index = ap.load_index(store)
    known = _known_urls(store, index)
    quar = ap.load_quarantine(store)
    quar_by_url = {q["url"]: q for q in quar.values()}
    budget.set_run_limits(pcfg["llm"]["per_run_calls"])
    try:
        queues: list[tuple[dict, deque]] = []
        for src in (sources_list if sources_list is not None else load_sources()):
            if only and src["id"] != only:
                continue
            if not src.get("enabled") or src.get("adapter") == "manual":
                log.info("source %s disabled: %s", src["id"], src.get("reason"))
                continue
            summary["sources"] += 1
            try:
                items = sources.discover(src, fetcher)
            except (fx.Blocked, RuntimeError, httpx.HTTPError) as e:
                log.warning("source %s skipped: %s", src["id"], e)
                summary["failed"].append({"source": src["id"], "error": str(e)})
                continue
            store.write_json(f"data/state/{src['id']}.json", {"item_count": len(items)}, sort_keys=True)
            new = [i for i in items if i.url not in known]
            summary["skipped_known"] += len(items) - len(new)
            if match:
                new = [i for i in new if re.search(match, i.url)]
            # never-seen notices first, then quarantined ones that are due a retry, so retries cannot starve new items
            new = [i for i in new if i.url not in quar_by_url] + [i for i in new if i.url in quar_by_url]
            if max_candidates:
                new = new[:max_candidates]
            queues.append((src, deque(new)))
        attempts = {s["id"]: 0 for s, _ in queues}
        stop = False
        while not stop and any(qq for _, qq in queues):
            for src, queue in queues:  # round-robin: one candidate per source per turn
                if not queue:
                    continue
                if budget_s and clock() - started > budget_s:
                    log.warning("run time budget of %ss used; flushing what is done", budget_s)
                    stop = True
                    break
                if not caps.allow():
                    stop = True
                    break
                if per_src and attempts[src["id"]] >= per_src:
                    summary["deferred"] += len(queue)  # a later run picks them up
                    queue.clear()
                    continue
                item = queue.popleft()
                attempts[src["id"]] += 1
                q = quar_by_url.get(item.url)
                skip_sha = (q["page_sha256"] if q and (q["abandoned"] or not q["transient"])
                            and q.get("extractor_version", 1) == EXTRACTOR_VERSION else None)
                summary["candidates"] += 1
                try:
                    entry, text = process_candidate(item.url, src, fetcher, cfg, use_llm and not summary["budget_exhausted"],
                                                    summary, unchanged_sha=skip_sha, item_title=item.title, today=today,
                                                    list_date=item.date_text)
                    entry["list_date"] = item.date_text
                    verdict, reasons, sc = _gate(entry, fetcher, pcfg, today)
                    if (verdict == "quarantine" and use_llm and not summary["budget_exhausted"]
                            and pcfg["borderline_from"] <= sc < pcfg["threshold"] and len(reasons) == 1
                            and budget.run_remaining(cfg["second_opinion_model"]) > 0):
                        entry2, text2 = process_candidate(item.url, src, fetcher, cfg, True, summary,
                                                          model=cfg["second_opinion_model"], item_title=item.title, today=today,
                                                          list_date=item.date_text)
                        entry2["list_date"] = item.date_text
                        v2, r2, s2 = _gate(entry2, fetcher, pcfg, today)
                        if s2 >= sc:
                            entry, text, verdict, reasons, sc = entry2, text2, v2, r2, s2
                except Unchanged:
                    summary["quarantine_unchanged"] += 1
                    attempts[src["id"]] -= 1  # a cheap skip must not use the source's share of the run
                    continue
                except ex.FatalAuth:
                    raise
                except Exception as e:  # keep the batch going; report in summary
                    log.warning("candidate failed %s: %s", item.url, e)
                    summary["failed"].append({"url": item.url, "error": str(e)[:200]})
                    continue
                rec = entry["record"]
                if _id_taken(rec["id"], item.url, index, quar):  # another notice slugs the same: keep both
                    rec["id"] = f"{rec['id'][:61].strip('-')}-{hashlib.sha1(item.url.encode()).hexdigest()[:8]}"
                if q and q["id"] != rec["id"]:  # same URL, new id (better title): drop the stale entry
                    store.delete(f"{ap.QUAR_DIR}/{q['id']}.json")
                    quar.pop(q["id"], None)
                    q = None
                if verdict == "publish":
                    outcome = ap.publish_auto(store, rec, sc, now)
                    key = {"new": "published", "updated": "updated", "unchanged": "unchanged",
                           "skipped-manual": "skipped_manual"}[outcome]
                    summary[key] += 1
                    if outcome == "new":
                        caps.record()
                    if outcome != "skipped-manual":
                        ap.index_record(index, rec)
                        known |= {item.url, *index}
                    if rec["id"] in quar:
                        store.delete(f"{ap.QUAR_DIR}/{rec['id']}.json")
                        quar.pop(rec["id"])
                    cache = root / ".cache" / "source"  # gitignored; lets check_all re-verify quotes later
                    cache.mkdir(parents=True, exist_ok=True)
                    (cache / f"{rec['id']}.txt").write_text(text, encoding="utf-8")
                else:
                    quar[rec["id"]] = ap.quarantine(store, entry, reasons, sc, now, pcfg, quar.get(rec["id"]) or q)
                    quar_by_url[item.url] = quar[rec["id"]]
                    summary["quarantined"] += 1
        summary["deferred"] += sum(len(qq) for _, qq in queues)  # left in the queues by a cap or the time budget
        ap.save_index(store, index)
        ap.write_report(store)
        caps.flush_to(store)
        store.flush()  # the only place data/ is written
    finally:
        budget.set_run_limits({})
    return summary