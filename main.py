from __future__ import annotations

from pathlib import Path

from src.olimpo import (
    build_olimpo_dataframe,
    fetch_olimpo_raw,
    get_target_leagues_with_pa_matches,
    parse_olimpo_events,
    save_raw_payload,
)


RAW_OUTPUT_PATH = Path("data/raw/olimpo/olimpo_matches.json")


def _safe_display(text: str) -> str:
    return text.encode("ascii", errors="backslashreplace").decode("ascii")


def _format_table(dataframe) -> str:
    columns = list(dataframe.columns)
    rows = [[str(value) for value in row] for row in dataframe.astype(str).itertuples(index=False, name=None)]

    widths = []
    for index, column in enumerate(columns):
        max_row_width = max((len(row[index]) for row in rows), default=0)
        widths.append(max(len(column), max_row_width))

    def format_row(values: list[str]) -> str:
        padded = [value.ljust(widths[index]) for index, value in enumerate(values)]
        return "| " + " | ".join(padded) + " |"

    separator = "|-" + "-|-".join("-" * width for width in widths) + "-|"
    lines = [format_row(columns), separator]
    lines.extend(format_row(row) for row in rows)
    return "\n".join(lines)


def scraping_olimpo_dataframe():
    print("--- SCRAPING DATA DE OLIMPO ---")

    try:
        payload = fetch_olimpo_raw()
        save_raw_payload(payload, RAW_OUTPUT_PATH)

        records = parse_olimpo_events(payload)
        dataframe = build_olimpo_dataframe(records)

        if dataframe.empty:
            print("No se encontraron datos validos.")
            return dataframe

        print(f"Shape: {dataframe.shape}")
        print(_safe_display(_format_table(dataframe)))
        return dataframe
    except Exception as error:
        print(f"Error: {error}")
        return None


def scraping_football_leagues_with_pa():
    print("--- LIGAS OBJETIVO CON P.A. Y PARTIDOS ---")

    try:
        leagues = get_target_leagues_with_pa_matches()

        if not leagues:
            print("No se encontraron ligas con P.A.")
            return []

        print(f"Ligas: {len(leagues)}")
        print(_safe_display(_format_leagues_with_matches(leagues)))
        return leagues
    except Exception as error:
        print(f"Error: {error}")
        return None


def _format_leagues_with_matches(leagues: list[dict]) -> str:
    lines: list[str] = []

    for league_info in leagues:
        league = str(league_info["league"])
        matches = league_info["matches"]
        matches_count = league_info["matches_count"]
        error = league_info.get("error")
        header = f"{league} ({matches_count})"
        if error:
            header = f"{header} [ERROR: {error}]"
        lines.append(header)

        for match in matches:
            lines.append(
                f"  - {match.start_at} | {match.home} vs {match.away} | "
                f"1={match.odd_home} X={match.odd_draw} 2={match.odd_away}"
            )

        lines.append("")

    return "\n".join(lines).rstrip()


if __name__ == "__main__":
    scraping_football_leagues_with_pa()
