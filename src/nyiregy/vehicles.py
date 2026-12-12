"""Estimate how many buses a timetable needs, without block data.

The GTFS has no block_id, so vehicle duties are unknown. Two estimates are computed:

1. Concurrency lower bound. Each trip occupies a bus from its first departure until its last
   arrival plus the minimum layover. The maximum number of overlapping intervals is a lower bound
   on the fleet: even with free, instant repositioning no fewer buses could run the timetable.

2. Trip chaining. Trips are sorted by start time and each is given to an idle bus that finished
   its previous trip at least `min_layover_min` earlier at a terminal within `link_radius_m`
   (straight line in EOV, EPSG:23700). If no bus qualifies a new one is added. No deadhead runs
   between distant terminals and no depot trips are modelled. A bus that waits longer than
   `max_idle_min` between two trips is counted as parked (not in service) during the wait.
   The peak number of buses in service at the same time is the estimate of peak vehicles.

Both are estimates. Real duties also depend on depot location, driver shifts and deadheading,
which are not in the data. See docs/methodology.md.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from pyproj import Transformer

_TO_EOV = Transformer.from_crs("EPSG:4326", "EPSG:23700", always_xy=True)

# Sensitivity grid for the fleet estimate (minimum layover in minutes, link radius in metres).
LAYOVER_GRID = (3.0, 5.0, 8.0, 10.0)
RADIUS_GRID = (100.0, 300.0, 800.0)


@dataclass(frozen=True)
class ChainParams:
    min_layover_min: float = 5.0
    link_radius_m: float = 300.0
    max_idle_min: float = 60.0


def add_terminal_xy(trips: pd.DataFrame, stops: pd.DataFrame) -> pd.DataFrame:
    """Attach EOV coordinates of each trip's first and last stop."""
    xy = stops.set_index("stop_id")[["stop_lon", "stop_lat"]]
    out = trips.copy()
    for end in ("first", "last"):
        lon = out[f"{end}_stop"].map(xy["stop_lon"]).to_numpy(dtype=float)
        lat = out[f"{end}_stop"].map(xy["stop_lat"]).to_numpy(dtype=float)
        x, y = _TO_EOV.transform(lon, lat)
        out[f"{end}_x"], out[f"{end}_y"] = x, y
    return out


def max_concurrent(starts: np.ndarray, ends: np.ndarray) -> tuple[int, int]:
    """Maximum number of overlapping [start, end) intervals and the time it first occurs."""
    starts = np.asarray(starts, dtype=np.int64)
    ends = np.asarray(ends, dtype=np.int64)
    times = np.concatenate([starts, ends])
    deltas = np.concatenate([np.ones_like(starts), -np.ones_like(ends)])
    # Ends sort before starts at the same second, so back-to-back intervals do not overlap.
    order = np.lexsort((deltas, times))
    running = np.cumsum(deltas[order])
    i = int(np.argmax(running))
    return int(running[i]), int(times[order][i])


def concurrency_lower_bound(trips: pd.DataFrame, min_layover_min: float) -> tuple[int, int]:
    starts = trips["start_s"].to_numpy(dtype=np.int64)
    ends = trips["end_s"].to_numpy(dtype=np.int64) + int(min_layover_min * 60)
    return max_concurrent(starts, ends)


def chain_trips(trips: pd.DataFrame, params: ChainParams) -> pd.DataFrame:
    """Assign trips to buses greedily. Returns a copy of `trips` with a `block` column.

    Needs columns start_s, end_s, first_x, first_y, last_x, last_y (see add_terminal_xy).
    Among qualifying idle buses the nearest one is chosen; ties go to the one that has waited
    longest.
    """
    df = trips.sort_values(["start_s", "end_s"]).reset_index(drop=True)
    layover = params.min_layover_min * 60
    r2 = params.link_radius_m ** 2
    free_at: list[float] = []
    bx: list[float] = []
    by: list[float] = []
    blocks = np.empty(len(df), dtype=np.int64)
    for i, t in enumerate(df[["start_s", "end_s", "first_x", "first_y", "last_x", "last_y"]]
                          .itertuples(index=False)):
        start_s, end_s, fx, fy, lx, ly = t
        j = -1
        if free_at:
            fa, ax, ay = np.array(free_at), np.array(bx), np.array(by)
            d2 = (ax - fx) ** 2 + (ay - fy) ** 2
            ok = (fa + layover <= start_s) & (d2 <= r2)
            if ok.any():
                cand = np.flatnonzero(ok)
                j = int(cand[np.lexsort((fa[cand], d2[cand]))[0]])
        if j < 0:
            j = len(free_at)
            free_at.append(0.0)
            bx.append(0.0)
            by.append(0.0)
        blocks[i] = j
        free_at[j], bx[j], by[j] = end_s, lx, ly
    df["block"] = blocks
    return df


def in_service_intervals(chained: pd.DataFrame, max_idle_min: float) -> pd.DataFrame:
    """Intervals in which a bus is in service: trips plus layovers no longer than max_idle."""
    rows = []
    max_idle = max_idle_min * 60
    for block, grp in chained.sort_values("start_s").groupby("block"):
        cur_start = cur_end = None
        for s, e in zip(grp["start_s"], grp["end_s"], strict=True):
            if cur_start is None:
                cur_start, cur_end = s, e
            elif s - cur_end <= max_idle:
                cur_end = e
            else:
                rows.append((block, cur_start, cur_end))
                cur_start, cur_end = s, e
        rows.append((block, cur_start, cur_end))
    return pd.DataFrame(rows, columns=["block", "start_s", "end_s"])


def fleet_estimate(trips: pd.DataFrame, params: ChainParams) -> dict[str, float]:
    """All fleet figures for one parameter set."""
    chained = chain_trips(trips, params)
    service = in_service_intervals(chained, params.max_idle_min)
    peak, peak_t = max_concurrent(service["start_s"].to_numpy(), service["end_s"].to_numpy())
    lb, lb_t = concurrency_lower_bound(trips, params.min_layover_min)
    return {
        "min_layover_min": params.min_layover_min,
        "link_radius_m": params.link_radius_m,
        "max_idle_min": params.max_idle_min,
        "lower_bound_vehicles": lb,
        "lower_bound_time_s": lb_t,
        "chained_peak_vehicles": peak,
        "chained_peak_time_s": peak_t,
        "chained_blocks": int(chained["block"].nunique()),
        "in_service_hours": round(float((service["end_s"] - service["start_s"]).sum() / 3600), 1),
    }
