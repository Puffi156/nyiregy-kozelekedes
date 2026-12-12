"""Describe the timetable of one service day: trips, lines, stops and corridors.

All inputs are the filtered GTFS tables from `nyiregy.gtfs.load_subset`. Times are seconds after
midnight of the service day (GTFS times may exceed 24:00). Distances come from the feed's
`shape_dist_traveled`, which is in metres in this feed (checked against shape lengths in EOV by
scripts/describe_network.py).
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass

import numpy as np
import pandas as pd

from nyiregy.gtfs import active_services, gtfs_time_to_seconds


@dataclass(frozen=True)
class TimeWindow:
    """A half-open time window [start, end) in seconds after midnight."""

    name: str
    start: int
    end: int

    @classmethod
    def hours(cls, name: str, start_h: float, end_h: float) -> TimeWindow:
        return cls(name, int(start_h * 3600), int(end_h * 3600))

    @property
    def minutes(self) -> float:
        return (self.end - self.start) / 60


# Default windows, chosen from the weekday profile of trip starts (printed by
# describe_network.py): the busiest hours are 06-08 and 13-16; 09-12 is the flattest daytime period.
AM_PEAK = TimeWindow.hours("am_peak", 6, 8)
PM_PEAK = TimeWindow.hours("pm_peak", 14, 16)
MIDDAY = TimeWindow.hours("midday", 9, 12)


def line_family(short_name: str) -> str:
    """Group route variants such as 10, 10A, 10J and 10Y under one line number.

    H-prefixed suburban lines (H30, H31, ...) keep their prefix. A trailing letter is treated as a
    variant marker. This is an assumption based on the naming pattern in routes.txt.
    """
    m = re.fullmatch(r"(H?\d+)[A-Z]?", short_name)
    return m.group(1) if m else short_name


def day_stop_times(g: dict[str, pd.DataFrame], trips: pd.DataFrame) -> pd.DataFrame:
    """Stop times of the given trips with arrival/departure in seconds."""
    st = g["stop_times"][g["stop_times"]["trip_id"].isin(set(trips["trip_id"]))].copy()
    st["arr_s"] = gtfs_time_to_seconds(st["arrival_time"])
    st["dep_s"] = gtfs_time_to_seconds(st["departure_time"])
    return st


def day_trips(g: dict[str, pd.DataFrame], day: dt.date) -> pd.DataFrame:
    """One row per trip running on `day`, with start/end time, run time, length and terminals."""
    services = active_services(g["calendar"], g["calendar_dates"], day)
    trips = g["trips"][g["trips"]["service_id"].isin(services)]
    trips = trips.merge(
        g["routes"][["route_id", "route_short_name", "route_long_name"]], on="route_id"
    )
    st = day_stop_times(g, trips).sort_values(["trip_id", "stop_sequence"])
    grp = st.groupby("trip_id")
    summary = pd.DataFrame(
        {
            "start_s": grp["dep_s"].first(),
            "end_s": grp["arr_s"].last(),
            "n_stops": grp.size(),
            "length_m": grp["shape_dist_traveled"].last() - grp["shape_dist_traveled"].first(),
            "first_stop": grp["stop_id"].first(),
            "last_stop": grp["stop_id"].last(),
        }
    )
    out = trips.merge(summary, left_on="trip_id", right_index=True)
    out["run_time_min"] = (out["end_s"] - out["start_s"]) / 60
    out["line"] = out["route_short_name"].map(line_family)
    return out.reset_index(drop=True)


def headway_stats(starts: np.ndarray, window: TimeWindow) -> dict[str, float]:
    """Headway statistics for departures inside `window`.

    - trips: departures in the window;
    - avg_headway_min: window length / trips (the average interval if departures were even);
    - median_gap_min, max_gap_min: gaps between consecutive departures inside the window;
    - gap_cv: coefficient of variation of the gaps (0 = perfectly even). Needs at least 3 trips.
    """
    s = np.sort(starts[(starts >= window.start) & (starts < window.end)])
    n = len(s)
    res = {"trips": n, "avg_headway_min": np.nan, "median_gap_min": np.nan,
           "max_gap_min": np.nan, "gap_cv": np.nan}
    if n == 0:
        return res
    res["avg_headway_min"] = window.minutes / n
    if n >= 2:
        gaps = np.diff(s) / 60
        res["median_gap_min"] = float(np.median(gaps))
        res["max_gap_min"] = float(gaps.max())
        if n >= 3 and gaps.mean() > 0:
            res["gap_cv"] = float(gaps.std() / gaps.mean())
    return res


def line_table(
    trips: pd.DataFrame,
    windows: tuple[TimeWindow, ...] = (AM_PEAK, PM_PEAK, MIDDAY),
    by: tuple[str, ...] = ("route_short_name", "direction_id"),
) -> pd.DataFrame:
    """Per line (and direction) summary: trips, first/last departure, headways, run time, length."""
    rows = []
    for key, grp in trips.groupby(list(by), sort=False):
        key = key if isinstance(key, tuple) else (key,)
        row = dict(zip(by, key, strict=True))
        starts = grp["start_s"].to_numpy()
        row.update(
            {
                "trips": len(grp),
                "first_dep": seconds_to_hhmm(starts.min()),
                "last_dep": seconds_to_hhmm(starts.max()),
                "run_time_median_min": round(float(grp["run_time_min"].median()), 1),
                "run_time_min_min": round(float(grp["run_time_min"].min()), 1),
                "run_time_max_min": round(float(grp["run_time_min"].max()), 1),
                "length_median_km": round(float(grp["length_m"].median()) / 1000, 2),
                "n_shapes": grp["shape_id"].nunique(),
            }
        )
        for w in windows:
            for k, v in headway_stats(starts, w).items():
                row[f"{w.name}_{k}"] = round(v, 2) if isinstance(v, float) else v
        rows.append(row)
    df = pd.DataFrame(rows)
    return df.sort_values(by[0], key=lambda s: s.map(_natural_key)).reset_index(drop=True)


def stop_departures(g: dict[str, pd.DataFrame], trips: pd.DataFrame) -> pd.DataFrame:
    """Departures per stop place (parent station) and hour of the day.

    A departure is a stop_times row where boarding is allowed (pickup_type != 1) and which is not
    the last stop of its trip. Platforms are merged into their parent station, so a stop place
    served on both sides of the road counts both directions.
    """
    st = day_stop_times(g, trips)
    last_seq = st.groupby("trip_id")["stop_sequence"].transform("max")
    st = st[(st["stop_sequence"] < last_seq) & (st["pickup_type"].fillna(0) != 1)].copy()
    stops = g["stops"]
    parent = stops.set_index("stop_id")["parent_station"]
    st["place_id"] = st["stop_id"].map(parent).fillna(st["stop_id"])
    st = st.merge(trips[["trip_id", "route_short_name"]], on="trip_id")
    st["hour"] = st["dep_s"] // 3600
    hourly = st.pivot_table(index="place_id", columns="hour", values="trip_id", aggfunc="count",
                            fill_value=0)
    hourly.columns = [f"h{int(h):02d}" for h in hourly.columns]
    places = stops.set_index("stop_id").loc[hourly.index, ["stop_name", "stop_lat", "stop_lon"]]
    out = places.join(hourly)
    out["departures_day"] = hourly.sum(axis=1)
    by_place = st.groupby("place_id")["route_short_name"]
    out["lines"] = by_place.apply(lambda s: " ".join(sorted(s.unique(), key=_natural_key)))
    out["n_lines"] = by_place.nunique()
    out.index.name = "place_id"
    return out.reset_index()


def corridor_segments(g: dict[str, pd.DataFrame], trips: pd.DataFrame) -> pd.DataFrame:
    """Trips per stop-to-stop segment between stop places, both directions merged.

    Each segment carries the shape and the distance range of one representative trip, so the
    map can draw it along the road geometry.
    """
    st = day_stop_times(g, trips).sort_values(["trip_id", "stop_sequence"])
    parent = g["stops"].set_index("stop_id")["parent_station"]
    st["place_id"] = st["stop_id"].map(parent).fillna(st["stop_id"])
    st["next_place"] = st.groupby("trip_id")["place_id"].shift(-1)
    st["next_dist"] = st.groupby("trip_id")["shape_dist_traveled"].shift(-1)
    seg = st.dropna(subset=["next_place"]).merge(
        trips[["trip_id", "route_short_name", "shape_id"]], on="trip_id"
    )
    seg = seg[seg["place_id"] != seg["next_place"]].copy()
    a, b = seg["place_id"].astype(str), seg["next_place"].astype(str)
    seg["seg_a"] = np.where(a < b, a, b)
    seg["seg_b"] = np.where(a < b, b, a)
    agg = seg.groupby(["seg_a", "seg_b"]).agg(
        trips=("trip_id", "size"),
        n_lines=("route_short_name", "nunique"),
        lines=("route_short_name", lambda s: " ".join(sorted(s.unique(), key=_natural_key))),
        shape_id=("shape_id", "first"),
        dist_from=("shape_dist_traveled", "first"),
        dist_to=("next_dist", "first"),
    )
    return agg.reset_index()


def shared_segment_headways(
    g: dict[str, pd.DataFrame],
    trips: pd.DataFrame,
    windows: tuple[TimeWindow, ...] = (AM_PEAK, MIDDAY),
    min_lines: int = 2,
) -> pd.DataFrame:
    """Combined headways on directed stop-to-stop segments served by at least `min_lines` lines.

    Uses the line number (variants merged), so 10 and 10Y count as one line. The departure time
    is the departure from the first stop of the segment. A high gap_cv on a segment with several
    lines means the lines arrive in bunches rather than spread out: a candidate for coordinated
    headways in phase 2.
    """
    st = day_stop_times(g, trips).sort_values(["trip_id", "stop_sequence"])
    parent = g["stops"].set_index("stop_id")["parent_station"]
    st["place_id"] = st["stop_id"].map(parent).fillna(st["stop_id"])
    st["next_place"] = st.groupby("trip_id")["place_id"].shift(-1)
    seg = st.dropna(subset=["next_place"]).merge(trips[["trip_id", "line"]], on="trip_id")
    seg = seg[seg["place_id"] != seg["next_place"]]
    rows = []
    for (a, b), grp in seg.groupby(["place_id", "next_place"]):
        if grp["line"].nunique() < min_lines:
            continue
        row = {"from_place": a, "to_place": b, "trips_day": len(grp),
               "n_lines": grp["line"].nunique(),
               "lines": " ".join(sorted(grp["line"].unique(), key=_natural_key))}
        for w in windows:
            for k, v in headway_stats(grp["dep_s"].to_numpy(), w).items():
                row[f"{w.name}_{k}"] = round(v, 2) if isinstance(v, float) else v
        rows.append(row)
    out = pd.DataFrame(rows)
    names = g["stops"].set_index("stop_id")["stop_name"]
    out.insert(1, "from_name", out["from_place"].map(names))
    out.insert(3, "to_name", out["to_place"].map(names))
    return out.sort_values("trips_day", ascending=False).reset_index(drop=True)


def seconds_to_hhmm(s: float) -> str:
    s = int(s)
    return f"{s // 3600:02d}:{(s % 3600) // 60:02d}"


def _natural_key(name: str) -> tuple:
    m = re.match(r"(H?)(\d+)(.*)", str(name))
    return (m.group(1), int(m.group(2)), m.group(3)) if m else ("~", 0, str(name))
