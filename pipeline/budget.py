"""Per-day LLM call budget. Limits come from config/models.yaml, never hard-coded."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
USAGE = ROOT / "data" / "budget" / "usage.json"
CONFIG = ROOT / "config" / "models.yaml"


_RUN: dict[str, int] = {}
_LIMITS: dict[str, int] = {}
class BudgetExhausted(Exception):
    """Raised when no LLM calls remain for today (or a 429 was seen)."""


def set_run_limits(limits: dict[str, int] | None) -> None:
    """Per-run call caps (config/publish.yaml). Resets the per-run counters; pass {} to lift the caps."""
    _LIMITS.clear()
    _LIMITS.update(limits or {})
    _RUN.clear()
def run_remaining(model: str) -> int:
    lim = _LIMITS.get(model)
    return 10**9 if lim is None else max(lim - _RUN.get(model, 0), 0)
def load_config() -> dict:
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _load() -> dict:
    if USAGE.exists():
        return json.loads(USAGE.read_text(encoding="utf-8"))
    return {}


def _save(data: dict) -> None:
    USAGE.parent.mkdir(parents=True, exist_ok=True)
    USAGE.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def allowed_calls(model: str, cfg: dict | None = None) -> int:
    cfg = cfg or load_config()
    m = cfg["models"][model]
    return int(m["requests_per_day"] * (1 - cfg.get("safety_margin", 0.10)))


def used_today(model: str) -> int:
    return int(_load().get(_today(), {}).get(model, 0))


def remaining(model: str, cfg: dict | None = None) -> int:
    day = _load().get(_today(), {})
    if day.get(f"{model}:blocked"):
        return 0
    return max(allowed_calls(model, cfg) - int(day.get(model, 0)), 0)


def reserve(model: str, cfg: dict | None = None) -> None:
    """Count one call. Raises BudgetExhausted when the daily allowance is gone."""
    if remaining(model, cfg) <= 0:
        raise BudgetExhausted(f"budget exhausted for {model}")
    if run_remaining(model) <= 0:
        raise BudgetExhausted(f"per-run cap reached for {model}")
    _RUN[model] = _RUN.get(model, 0) + 1
    data = _load()
    day = data.setdefault(_today(), {})
    day[model] = int(day.get(model, 0)) + 1
    _save(data)


def mark_blocked(model: str) -> None:
    """A 429 means stop for the rest of the UTC day."""
    data = _load()
    data.setdefault(_today(), {})[f"{model}:blocked"] = True
    _save(data)
