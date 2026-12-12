"""Phase 2, step 1: coordinated headways on shared corridors at equal resources.

Every line number keeps all its trips, run times and kilometres; its whole timetable (both
directions, all variants) is moved by a few minutes so that buses of different lines spread out
on the streets they share. See src/nyiregy/coordination.py and docs/methodology.md.

Usage (from the repo root):
    uv run python scripts/coordinate_headways.py [--date 2026-12-15] [--max-shift 5]
        [--max-gap 30] [--fixed 8 12] [--layover 5] [--radius 300]

Writes to data/processed/ (suffix = date):
    coordination_offsets_<date>.csv      proposed shift per line number
    coordination_segments_<date>.csv     mean wait before/after per shared segment and window
    coordination_summary_<date>.csv      per window and overall, plus resource check
    coordination_fleet_check_<date>.csv  fleet estimate before/after over the sensitivity grid
    coordination_sensitivity_<date>.csv  overall result for several shift limits
"""

from __future__ import annotations

import argparse
import datetime as dt

import numpy as np
import pandas as pd

from nyiregy.coordination import (
    SearchParams,
    Segment,
    as_dict,
    build_segments,
    fleet_violation,
    optimise_offsets,
    segment_waits,
    shared_segments,
    shift_trips,
)
from nyiregy.gtfs import load_subset
from nyiregy.network import (
    AM_PEAK,
    MIDDAY,
    PM_PEAK,
    _natural_key,
    day_stop_times,
    day_trips,
    headway_stats,
)
from nyiregy.paths import PROCESSED
from nyiregy.vehicles import (
    LAYOVER_GRID,
    RADIUS_GRID,
    ChainParams,
    add_terminal_xy,
    fleet_estimate,
)

WINDOWS = (AM_PEAK, MIDDAY, PM_PEAK)
SENSITIVITY_SHIFTS = (3, 5, 10)


def chain_grid(max_idle: float) -> list[ChainParams]:
    return [ChainParams(lay, rad, max_idle) for lay in LAYOVER_GRID for rad in RADIUS_GRID]


def run(segments, lines, trips_xy, grid, base_fleets, params, movable):
    """Optimise offsets; a candidate is accepted only if no fleet estimate on the grid exceeds
    the estimate for today's timetable with the same parameters."""

    def feasible(offsets_min: np.ndarray) -> bool:
        shifted = shift_trips(trips_xy, as_dict(offsets_min, lines))
        return all(fleet_violation(fleet_estimate(shifted, p), b) == 0
                   for p, b in zip(grid, base_fleets, strict=True))

    raw, _ = optimise_offsets(segments, len(lines), params, movable)
    off, _ = optimise_offsets(segments, len(lines), params, movable, feasible)
    return raw, off


def window_summary(segments: list[Segment], before: np.ndarray, after: np.ndarray) -> pd.DataFrame:
    rows = []
    ideal = np.array([s.window.minutes * 60 / (2 * s.trips_in_window()) for s in segments])
    names = np.array([s.window.name for s in segments])
    for name in [w.name for w in WINDOWS] + ["all"]:
        m = np.ones(len(segments), bool) if name == "all" else names == name
        b, a, i = before[m], after[m], ideal[m]
        excess_b, excess_a = (b - i).mean(), (a - i).mean()
        rows.append({
            "window": name,
            "segment_windows": int(m.sum()),
            "mean_wait_before_min": round(b.mean() / 60, 2),
            "mean_wait_after_min": round(a.mean() / 60, 2),
            "even_spacing_wait_min": round(i.mean() / 60, 2),
            "excess_wait_before_min": round(excess_b / 60, 2),
            "excess_wait_after_min": round(excess_a / 60, 2),
            "excess_removed_pct": round(100 * (excess_b - excess_a) / excess_b, 1),
            "improved_1min_plus": int((b - a >= 60).sum()),
            "worse_1min_plus": int((a - b >= 60).sum()),
        })
    return pd.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="2026-12-15")
    ap.add_argument("--max-shift", type=int, default=5, help="largest shift per line, minutes")
    ap.add_argument("--max-gap", type=float, default=30,
                    help="segment-window kept if nobody waits longer than this today, minutes")
    ap.add_argument("--restarts", type=int, default=8)
    ap.add_argument("--fixed", nargs="*", default=[], help="line numbers that must not move")
    ap.add_argument("--layover", type=float, default=5.0)
    ap.add_argument("--radius", type=float, default=300.0)
    ap.add_argument("--max-idle", type=float, default=60.0)
    args = ap.parse_args()
    day = dt.date.fromisoformat(args.date)
    tag = day.strftime("%Y%m%d")

    g = load_subset()
    trips = day_trips(g, day)
    st = day_stop_times(g, trips)
    parent = g["stops"].set_index("stop_id")["parent_station"]
    names = g["stops"].set_index("stop_id")["stop_name"]
    hops = shared_segments(st, trips.set_index("trip_id")["line"], parent)
    lines = sorted(trips["line"].unique(), key=_natural_key)
    segments = build_segments(hops, lines, WINDOWS, args.max_gap)
    movable = np.array([line not in set(args.fixed) for line in lines])
    print(f"{day}: {len(trips)} trips, {len(lines)} line numbers, "
          f"{hops.groupby(['from_place', 'to_place']).ngroups} shared directed segments, "
          f"{len(segments)} segment-windows with no wait over {args.max_gap:g} min")

    trips_xy = add_terminal_xy(trips, g["stops"])
    chain = ChainParams(args.layover, args.radius, args.max_idle)
    grid = chain_grid(args.max_idle)
    if chain not in grid:
        grid.append(chain)
    base_fleets = [fleet_estimate(trips_xy, p) for p in grid]
    base_fleet = base_fleets[grid.index(chain)]
    zero = np.zeros(len(lines))
    before = segment_waits(segments, zero)

    # Main run.
    params = SearchParams(max_shift_min=args.max_shift, restarts=args.restarts)
    raw, off = run(segments, lines, trips_xy, grid, base_fleets, params, movable)
    after = segment_waits(segments, off * 60)
    offsets = {line: float(o) for line, o in zip(lines, off, strict=True) if o}
    shifted = shift_trips(trips, offsets)
    fleet = fleet_estimate(shift_trips(trips_xy, offsets), chain)

    # Offsets per line.
    day_trips_n = trips.groupby("line").size()
    pd.DataFrame({
        "line": lines,
        "offset_min": off.astype(int),
        "offset_without_fleet_limit_min": raw.astype(int),
        "fixed": ~movable,
        "trips_day": [int(day_trips_n.get(line, 0)) for line in lines],
        "segment_windows": [sum(i in s.line_idx for s in segments) for i in range(len(lines))],
    }).to_csv(PROCESSED / f"coordination_offsets_{tag}.csv", index=False)

    # Per segment and window.
    rows = []
    for s, b, a in zip(segments, before, after, strict=True):
        hb = headway_stats(s.dep_s, s.window)
        ha = headway_stats(s.dep_s + off[s.line_idx] * 60, s.window)
        in_win = (s.dep_s >= s.window.start) & (s.dep_s < s.window.end)
        used = sorted({lines[i] for i in s.line_idx[in_win]}, key=_natural_key)
        rows.append({
            "from_place": s.from_place, "from_name": names.get(s.from_place),
            "to_place": s.to_place, "to_name": names.get(s.to_place),
            "window": s.window.name, "lines": " ".join(used), "n_lines": len(used),
            "trips_in_window": s.trips_in_window(),
            "even_spacing_wait_min": round(s.window.minutes / (2 * s.trips_in_window()), 2),
            "mean_wait_before_min": round(b / 60, 2), "mean_wait_after_min": round(a / 60, 2),
            "max_gap_before_min": hb["max_gap_min"], "max_gap_after_min": ha["max_gap_min"],
            "gap_cv_before": round(hb["gap_cv"], 2), "gap_cv_after": round(ha["gap_cv"], 2),
        })
    seg_df = pd.DataFrame(rows)
    seg_df["gain_min"] = (seg_df["mean_wait_before_min"] - seg_df["mean_wait_after_min"]).round(2)
    seg_df.sort_values(["window", "gain_min"], ascending=[True, False]).to_csv(
        PROCESSED / f"coordination_segments_{tag}.csv", index=False
    )

    # Summary with resource check.
    summary = window_summary(segments, before, after)
    resources = {
        "vehicle_km_before": round(trips["length_m"].sum() / 1000, 1),
        "vehicle_km_after": round(shifted["length_m"].sum() / 1000, 1),
        "vehicle_hours_before": round((trips["end_s"] - trips["start_s"]).sum() / 3600, 1),
        "vehicle_hours_after": round((shifted["end_s"] - shifted["start_s"]).sum() / 3600, 1),
        "trips_before": len(trips), "trips_after": len(shifted),
        "lower_bound_vehicles_before": base_fleet["lower_bound_vehicles"],
        "lower_bound_vehicles_after": fleet["lower_bound_vehicles"],
        "chained_peak_vehicles_before": base_fleet["chained_peak_vehicles"],
        "chained_peak_vehicles_after": fleet["chained_peak_vehicles"],
        "lines_moved": len(offsets),
        "max_shift_min": args.max_shift, "max_gap_min": args.max_gap,
    }
    for k, v in resources.items():
        summary[k] = v
    summary.to_csv(PROCESSED / f"coordination_summary_{tag}.csv", index=False)

    # Fleet check over the sensitivity grid used in phase 1.
    shifted_xy = shift_trips(trips_xy, offsets)
    fc = []
    for p, b in zip(grid, base_fleets, strict=True):
        a = fleet_estimate(shifted_xy, p)
        fc.append({"min_layover_min": p.min_layover_min, "link_radius_m": p.link_radius_m,
                   "lower_bound_before": b["lower_bound_vehicles"],
                   "lower_bound_after": a["lower_bound_vehicles"],
                   "chained_peak_before": b["chained_peak_vehicles"],
                   "chained_peak_after": a["chained_peak_vehicles"],
                   "excess_vehicles": fleet_violation(a, b),
                   "default": p == chain})
    fc = pd.DataFrame(fc)
    fc.to_csv(PROCESSED / f"coordination_fleet_check_{tag}.csv", index=False)

    # Sensitivity to the shift limit.
    sens = []
    for ms in SENSITIVITY_SHIFTS:
        p = SearchParams(max_shift_min=ms, restarts=args.restarts)
        raw_s, o = (raw, off) if ms == args.max_shift else run(
            segments, lines, trips_xy, grid, base_fleets, p, movable)
        f = fleet_estimate(shift_trips(trips_xy, as_dict(o, lines)), chain)
        row_raw = window_summary(segments, before, segment_waits(segments, raw_s * 60))
        row = window_summary(segments, before, segment_waits(segments, o * 60)).set_index("window")
        sens.append({"max_shift_min": ms, "lines_moved": int((o != 0).sum()),
                     "all_excess_removed_pct_without_fleet_limit":
                         row_raw.set_index("window").loc["all", "excess_removed_pct"],
                     "chained_peak_vehicles": f["chained_peak_vehicles"],
                     "lower_bound_vehicles": f["lower_bound_vehicles"]}
                    | {f"{w}_excess_removed_pct": row.loc[w, "excess_removed_pct"]
                       for w in row.index}
                    | {"all_mean_wait_after_min": row.loc["all", "mean_wait_after_min"]})
    pd.DataFrame(sens).to_csv(PROCESSED / f"coordination_sensitivity_{tag}.csv", index=False)

    with pd.option_context("display.width", 220, "display.max_columns", 30):
        print("\nSummary:")
        print(summary.iloc[:, :10].to_string(index=False))
        print("\nResources:", {k: summary.loc[0, k] for k in resources})
        print("\nOffsets (min):", {k: int(v) for k, v in offsets.items()})
        print("Without fleet limit:", as_dict(raw, lines))
        print("\nFleet check over grid:")
        print(fc.to_string(index=False))
        print("\nSensitivity:")
        print(pd.DataFrame(sens).to_string(index=False))
        print("\nLargest gains:")
        print(seg_df.sort_values("gain_min", ascending=False).head(10)[
            ["window", "from_name", "to_name", "lines", "trips_in_window",
             "mean_wait_before_min", "mean_wait_after_min", "max_gap_before_min",
             "max_gap_after_min"]].to_string(index=False))
        print("\nLargest losses:")
        print(seg_df.sort_values("gain_min").head(5)[
            ["window", "from_name", "to_name", "lines", "mean_wait_before_min",
             "mean_wait_after_min"]].to_string(index=False))


if __name__ == "__main__":
    main()
