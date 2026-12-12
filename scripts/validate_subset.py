"""Check the filtered Nyíregyháza GTFS subset and compare it with the counts recorded in CLAUDE.md.

Usage (from the repo root):
    uv run python scripts/validate_subset.py

Writes data/processed/validation_summary.csv.
"""

from __future__ import annotations

import datetime as dt

import pandas as pd

from nyiregy.gtfs import active_services, load_subset
from nyiregy.paths import PROCESSED

# Counts recorded in CLAUDE.md on 2026-12-12 (first manual check of the feed).
EXPECTED = {
    "route variants (routes.txt rows)": 69,
    "stop IDs used by trips": 502,
    "trips": 4016,
    "trips on weekday 2026-12-15": 1236,
    "trips on Saturday 2026-12-19": 775,
    "trips on Sunday 2026-12-20": 724,
}


def main() -> None:
    g = load_subset()
    trips, st, stops = g["trips"], g["stop_times"], g["stops"]

    def trips_on(day: dt.date) -> int:
        services = active_services(g["calendar"], g["calendar_dates"], day)
        return int(trips["service_id"].isin(services).sum())

    measured = {
        "route variants (routes.txt rows)": len(g["routes"]),
        "stop IDs used by trips": st["stop_id"].nunique(),
        "trips": len(trips),
        "trips on weekday 2026-12-15": trips_on(dt.date(2026, 12, 15)),
        "trips on Saturday 2026-12-19": trips_on(dt.date(2026, 12, 19)),
        "trips on Sunday 2026-12-20": trips_on(dt.date(2026, 12, 20)),
    }
    extra = {
        "distinct route_short_name": g["routes"]["route_short_name"].nunique(),
        "parent stations (location_type 1)": int((stops["location_type"] == 1).sum()),
        "stop_times rows": len(st),
        "trips without shape_id": int(trips["shape_id"].isna().sum()),
        "trips whose shape is missing from shapes": int(
            (~trips["shape_id"].isin(set(g["shapes"]["shape_id"]))).sum()
        ),
        "trips without stop_times": int((~trips["trip_id"].isin(set(st["trip_id"]))).sum()),
        "stop IDs without coordinates": int(
            stops[["stop_lat", "stop_lon"]].isna().any(axis=1).sum()
        ),
        "services in calendar": len(g["calendar"]),
        "calendar_dates rows": len(g["calendar_dates"]),
        "trips with block_id column": int("block_id" in trips.columns),
    }
    rows = [
        {"check": k, "measured": v, "expected": EXPECTED[k], "match": v == EXPECTED[k]}
        for k, v in measured.items()
    ] + [{"check": k, "measured": v, "expected": None, "match": None} for k, v in extra.items()]
    df = pd.DataFrame(rows)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    df.to_csv(PROCESSED / "validation_summary.csv", index=False, encoding="utf-8")
    with pd.option_context("display.width", 120):
        print(df.to_string(index=False))
    if not df["match"].dropna().all():
        print("\nWARNING: some counts differ from CLAUDE.md")


if __name__ == "__main__":
    main()
