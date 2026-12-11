"""Auto-publish and quarantine writers. All writes go through Store, which buffers them in memory
and flushes only when the whole run ended without an exception, so a crash leaves data/ untouched."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import yaml

from .models import Exam

ROOT = Path(__file__).resolve().parent.parent
EXAMS_DIR = "data/exams"
QUAR_DIR = "data/quarantine"
INDEX = "data/state/index.json"


def load_config(path: Path | None = None) -> dict:
    cfg = yaml.safe_load((path or ROOT / "config" / "publish.yaml").read_text(encoding="utf-8"))
    over = os.environ.get("PUBLISH_CAPS_PER_RUN", "").strip()  # backfill runs raise the per-run cap; the daily cap stays
    if over.isdigit() and int(over) > 0:
        cfg["caps"]["per_run"] = int(over)
        cfg["caps"]["per_hour"] = max(cfg["caps"]["per_hour"], int(over))
        cfg["per_source_max_new"] = max(int(cfg.get("per_source_max_new") or 0), int(over))  # --max still bounds each source
    return cfg


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def dumps(obj, sort_keys: bool = False) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=sort_keys) + "\n"


class Store:
    """Read-through buffer over <root>/data. Nothing reaches disk before flush()."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self._w: dict[str, str] = {}
        self._del: set[str] = set()

    def _p(self, rel: str) -> Path:
        return self.root / rel

    def read_text(self, rel: str) -> str | None:
        if rel in self._del:
            return None
        if rel in self._w:
            return self._w[rel]
        p = self._p(rel)
        return p.read_text(encoding="utf-8") if p.exists() else None

    def read_json(self, rel: str, default=None):
        t = self.read_text(rel)
        return default if t is None else json.loads(t)

    def write_text(self, rel: str, text: str) -> None:
        self._del.discard(rel)
        self._w[rel] = text

    def write_json(self, rel: str, obj, sort_keys: bool = False) -> None:
        self.write_text(rel, dumps(obj, sort_keys))

    def delete(self, rel: str) -> None:
        self._w.pop(rel, None)
        self._del.add(rel)

    def names(self, rel_dir: str, suffix: str = ".json") -> list[str]:
        d = self._p(rel_dir)
        out = {p.name for p in d.glob(f"*{suffix}")} if d.exists() else set()
        out |= {r.rsplit("/", 1)[1] for r in self._w if r.startswith(rel_dir + "/") and r.endswith(suffix)}
        out -= {r.rsplit("/", 1)[1] for r in self._del if r.startswith(rel_dir + "/")}
        return sorted(out)

    def flush(self) -> int:
        """Write every buffered change that differs from disk (temp file + os.replace). Returns files changed."""
        n = 0
        for rel, text in self._w.items():
            p = self._p(rel)
            if p.exists() and p.read_text(encoding="utf-8") == text:
                continue
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_name(p.name + ".tmp")
            tmp.write_text(text, encoding="utf-8", newline="\n")
            os.replace(tmp, p)
            n += 1
        for rel in self._del:
            p = self._p(rel)
            if p.exists():
                p.unlink()
                n += 1
        self._w.clear()
        self._del.clear()
        return n


# --------------------------------------------------------------------------- publish
_TRACKED = ("kind", "title_en", "notice_no", "status", "total_vacancies", "fee", "age", "posts", "links",
            "qualification_tags", "summary_en", "state", "dept")


def changed_fields(old: dict, new: dict) -> list[str]:
    out = [k for k in _TRACKED if old.get(k) != new.get(k)]
    od, nd = old.get("dates") or {}, new.get("dates") or {}
    out += [f"dates.{k}" for k in sorted(set(od) | set(nd)) if od.get(k) != nd.get(k)]
    return out


def publish_auto(store: Store, rec: dict, confidence: float, now: datetime) -> str:
    """Write data/exams/<id>.json. Returns "new", "updated", "unchanged" or "skipped-manual".
    Same id and same source hash: no write at all. Same id and new hash: update in place, keep first_published,
    set last_updated, append an `updates` entry. Records a human reviewed are never overwritten."""
    rid = rec["id"]
    rel = f"{EXAMS_DIR}/{rid}.json"
    old = store.read_json(rel)
    stamp = iso(now)
    rec = json.loads(json.dumps(rec))
    rec["review"].update({"reviewer": "auto", "status": "auto-published", "reviewed_at": stamp})
    rec["confidence"] = confidence
    rec["last_verified"] = stamp
    if old is not None:
        if (old.get("review") or {}).get("status") != "auto-published":
            return "skipped-manual"
        if old["review"]["source_sha256"] == rec["review"]["source_sha256"]:
            return "unchanged"
        rec["first_published"] = old["first_published"]
        rec["last_updated"] = stamp
        cand = Exam.model_validate(rec).model_dump(mode="json", exclude_none=True)
        rec["updates"] = list(old.get("updates") or []) + [{"at": stamp, "fields": changed_fields(old, cand)}]
    out = Exam.model_validate(rec).model_dump(mode="json", exclude_none=True)
    store.write_json(rel, out)
    return "updated" if old is not None else "new"


# ------------------------------------------------------------------------- index
def load_index(store: Store) -> dict[str, str]:
    return dict((store.read_json(INDEX, {}) or {}).get("pages", {}))


def index_record(index: dict[str, str], rec: dict) -> None:
    for k in ("official_page", "notification_pdf"):
        u = (rec.get("links") or {}).get(k)
        if u:
            index[u] = rec["id"]


def save_index(store: Store, index: dict[str, str]) -> None:
    store.write_json(INDEX, {"pages": dict(sorted(index.items()))})


# --------------------------------------------------------------------- quarantine
def load_quarantine(store: Store) -> dict[str, dict]:
    return {n[:-5]: store.read_json(f"{QUAR_DIR}/{n}") for n in store.names(QUAR_DIR)
            if n not in ("report.json",)}


def quarantine(store: Store, entry: dict, reasons: list[str], sc: float, now: datetime, pcfg: dict,
               existing: dict | None) -> dict:
    """Write data/quarantine/<id>.json. attempts counts runs that saw the same page content."""
    rec = entry["record"]
    page_sha = entry.get("page_sha256", "")
    same = existing is not None and existing.get("page_sha256") == page_sha
    attempts = (existing["attempts"] + 1) if same else 1
    transient = any(r.startswith("url:") for r in reasons)
    q = {
        "id": rec["id"],
        "source": entry["candidate"]["source_id"],
        "url": entry["candidate"]["url"],
        "title": rec["title_en"],
        "kind": rec.get("kind"),
        "score": sc,
        "reasons": reasons,
        "attempts": attempts,
        "first_seen": existing["first_seen"] if existing else iso(now),
        "last_attempt": iso(now),
        "page_sha256": page_sha,
        "transient": transient,
        "abandoned": transient and attempts >= pcfg["quarantine"]["max_attempts"],
        "extractor_version": entry.get("extractor_version", 1),
    }
    store.write_json(f"{QUAR_DIR}/{rec['id']}.json", q)
    return q


def write_report(store: Store) -> None:
    """Rewrite data/quarantine/report.json and report.md from the quarantine entries. Deterministic."""
    items = [store.read_json(f"{QUAR_DIR}/{n}") for n in store.names(QUAR_DIR) if n != "report.json"]
    if not items and store.read_text(f"{QUAR_DIR}/report.json") is None:
        return
    items.sort(key=lambda q: q["id"])
    store.write_json(f"{QUAR_DIR}/report.json", {"count": len(items), "items": items})
    L = ["# Quarantine report", "",
         f"{len(items)} item(s) failed the publish gates and are not on the site. "
         "Items with a transient reason are retried; `abandoned` ones are kept here for review.", ""]
    if items:
        L += ["| id | source | score | attempts | abandoned | reasons | first seen |", "|---|---|---|---|---|---|---|"]
        for q in items:
            why = "; ".join(q["reasons"]).replace("|", "\\|")
            L.append(f"| `{q['id']}` | {q['source']} | {q['score']:.2f} | {q['attempts']} | "
                     f"{'yes' if q['abandoned'] else 'no'} | {why} | {q['first_seen']} |")
        L += ["", "## Links", ""] + [f"- `{q['id']}`: {q['url']}" for q in items]
    store.write_text(f"{QUAR_DIR}/report.md", "\n".join(L) + "\n")
