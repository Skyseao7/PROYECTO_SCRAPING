from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any


STANDARD_COLUMNS = [
    "bookmaker",
    "event_id",
    "home",
    "away",
    "start_at",
    "league",
    "market",
    "odd_home",
    "odd_draw",
    "odd_away",
    "has_pa",
    "offer_tags",
    "scraped_at",
]


@dataclass(slots=True)
class MatchOdds:
    bookmaker: str
    event_id: int | str | None
    home: str | None
    away: str | None
    start_at: str | None
    league: str | None
    market: str
    odd_home: float | None
    odd_draw: float | None
    odd_away: float | None
    has_pa: bool
    offer_tags: str
    scraped_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()
