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

OLIMPO_BASE_URL = (
    "https://us1.offering-api.kambicdn.com/offering/v2018/"
    "nexuspe/listView"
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


def fetch_olimpo_league_raw(
    league_path: str,
    timeout: int = 15,
) -> dict:
    candidates = []
    normalized_path = league_path.strip("/")
    candidates.append(normalized_path)

    if normalized_path.endswith("/all/all"):
        candidates.append(normalized_path.removesuffix("/all"))
    elif normalized_path.endswith("/all"):
        candidates.append(f"{normalized_path}/all")

    last_error: Exception | None = None
    for candidate in candidates:
        url = f"{OLIMPO_BASE_URL}/{candidate}/matches.json"
        response = requests.get(
            url,
            params=OLIMPO_PARAMS,
            headers=OLIMPO_HEADERS,
            timeout=timeout,
        )
        try:
            response.raise_for_status()
            return response.json()
        except requests.HTTPError as error:
            last_error = error
            continue

    if last_error is not None:
        raise last_error

    raise RuntimeError("No se pudo resolver la ruta de la liga.")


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


def _has_pa_from_offer(offer: dict) -> tuple[bool, str]:
    tags = offer.get("tags", [])
    if not isinstance(tags, list):
        tags = []

    normalized_tags = [str(tag) for tag in tags]
    offer_status = str(offer.get("cashOutStatus") or "").upper()
    outcome_statuses = [
        str(outcome.get("cashOutStatus") or "").upper()
        for outcome in offer.get("outcomes", [])
    ]

    has_pa = offer_status == "ENABLED" or any(
        status == "ENABLED" for status in outcome_statuses
    )
    technical_flags = normalized_tags + [offer_status] + outcome_statuses
    serialized_flags = "|".join(flag for flag in technical_flags if flag)
    return has_pa, serialized_flags


def _matches_league(event: dict, league_contains: str | None) -> bool:
    if not league_contains:
        return True

    league_name = str(event.get("group") or "")
    return league_contains.casefold() in league_name.casefold()


def _is_real_football_event(event: dict) -> bool:
    if event.get("sport") != "FOOTBALL":
        return False

    league_name = str(event.get("group") or "").casefold()
    blocked_terms = ("esports", "cyber", "battle", "arena")
    if any(term in league_name for term in blocked_terms):
        return False

    path_term_keys = [
        str(node.get("termKey") or "").casefold()
        for node in event.get("path", [])
    ]
    if any("esports" in term_key for term_key in path_term_keys):
        return False

    return True


def parse_olimpo_events(
    payload: dict,
    only_pa: bool = False,
    league_contains: str | None = None,
    include_live: bool = True,
) -> list[MatchOdds]:
    scraped_at = utc_now_iso()
    records: list[MatchOdds] = []

    items = list(payload.get("events", []))
    if include_live:
        items.extend(payload.get("liveEvents", []))

    for item in items:
        event = item.get("event", {})
        if not _is_real_football_event(event):
            continue

        main_offer = _find_main_1x2_offer(item)
        outcomes = main_offer.get("outcomes", [])
        odd_home, odd_draw, odd_away = _extract_three_way_odds(outcomes)
        has_pa, offer_tags = _has_pa_from_offer(main_offer)

        if not event.get("homeName") or not event.get("awayName"):
            continue
        if not _matches_league(event, league_contains):
            continue
        if sum(value is not None for value in (odd_home, odd_draw, odd_away)) < 2:
            continue
        if only_pa and not has_pa:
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
                has_pa=has_pa,
                offer_tags=offer_tags,
                scraped_at=scraped_at,
            )
        )

    return records


def get_scheduled_pa_matches(league_contains: str | None = None) -> list[MatchOdds]:
    payload = fetch_olimpo_raw()
    return parse_olimpo_events(
        payload,
        only_pa=True,
        league_contains=league_contains,
        include_live=False,
    )


def get_football_leagues_with_pa(
    payload: dict,
    include_live: bool = True,
) -> list[dict[str, int | str]]:
    counts: dict[str, int] = {}
    records = parse_olimpo_events(
        payload,
        only_pa=True,
        include_live=include_live,
    )

    for record in records:
        if not record.league:
            continue
        counts[record.league] = counts.get(record.league, 0) + 1

    return [
        {"league": league, "matches": counts[league]}
        for league in sorted(counts)
    ]


def get_football_leagues_with_pa_matches(
    payload: dict,
    include_live: bool = False,
) -> list[dict[str, object]]:
    grouped: dict[str, list[MatchOdds]] = {}
    records = parse_olimpo_events(
        payload,
        only_pa=True,
        include_live=include_live,
    )

    for record in records:
        if not record.league:
            continue
        grouped.setdefault(record.league, []).append(record)

    result: list[dict[str, object]] = []
    for league in sorted(grouped):
        matches = sorted(
            grouped[league],
            key=lambda record: (
                str(record.start_at or ""),
                str(record.home or ""),
                str(record.away or ""),
            ),
        )
        result.append(
            {
                "league": league,
                "matches_count": len(matches),
                "matches": matches,
            }
        )

    return result


DEFAULT_TARGET_LEAGUES = [
    {"label": "Champions League", "path": "football/champions_league/all/all"},
    {"label": "Europa League", "path": "football/europa_league/all/all"},
    {"label": "Copa Libertadores", "path": "football/copa_libertadores/all/all"},
    {"label": "Copa Sudamericana", "path": "football/copa_sudamericana/all/all"},
    {"label": "Peru / Liga 1", "path": "football/peru/liga_1/all"},
    {"label": "Inglaterra / Premier League", "path": "football/england/premier_league/all"},
    {"label": "Inglaterra / FA Cup", "path": "football/england/fa_cup/all"},
    {"label": "Espana / La Liga", "path": "football/spain/la_liga/all"},
    {"label": "Espana / Copa del Rey", "path": "football/spain/copa_del_rey/all"},
    {"label": "Italia / Serie A", "path": "football/italy/serie_a/all"},
    {"label": "Alemania / Bundesliga", "path": "football/germany/bundesliga/all"},
    {"label": "Alemania / 2. Bundesliga", "path": "football/germany/2__bundesliga/all"},
    {"label": "Alemania / 3. Liga", "path": "football/germany/3__liga/all"},
    {"label": "Francia / Ligue 1", "path": "football/france/ligue_1/all"},
    {"label": "Francia / Copa de Francia", "path": "football/france/coupe_de_france/all"},
    {"label": "Argentina / Liga Profesional Argentina", "path": "football/argentina/liga_profesional_argentina/all"},
    {"label": "Argentina / Copa Argentina", "path": "football/argentina/copa_argentina/all"},
    {"label": "Brasil / Brasileirao Serie A", "path": "football/brazil/brasileirao_serie_a/all"},
    {"label": "Brasil / Copa de Brasil", "path": "football/brazil/copa_de_brasil/all"},
    {"label": "Mexico / Liga MX", "path": "football/mexico/liga_mx/all"},
    {"label": "Mexico / Liga de Expansion MX", "path": "football/mexico/liga_de_expansion_mx/all"},
    {"label": "USA / MLS", "path": "football/usa/mls/all"},
    {"label": "USA / Open Cup EE.UU.", "path": "football/usa/open_cup_ee_uu/all"},
    {"label": "Copa del Mundo 2026", "path": "football/world_cup_2026/all/all"},
]


def get_target_leagues_with_pa_matches(
    include_live: bool = False,
    target_leagues: list[dict[str, str]] | None = None,
) -> list[dict[str, object]]:
    target_leagues = target_leagues or DEFAULT_TARGET_LEAGUES
    grouped: list[dict[str, object]] = []

    for league in target_leagues:
        try:
            payload = fetch_olimpo_league_raw(league["path"])
            matches = parse_olimpo_events(
                payload,
                only_pa=True,
                include_live=include_live,
            )
            unique_matches: dict[int | str | None, MatchOdds] = {}
            for match in matches:
                unique_matches[match.event_id] = match

            sorted_matches = sorted(
                unique_matches.values(),
                key=lambda record: (
                    str(record.start_at or ""),
                    str(record.home or ""),
                    str(record.away or ""),
                ),
            )
            grouped.append(
                {
                    "league": league["label"],
                    "matches_count": len(sorted_matches),
                    "matches": sorted_matches,
                    "path": league["path"],
                }
            )
        except requests.HTTPError as error:
            grouped.append(
                {
                    "league": league["label"],
                    "matches_count": 0,
                    "matches": [],
                    "path": league["path"],
                    "error": str(error),
                }
            )

    return grouped


def build_olimpo_dataframe(records: list[MatchOdds]) -> pd.DataFrame:
    rows = [record.to_dict() for record in records]
    dataframe = pd.DataFrame(rows, columns=STANDARD_COLUMNS)

    if dataframe.empty:
        return dataframe

    dataframe = dataframe.drop_duplicates(
        subset=["bookmaker", "event_id"]
    ).reset_index(drop=True)
    return dataframe
