"""Filter the Nyíregyháza local network (agency hkir_V-17206) out of the national GTFS zip.

Usage (from the repo root):
    uv run python scripts/filter_gtfs.py

Reads data/raw/volanbusz_gtfs_20261212.zip without extracting it and writes one Parquet file per
table to data/interim/gtfs_nyiregyhaza/.
"""

from __future__ import annotations

import time
import zipfile

from nyiregy.gtfs import read_member, read_member_filtered
from nyiregy.paths import AGENCY_ID, GTFS_SUBSET, GTFS_ZIP


def main() -> None:
    GTFS_SUBSET.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    with zipfile.ZipFile(GTFS_ZIP) as zf:
        routes = read_member(zf, "routes")
        routes = routes[routes["agency_id"] == AGENCY_ID].reset_index(drop=True)
        route_ids = set(routes["route_id"])

        trips = read_member(zf, "trips")
        trips = trips[trips["route_id"].isin(route_ids)].reset_index(drop=True)
        trip_ids = set(trips["trip_id"])
        print(f"routes {len(routes)}, trips {len(trips)}")

        stop_times = read_member_filtered(zf, "stop_times", "trip_id", trip_ids)
        print(f"stop_times {len(stop_times)} ({time.perf_counter() - t0:.0f} s)")

        stops_all = read_member(zf, "stops")
        used = set(stop_times["stop_id"])
        stops = stops_all[stops_all["stop_id"].isin(used)]
        parents = set(stops["parent_station"].dropna()) - used
        stops = stops_all[stops_all["stop_id"].isin(used | parents)].reset_index(drop=True)

        service_ids = set(trips["service_id"])
        calendar = read_member(zf, "calendar")
        calendar = calendar[calendar["service_id"].isin(service_ids)].reset_index(drop=True)
        calendar_dates = read_member(zf, "calendar_dates")
        calendar_dates = calendar_dates[calendar_dates["service_id"].isin(service_ids)]
        calendar_dates = calendar_dates.reset_index(drop=True)

        shapes = read_member_filtered(zf, "shapes", "shape_id", set(trips["shape_id"].dropna()))
        print(f"shapes {len(shapes)} points ({time.perf_counter() - t0:.0f} s)")

    tables = {
        "routes": routes, "trips": trips, "stop_times": stop_times, "stops": stops,
        "calendar": calendar, "calendar_dates": calendar_dates, "shapes": shapes,
    }
    for name, df in tables.items():
        df.to_parquet(GTFS_SUBSET / f"{name}.parquet", index=False)
        print(f"saved {name}: {len(df)} rows")


if __name__ == "__main__":
    main()
