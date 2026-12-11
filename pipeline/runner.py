"""monitor -> fetch -> extract -> validate -> pending queue."""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path

import yaml

from . import budget, extract as ex, fetch as fx, parse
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


def process_candidate(url: str, src: dict, fetcher: fx.Fetcher, cfg: dict, use_llm: bool, summary: dict):
    ua = src.get("user_agent")
    page = fetcher.get(url, ua=ua)
    html = page.content.decode("utf-8", "replace")
    tree_title = ""
    m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S | re.I)
    if m:
        tree_title = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(1))).strip()
    if not tree_title:
        t = re.search(r"<title>(.*?)</title>", html, re.S | re.I)
        tree_title = re.sub(r"\s+", " ", t.group(1)).strip() if t else url
    text = parse.html_to_text(html)
    pdfs = parse.find_pdf_links(html, url)
    hi = [p for p in pdfs if re.search(r"hindi|hin", p.rsplit("/", 1)[-1], re.I)]
    en = [p for p in pdfs if p not in hi]
    en.sort(key=lambda p: 0 if re.search(r"notif|notice|advt", p.rsplit("/", 1)[-1], re.I) else 1)
    b = ex.SourceBundle(source_id=src["id"], page_url=url, title=tree_title, page_text=text, page_sha256=page.sha256,
                        pdf_url=en[0] if en else None, pdf_url_hi=hi[0] if hi else None)
    notes: list[str] = []
    if b.pdf_url and not re.search(r"notif|notice|advt", b.pdf_url.rsplit("/", 1)[-1], re.I):
        notes.append("The PDF file name does not look like a notification; check it is the right document.")
    if b.pdf_url:
        try:
            pdf = fetcher.get(b.pdf_url, ua=ua)
            b.pdf_sha256 = pdf.sha256
            b.pdf_pages = parse.pdf_to_pages(pdf.content)
        except parse.NeedsOCR:
            b.needs_ocr = True
            notes.append("PDF has no text layer (needs_ocr); queued for manual entry.")
            summary["needs_ocr"] += 1
        except (fx.Blocked, RuntimeError) as e:
            notes.append(f"PDF fetch failed: {e}")
    extracted, extractor = None, "rules-fallback"
    if use_llm:
        try:
            extracted = ex.gemini_extract(b, cfg)
            extractor = cfg["default_model"]
        except budget.BudgetExhausted as e:
            notes.append(f"LLM skipped: {e}")
            summary["budget_exhausted"] = True
        except ex.ExtractError as e:
            notes.append(f"LLM failed, used fallback: {e}")
    else:
        notes.append("GEMINI_API_KEY not set or LLM disabled: used rule-based fallback extractor (design.md section 5).")
    if extracted is None:
        extracted = ex.fallback_extract(b)
    rec = ex.build_record(extracted, b, src, extractor)
    problems = validate_exam(Exam.model_validate(rec), b.text) if _schema_ok(rec) else ["schema: invalid record"]
    flags = strip_failed(rec, problems) if problems else []
    problems2 = validate_exam(Exam.model_validate(rec), b.text) if _schema_ok(rec) else problems
    return {"candidate": {"source_id": src["id"], "url": url, "found_at": datetime.now(timezone.utc).isoformat()},
            "record": rec, "validation": problems2, "flags": flags, "notes": notes}, b.text


def _schema_ok(rec: dict) -> bool:
    try:
        Exam.model_validate(rec)
        return True
    except Exception as e:  # pydantic ValidationError
        log.warning("schema error: %s", str(e)[:300])
        return False


def run(only: str | None = None, match: str | None = None, max_candidates: int | None = None,
        no_llm: bool = False, delay: float = fx.HOST_DELAY) -> dict:
    import os
    cfg = budget.load_config()
    fetcher = fx.Fetcher(delay=delay)
    use_llm = bool(os.environ.get("GEMINI_API_KEY", "").strip()) and not no_llm
    summary = {"sources": 0, "candidates": 0, "queued": 0, "skipped_unchanged": 0, "failed": [], "needs_ocr": 0,
               "budget_exhausted": False, "llm": use_llm}
    cap = cfg.get("daily_new_page_cap", 15)
    for src in load_sources():
        if only and src["id"] != only:
            continue
        if not src.get("enabled"):
            log.info("source %s disabled: %s", src["id"], src.get("reason"))
            continue
        summary["sources"] += 1
        state = fx.load_state(src["id"])
        try:
            lst = fetcher.get(src["list_url"], etag=state.get("etag"), ua=src.get("user_agent"))
        except (fx.Blocked, RuntimeError) as e:
            log.warning("source %s skipped: %s", src["id"], e)
            summary["failed"].append({"source": src["id"], "error": str(e)})
            continue
        if lst.not_modified:
            summary["skipped_unchanged"] += 1
            continue
        html = lst.content.decode("utf-8", "replace")
        links = sorted({u.split("#")[0] for u, _ in parse.html_links(html, src["list_url"]) if re.search(src["link_pattern"], u.split("#")[0])})
        if not links:
            log.error("source %s: zero matching links; layout may have changed", src["id"])
            summary["failed"].append({"source": src["id"], "error": "zero links parsed"})
            continue
        seen = set(state.get("links", [])) | published_pages()
        new = [u for u in links if u not in seen]
        if match:
            new = [u for u in new if re.search(match, u)]
        if max_candidates:
            new = new[:max_candidates]
        new = new[:cap]
        done = set(seen)
        for url in new:
            summary["candidates"] += 1
            try:
                res = process_candidate(url, src, fetcher, cfg, use_llm and not summary["budget_exhausted"], summary)
            except ex.FatalAuth:
                raise
            except Exception as e:  # keep the batch going; report in summary
                log.warning("candidate failed %s: %s", url, e)
                summary["failed"].append({"url": url, "error": str(e)[:200]})
                continue
            entry, text = res
            rid = entry["record"]["id"]
            if (EXAMS / f"{rid}.json").exists():
                entry["notes"].append("Possible update to a published exam; compare with data/exams before merging.")
            save_pending(entry, text)
            summary["queued"] += 1
            done.add(url)
        state["links"] = sorted(done)  # only candidates that reached the queue count as seen
        state["etag"] = lst.etag
        state["list_sha256"] = lst.sha256
        state["last_checked"] = datetime.now(timezone.utc).isoformat()
        fx.save_state(src["id"], state)
    return summary
