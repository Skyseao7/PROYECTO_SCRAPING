from __future__ import annotations

from pathlib import Path

from src.olimpo import (
    build_olimpo_dataframe,
    fetch_olimpo_raw,
    parse_olimpo_events,
    save_raw_payload,
)


RAW_OUTPUT_PATH = Path("data/raw/olimpo/olimpo_matches.json")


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
        print(dataframe.to_string(index=False))
        return dataframe
    except Exception as error:
        print(f"Error: {error}")
        return None


if __name__ == "__main__":
    scraping_olimpo_dataframe()
