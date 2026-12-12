"""Coordinated headways on shared corridors: shift whole lines in time, keep every trip.

Idea. Where several lines run along the same street, a passenger travelling along that street can
take whichever bus comes first. If the lines are timed independently, buses often arrive close
together and then leave a long gap. Shifting a line's whole timetable by a few minutes changes
none of its trips, run times or kilometres, but can spread the buses more evenly on the shared
streets.

Decision variables. One integer offset (minutes) per line number (variants and both directions
move together, so the turnaround time at the terminals of that line is unchanged). Offsets are
limited to [-max_shift, +max_shift].

Objective. An evaluation unit is a directed stop-to-stop segment used by at least `min_lines` line
numbers, in one time window where no passenger has to wait longer than `max_gap_min` for the next
bus (a corridor with regular service, where people can be assumed to turn up without a timetable).
For each unit we take the mean wait of a passenger who arrives at a uniformly random time inside
the window and boards the first bus leaving along that segment. The objective is the plain mean
over units. Because a shift moves a line for the whole day, the morning peak, midday and
afternoon peak are evaluated together, so a shift that helps one period at the expense of another
is not chosen.
Assumptions (stated in docs/methodology.md):
- on a shared segment every line is an equally good choice (true for travel along the shared
  part, not for passengers who need a specific branch);
- passengers arrive at random, which is the usual assumption for short headways and an
  approximation for 20-30 minute headways, where people tend to use the timetable;
- every unit counts equally, because there is no demand data.

Search. Coordinate descent: one line at a time, try every allowed offset and keep the best one
that passes the `feasible` check (used for the fleet constraint: the shifted timetable must not
need more buses than the current one). Repeat until no line improves. Several line orders (fixed
seed) are tried and the best result kept.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd

from nyiregy.network import TimeWindow


@dataclass(frozen=True)
class Segment:
    """One evaluation unit: departures along a directed shared segment, judged in `window`.

    `dep_s` holds all departures of the day on that segment (so the first bus after the window
    is known); `line_idx` indexes the offset vector.
    """

    from_place: str
    to_place: str
    window: TimeWindow
    dep_s: np.ndarray
    line_idx: np.ndarray

    def trips_in_window(self, offsets_s: np.ndarray | None = None) -> int:
        d = self.dep_s if offsets_s is None else self.dep_s + offsets_s[self.line_idx]
        return int(((d >= self.window.start) & (d < self.window.end)).sum())


def mean_wait_s(deps: np.ndarray, window: TimeWindow) -> float:
    """Mean wait of a passenger arriving uniformly in `window` and taking the next departure.

    `deps` may contain departures outside the window; the first one after the window end serves
    the last arrivals. Returns NaN if some arrival inside the window has no later departure.
    """
    d = np.sort(np.asarray(deps, dtype=float))
    w0, w1 = float(window.start), float(window.end)
    after = d[d >= w1]
    if len(after) == 0:
        return float("nan")
    inside = d[(d > w0) & (d < w1)]
    starts = np.concatenate([[w0], inside])
    ends = np.concatenate([inside, [w1]])
    nxt = np.concatenate([inside, [after[0]]])
    # Integral of (next - t) dt over [a, b) is ((next - a)^2 - (next - b)^2) / 2.
    total = ((nxt - starts) ** 2 - (nxt - ends) ** 2).sum() / 2
    return float(total / (w1 - w0))


def shared_segments(
    stop_times: pd.DataFrame, trip_line: pd.Series, parent: pd.Series, min_lines: int = 2
) -> pd.DataFrame:
    """Directed stop-place to stop-place hops with their line and departure time.

    Only segments served by at least `min_lines` line numbers are kept. `stop_times` needs
    trip_id, stop_sequence, stop_id, dep_s; `trip_line` maps trip_id to line number; `parent`
    maps stop_id to parent station (missing means the stop is its own place).
    """
    st = stop_times.sort_values(["trip_id", "stop_sequence"]).copy()
    st["place_id"] = st["stop_id"].map(parent).fillna(st["stop_id"])
    st["next_place"] = st.groupby("trip_id")["place_id"].shift(-1)
    hops = st.dropna(subset=["next_place"])
    hops = hops[hops["place_id"] != hops["next_place"]].copy()
    hops["line"] = hops["trip_id"].map(trip_line)
    n_lines = hops.groupby(["place_id", "next_place"])["line"].transform("nunique")
    hops = hops[n_lines >= min_lines]
    return hops[["place_id", "next_place", "trip_id", "line", "dep_s"]].rename(
        columns={"place_id": "from_place", "next_place": "to_place"}
    ).reset_index(drop=True)


def longest_wait_s(deps: np.ndarray, window: TimeWindow) -> float:
    """Longest wait for the next departure of a passenger arriving inside `window`."""
    d = np.sort(np.asarray(deps, dtype=float))
    after = d[d >= window.end]
    if len(after) == 0:
        return float("inf")
    pts = np.concatenate([[window.start], d[(d > window.start) & (d < window.end)], after[:1]])
    return float(np.diff(pts).max())


def build_segments(
    hops: pd.DataFrame,
    lines: list[str],
    windows: tuple[TimeWindow, ...],
    max_gap_min: float = 30,
) -> list[Segment]:
    """One unit per (directed segment, window) where, in the current timetable, nobody arriving
    inside the window waits longer than `max_gap_min` for the next bus on that segment.

    The filter keeps corridors with regular service through the whole window. It leaves out
    segments whose departures cluster around a few moments, such as runs timed to school or shift
    start times, where the random-arrival assumption does not hold.
    """
    index = {line: i for i, line in enumerate(lines)}
    out = []
    for (a, b), grp in hops.groupby(["from_place", "to_place"], sort=True):
        dep = grp["dep_s"].to_numpy(dtype=float)
        idx = grp["line"].map(index).to_numpy(dtype=np.int64)
        for w in windows:
            if longest_wait_s(dep, w) <= max_gap_min * 60:
                out.append(Segment(a, b, w, dep, idx))
    return out


def segment_waits(segments: list[Segment], offsets_s: np.ndarray) -> np.ndarray:
    return np.array([mean_wait_s(s.dep_s + offsets_s[s.line_idx], s.window) for s in segments])


def _objective(waits: np.ndarray) -> float:
    return float(np.nanmean(waits))


@dataclass(frozen=True)
class SearchParams:
    max_shift_min: int = 5
    step_min: int = 1
    restarts: int = 8
    seed: int = 20261215


def optimise_offsets(
    segments: list[Segment],
    n_lines: int,
    params: SearchParams,
    movable: np.ndarray | None = None,
    feasible: Callable[[np.ndarray], bool] | None = None,
) -> tuple[np.ndarray, float]:
    """Return offsets in minutes (one per line) and the objective in seconds.

    `movable` is a boolean mask; lines that are not movable stay at offset 0. `feasible` gets a
    candidate offset vector (minutes) and says whether it may be accepted; the all-zero vector
    (today's timetable) is assumed feasible. Ties keep the current offset, and candidate offsets
    are tried from zero outwards, so a line whose shift does not matter stays where it is.
    """
    movable = np.ones(n_lines, dtype=bool) if movable is None else movable
    candidates = np.arange(-params.max_shift_min, params.max_shift_min + 1, params.step_min)
    candidates = candidates[np.argsort(np.abs(candidates), kind="stable")]
    by_line: list[list[int]] = [[] for _ in range(n_lines)]
    for k, s in enumerate(segments):
        for i in np.unique(s.line_idx):
            by_line[i].append(k)

    rng = np.random.default_rng(params.seed)
    best_off = np.zeros(n_lines)
    best_obj = _objective(segment_waits(segments, best_off * 60))
    order0 = [i for i in range(n_lines) if movable[i] and by_line[i]]
    for r in range(params.restarts):
        order = order0 if r == 0 else list(rng.permutation(order0))
        off = np.zeros(n_lines)
        waits = segment_waits(segments, off * 60)
        improved = True
        while improved:
            improved = False
            for i in order:
                ks = by_line[i]
                sub = [segments[k] for k in ks]
                cur = np.nansum(waits[ks])
                trials = []
                for c in candidates:
                    if c == off[i]:
                        continue
                    trial = off.copy()
                    trial[i] = c
                    w = segment_waits(sub, trial * 60)
                    if np.nansum(w) < cur - 1e-9:
                        trials.append((np.nansum(w), abs(c), c, w))
                for _, _, c, w in sorted(trials, key=lambda t: (t[0], t[1])):
                    trial = off.copy()
                    trial[i] = c
                    if feasible is None or feasible(trial):
                        off = trial
                        waits[ks] = w
                        improved = True
                        break
        obj = _objective(waits)
        if obj < best_obj - 1e-9:
            best_obj, best_off = obj, off.copy()
    return best_off, best_obj


def shift_trips(trips: pd.DataFrame, offsets_min: dict[str, float]) -> pd.DataFrame:
    """Copy of `trips` with start_s/end_s shifted by the offset of each trip's line."""
    out = trips.copy()
    shift = (out["line"].map(offsets_min).fillna(0) * 60).astype(np.int64)
    out["start_s"] = out["start_s"] + shift
    out["end_s"] = out["end_s"] + shift
    return out


def fleet_violation(fleet: dict[str, float], base: dict[str, float]) -> int:
    """How many buses the shifted timetable needs above the baseline (0 = within resources)."""
    return max(0, fleet["lower_bound_vehicles"] - base["lower_bound_vehicles"]) + max(
        0, fleet["chained_peak_vehicles"] - base["chained_peak_vehicles"]
    )


def as_dict(offsets_min: np.ndarray, lines: list[str]) -> dict[str, float]:
    """{line: offset_min} for the lines that move."""
    return {line: float(o) for line, o in zip(lines, offsets_min, strict=True) if o}
