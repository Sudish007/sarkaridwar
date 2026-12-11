"""New-page caps per run, UTC hour and UTC day (config/publish.yaml). Updates in place do not count."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

PATH = "data/budget/published.json"


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class Caps:
    def __init__(self, store, pcfg: dict, now: datetime):
        self.limits = pcfg["caps"]
        self.now = now
        self.stamps: list[str] = list((store.read_json(PATH, None) or {}).get("published", []))
        self.run = 0
        self._changed = False

    def _count(self, prefix: str) -> int:
        return sum(1 for s in self.stamps if s.startswith(prefix))

    def allow(self) -> bool:
        n = _iso(self.now)
        return (self.run < self.limits["per_run"]
                and self._count(n[:13]) < self.limits["per_hour"]
                and self._count(n[:10]) < self.limits["per_day"])

    def record(self) -> None:
        self.stamps.append(_iso(self.now))
        self.run += 1
        self._changed = True

    def flush_to(self, store) -> None:
        if not self._changed:
            return
        cutoff = _iso(self.now - timedelta(days=2))
        store.write_json(PATH, {"published": sorted(s for s in self.stamps if s >= cutoff)}, sort_keys=True)
