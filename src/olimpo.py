from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import requests

from src.models import MatchOdds, STANDARD_COLUMNS, utc_now_iso


OLIMPO_URL = (
    "https://us1.offering-api.kambicdn.com/offering/v2018/"
    "nexuspe/listView/football/all/all/all/matches.json"
)

OLIMPO_PARAMS = {
    "lang": "es_PE",
    "market": "PE",
    "client_id": "200",
    "channel_id": "1",
    "useCombined": "true",
    "useCombinedLive": "true",
}

OLIMPO_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.olimpo.bet/#home",
}


def fetch_olimpo_raw(timeout: int = 15) -> dict:
    response = requests.get(
        OLIMPO_URL,
        params=OLIMPO_PARAMS,
        headers=OLIMPO_HEADERS,
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()


def save_raw_payload(payload: dict, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return destination


def _extract_three_way_odds(
    outcomes: list[dict],
) -> tuple[float | None, float | None, float | None]:
    odd_home = None
    odd_draw = None
    odd_away = None

    for outcome in outcomes:
        outcome_type = outcome.get("type")
        odds_raw = outcome.get("odds")
        if odds_raw is None:
            continue

        odd_value = odds_raw / 1000
        if outcome_type == "OT_ONE":
            odd_home = odd_value
        elif outcome_type == "OT_CROSS":
            odd_draw = odd_value
        elif outcome_type == "OT_TWO":
            odd_away = odd_value

    return odd_home, odd_draw, odd_away


def _find_main_1x2_offer(item: dict) -> dict:
    legacy_offer = item.get("mainBetOffer")
    if isinstance(legacy_offer, dict) and legacy_offer.get("outcomes"):
        return legacy_offer

    for offer in item.get("betOffers", []):
        outcome_types = {outcome.get("type") for outcome in offer.get("outcomes", [])}
        if {"OT_ONE", "OT_CROSS", "OT_TWO"}.issubset(outcome_types):
            return offer

    return {}


def parse_olimpo_events(payload: dict) -> list[MatchOdds]:
    scraped_at = utc_now_iso()
    records: list[MatchOdds] = []

    for item in payload.get("events", []):
        event = item.get("event", {})
        outcomes = _find_main_1x2_offer(item).get("outcomes", [])
        odd_home, odd_draw, odd_away = _extract_three_way_odds(outcomes)

        if not event.get("homeName") or not event.get("awayName"):
            continue
        if sum(value is not None for value in (odd_home, odd_draw, odd_away)) < 2:
            continue

        records.append(
            MatchOdds(
                bookmaker="Olimpo",
                event_id=event.get("id"),
                home=event.get("homeName"),
                away=event.get("awayName"),
                start_at=event.get("start"),
                league=event.get("group"),
                market="1X2",
                odd_home=odd_home,
                odd_draw=odd_draw,
                odd_away=odd_away,
                has_pa=False,
                scraped_at=scraped_at,
            )
        )

    return records


def build_olimpo_dataframe(records: list[MatchOdds]) -> pd.DataFrame:
    rows = [record.to_dict() for record in records]
    dataframe = pd.DataFrame(rows, columns=STANDARD_COLUMNS)

    if dataframe.empty:
        return dataframe

    dataframe = dataframe.drop_duplicates(
        subset=["bookmaker", "event_id"]
    ).reset_index(drop=True)
    return dataframe
