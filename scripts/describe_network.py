"""Describe the Nyíregyháza local network on one service day (default: Wednesday 2026-12-15).

Usage (from the repo root):
    uv run python scripts/describe_network.py [--date 2026-12-15] [--layover 5] [--radius 300]

Writes to data/processed/ (suffix = date):
    lines_<date>.csv              per route variant and direction
    line_families_<date>.csv      per line number (variants merged) and direction
    stops_<date>.csv              departures per stop place and hour, with coordinates
    corridors_<date>.csv          trips per stop-to-stop segment (both directions)
    shared_segments_<date>.csv    combined headways on directed segments used by 2+ line numbers
    hourly_profile_<date>.csv     trips starting per hour
    resource_baseline_<date>.csv  vehicle-km, vehicle-hours, fleet estimates (sensitivity grid)
    summary_<date>.csv            key indicators quoted in the phase 1 report
"""

from __future__ import annotations

import argparse
import datetime as dt

import numpy as np
import pandas as pd
from pyproj import Transformer

from nyiregy.gtfs import load_subset
from nyiregy.network import (
    AM_PEAK,
    MIDDAY,
    PM_PEAK,
    corridor_segments,
    day_trips,
    line_table,
    seconds_to_hhmm,
    shared_segment_headways,
    stop_departures,
)
from nyiregy.paths import PROCESSED
from nyiregy.vehicles import ChainParams, add_terminal_xy, fleet_estimate

LAYOVER_GRID = (3.0, 5.0, 8.0, 10.0)
RADIUS_GRID = (100.0, 300.0, 800.0)


def check_distance_units(g: dict[str, pd.DataFrame]) -> pd.Series:
    """Ratio of shape_dist_traveled to the EOV polyline length, per shape (1.0 means metres)."""
    tr = Transformer.from_crs("EPSG:4326", "EPSG:23700", always_xy=True)
    s = g["shapes"].sort_values(["shape_id", "shape_pt_sequence"])
    x, y = tr.transform(s["shape_pt_lon"].to_numpy(float), s["shape_pt_lat"].to_numpy(float))
    s = s.assign(x=x, y=y)
    step = np.hypot(s.groupby("shape_id")["x"].diff(), s.groupby("shape_id")["y"].diff())
    geo = step.groupby(s["shape_id"]).sum()
    feed = s.groupby("shape_id")["shape_dist_traveled"].max()
    return feed / geo


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="2026-12-15")
    ap.add_argument("--layover", type=float, default=5.0, help="minimum layover, minutes")
    ap.add_argument("--radius", type=float, default=300.0, help="terminal link radius, metres")
    ap.add_argument("--max-idle", type=float, default=60.0, help="longer waits count as parked")
    args = ap.parse_args()
    day = dt.date.fromisoformat(args.date)
    tag = day.strftime("%Y%m%d")
    PROCESSED.mkdir(parents=True, exist_ok=True)

    g = load_subset()
    ratio = check_distance_units(g)
    print(f"shape_dist_traveled / EOV length: median {ratio.median():.3f}, "
          f"min {ratio.min():.3f}, max {ratio.max():.3f}")

    trips = day_trips(g, day)
    print(f"{day} ({day:%A}): {len(trips)} trips, {trips['route_short_name'].nunique()} variants, "
          f"{trips['line'].nunique()} line numbers")

    profile = (trips["start_s"] // 3600).value_counts().sort_index().rename("trips_starting")
    profile.index.name = "hour"
    profile.to_csv(PROCESSED / f"hourly_profile_{tag}.csv")

    lines = line_table(trips)
    lines.to_csv(PROCESSED / f"lines_{tag}.csv", index=False)
    families = line_table(trips, by=("line", "direction_id"))
    families.to_csv(PROCESSED / f"line_families_{tag}.csv", index=False)

    stops = stop_departures(g, trips)
    stops.to_csv(PROCESSED / f"stops_{tag}.csv", index=False)

    corridors = corridor_segments(g, trips)
    corridors.to_csv(PROCESSED / f"corridors_{tag}.csv", index=False)
    shared = shared_segment_headways(g, trips)
    shared.to_csv(PROCESSED / f"shared_segments_{tag}.csv", index=False)

    # Resource baseline. Revenue figures only: no deadhead, depot runs or layovers.
    trips_xy = add_terminal_xy(trips, g["stops"])
    base = {
        "date": day.isoformat(),
        "trips": len(trips),
        "vehicle_km_revenue": round(trips["length_m"].sum() / 1000, 1),
        "vehicle_hours_revenue": round(trips["run_time_min"].sum() / 60, 1),
    }
    rows = []
    for lay in LAYOVER_GRID:
        for rad in RADIUS_GRID:
            est = fleet_estimate(trips_xy, ChainParams(lay, rad, args.max_idle))
            rows.append(base | est)
    grid = pd.DataFrame(rows)
    for c in ("lower_bound_time_s", "chained_peak_time_s"):
        grid[c.removesuffix("_s")] = grid[c].map(seconds_to_hhmm)
    grid = grid.drop(columns=["lower_bound_time_s", "chained_peak_time_s"])
    grid["default"] = (grid["min_layover_min"] == args.layover) & (
        grid["link_radius_m"] == args.radius
    )
    grid.to_csv(PROCESSED / f"resource_baseline_{tag}.csv", index=False)

    # Console summary.
    print("\nTrips starting per hour:")
    print(" ".join(f"{h:02d}:{n}" for h, n in profile.items()))
    print(f"\nWindows: {AM_PEAK.name} 06-08, {PM_PEAK.name} 14-16, {MIDDAY.name} 09-12")
    print(f"\nResource baseline (revenue): {base['vehicle_km_revenue']} vehicle-km, "
          f"{base['vehicle_hours_revenue']} vehicle-hours")
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(grid[["min_layover_min", "link_radius_m", "lower_bound_vehicles", "lower_bound_time",
                    "chained_peak_vehicles", "chained_peak_time", "chained_blocks",
                    "in_service_hours"]].to_string(index=False))
    # Key indicators quoted in the phase 1 report.
    main_lines = families[families["midday_trips"] >= 3]
    summary = {
        "trips": len(trips),
        "route_variants": trips["route_short_name"].nunique(),
        "line_numbers": trips["line"].nunique(),
        "line_numbers_without_midday_trip": int(
            trips.groupby("line")["start_s"]
            .apply(lambda s: ((s >= MIDDAY.start) & (s < MIDDAY.end)).sum() == 0).sum()
        ),
        "line_dirs_midday_3plus_trips": len(main_lines),
        "line_dirs_midday_3plus_with_even_gaps": int((main_lines["midday_gap_cv"] == 0).sum()),
        "line_dirs_am_peak_3plus_trips": int(families["am_peak_gap_cv"].notna().sum()),
        "line_dirs_am_peak_gap_cv_ge_0.3": int((families["am_peak_gap_cv"] >= 0.3).sum()),
        "stop_places": len(stops),
        "stop_places_no_departure_10_11": int((stops.get("h10", 0) == 0).sum()),
        "stop_places_max_10_departures_day": int((stops["departures_day"] <= 10).sum()),
        "shared_segments_2plus_lines": len(shared),
        "shared_segments_midday_6plus_trips_max_gap_ge_2x_avg": int(
            ((shared["midday_trips"] >= 6)
             & (shared["midday_max_gap_min"] >= 2 * shared["midday_avg_headway_min"])).sum()
        ),
        "shared_segments_midday_6plus_trips": int((shared["midday_trips"] >= 6).sum()),
    }
    pd.Series(summary, name="value").rename_axis("indicator").to_csv(
        PROCESSED / f"summary_{tag}.csv"
    )
    print("\nSummary:")
    for k, v in summary.items():
        print(f"  {k}: {v}")
    print(f"\nWrote CSVs with suffix {tag} to {PROCESSED}")


if __name__ == "__main__":
    main()
