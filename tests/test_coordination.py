"""Unit tests for coordinated headways on synthetic timetables."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from nyiregy.coordination import (
    SearchParams,
    Segment,
    build_segments,
    mean_wait_s,
    optimise_offsets,
    shift_trips,
)
from nyiregy.network import TimeWindow

M = 60
W = TimeWindow("w", 0, 60 * M)


def test_mean_wait_even_headway_is_half_the_headway():
    deps = np.arange(0, 80, 10) * M
    assert mean_wait_s(deps, W) == pytest.approx(5 * M)


def test_mean_wait_bunched_buses_double_the_wait():
    one = np.arange(0, 80, 20) * M
    assert mean_wait_s(np.concatenate([one, one]), W) == pytest.approx(10 * M)
    assert mean_wait_s(np.concatenate([one, one + 10 * M]), W) == pytest.approx(5 * M)


def test_mean_wait_needs_a_departure_after_the_window():
    assert np.isnan(mean_wait_s(np.array([10, 20]) * M, W))


def _two_line_segment() -> Segment:
    one = np.arange(0, 100, 20) * M
    dep = np.concatenate([one, one]).astype(float)
    idx = np.array([0] * len(one) + [1] * len(one))
    return Segment("a", "b", W, dep, idx)


def test_optimiser_spreads_two_bunched_lines():
    seg = _two_line_segment()
    off, obj = optimise_offsets([seg], 2, SearchParams(max_shift_min=10, restarts=2))
    assert abs(off[0] - off[1]) == 10
    assert obj == pytest.approx(5 * M)


def test_optimiser_respects_fixed_lines_and_shift_limit():
    seg = _two_line_segment()
    off, _ = optimise_offsets([seg], 2, SearchParams(max_shift_min=4, restarts=2),
                              movable=np.array([False, True]))
    assert off[0] == 0
    assert abs(off[1]) == 4


def test_shift_trips_moves_start_and_end_by_line_offset():
    trips = pd.DataFrame({"line": ["1", "2"], "start_s": [100, 200], "end_s": [400, 500]})
    out = shift_trips(trips, {"2": -3})
    assert out["start_s"].tolist() == [100, 20]
    assert out["end_s"].tolist() == [400, 320]


def test_optimiser_only_accepts_feasible_offsets():
    seg = _two_line_segment()

    def feasible(offsets):
        return offsets[1] == 0  # pretend that moving line 1 would cost an extra bus

    off, obj = optimise_offsets([seg], 2, SearchParams(max_shift_min=10, restarts=2),
                                feasible=feasible)
    assert off[1] == 0
    assert abs(off[0]) == 10
    assert obj == pytest.approx(5 * M)


def test_build_segments_keeps_only_windows_without_long_gaps():
    hops = pd.DataFrame({
        "from_place": ["a"] * 6, "to_place": ["b"] * 6, "line": ["1", "2", "1", "2", "1", "2"],
        "dep_s": [10 * M, 35 * M, 60 * M, 85 * M, 110 * M, 300 * M],
    })
    early = TimeWindow("x", 0, 100 * M)   # longest wait 25 min
    late = TimeWindow("y", 60 * M, 160 * M)  # after 110 min the next bus is at 300 min
    units = build_segments(hops, ["1", "2"], (early, late), max_gap_min=30)
    assert [u.window.name for u in units] == ["x"]
