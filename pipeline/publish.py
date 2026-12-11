"""Review-queue operations: amend, publish, check, verify."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .models import Exam
from .runner import CACHE, EXAMS, PENDING, ROOT, review_sheet, write_json
from .validate import validate_exam


def _load_pending(cid: str) -> dict:
    f = PENDING / f"{cid}.json"
    if not f.exists():
        raise SystemExit(f"no pending record {cid}")
    return json.loads(f.read_text(encoding="utf-8"))


def _source_text(cid: str) -> str:
    f = CACHE / f"{cid}.txt"
    if not f.exists():
        raise SystemExit(f"source text cache missing for {cid}; re-run the pipeline for it")
    return f.read_text(encoding="utf-8")


def _merge(base: dict, patch: dict) -> dict:
    for k, v in patch.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v)
        else:
            base[k] = v
    return base


def amend(cid: str, patch_file: str, who: str) -> list[str]:
    """Reviewer edit. Lists replace, dicts merge. Evidence entries get page/url filled from the source."""
    entry = _load_pending(cid)
    patch = json.loads(Path(patch_file).read_text(encoding="utf-8"))
    text = _source_text(cid)
    rec = _merge(entry["record"], patch)
    _fill_evidence(rec, text)
    exam = Exam.model_validate(rec)
    problems = validate_exam(exam, text)
    entry["record"] = exam.model_dump(mode="json", exclude_none=True)
    entry["validation"] = problems
    entry["flags"] = [f for f in entry.get("flags", [])]
    entry.setdefault("notes", []).append(f"Amended by {who}; re-validated against the source text.")
    write_json(PENDING / f"{cid}.json", entry)
    (PENDING / f"{cid}.md").write_text(review_sheet(entry), encoding="utf-8")
    return problems


def _fill_evidence(rec: dict, text: str) -> None:
    import re
    pages = re.split(r"\[\[PDF PAGE (\d+)\]\]", text)
    page_texts = {int(pages[i]): pages[i + 1] for i in range(1, len(pages) - 1, 2)}
    from .validate import norm
    links = rec["links"]
    for path, ev in rec["evidence"].items():
        if ev.get("page") and ev.get("source_url"):
            continue
        q = norm(ev["quote"])
        hit = next((n for n, t in sorted(page_texts.items()) if q in norm(t)), None)
        ev["page"] = hit
        ev["source_url"] = (links.get("notification_pdf") if hit else links.get("official_page")) or links["official_site"]


def publish(cid: str, reviewer: str, status: str) -> None:
    entry = _load_pending(cid)
    text = _source_text(cid)
    rec = entry["record"]
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    rec["review"].update({"reviewer": reviewer, "status": status, "reviewed_at": now})
    rec["last_verified"] = now
    exam = Exam.model_validate(rec)
    problems = validate_exam(exam, text)
    if problems:
        raise SystemExit("cannot publish, validation problems:\n- " + "\n- ".join(problems))
    existing = EXAMS / f"{cid}.json"
    if existing.exists():
        old = json.loads(existing.read_text(encoding="utf-8"))
        rec["first_published"] = old["first_published"]
    write_json(existing, Exam.model_validate(rec).model_dump(mode="json", exclude_none=True))
    for ext in (".json", ".md"):
        (PENDING / f"{cid}{ext}").unlink(missing_ok=True)


def check_all() -> list[str]:
    """Offline check of every published record: schema, allow-list, evidence presence, and a source
    quote check when the cached source text exists."""
    errs: list[str] = []
    for f in sorted(EXAMS.glob("*.json")):
        try:
            exam = Exam.model_validate_json(f.read_text(encoding="utf-8"))
        except Exception as e:
            errs.append(f"{f.name}: {str(e)[:300]}")
            continue
        cache = CACHE / f"{exam.id}.txt"
        if cache.exists():
            probs = validate_exam(exam, cache.read_text(encoding="utf-8"))
        else:
            from .validate import _walk_values, host_allowed, load_allowlist
            allow = load_allowlist()
            probs = [f"{p}: no evidence" for p, _ in _walk_values(exam) if p not in exam.evidence]
            probs += [f"link not allowed: {u}" for u in exam.links.model_dump().values() if u and not host_allowed(u, allow)]
        errs += [f"{f.name}: {p}" for p in probs]
    return errs
