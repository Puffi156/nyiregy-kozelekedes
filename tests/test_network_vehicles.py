"""Unit tests on small synthetic timetables (no real data needed)."""

from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd
import pytest

from nyiregy.gtfs import active_services, gtfs_time_to_seconds
from nyiregy.network import TimeWindow, headway_stats, line_family
from nyiregy.vehicles import ChainParams, chain_trips, fleet_estimate, max_concurrent

H = 3600


def test_gtfs_time_past_midnight():
    s = gtfs_time_to_seconds(pd.Series(["05:32:00", "24:10:30"]))
    assert s.tolist() == [5 * H + 32 * 60, 24 * H + 10 * 60 + 30]


def test_active_services_calendar_and_exceptions():
    cal = pd.DataFrame({
        "service_id": ["wk", "sat"], "monday": [1, 0], "tuesday": [1, 0], "wednesday": [1, 0],
        "thursday": [1, 0], "friday": [1, 0], "saturday": [0, 1], "sunday": [0, 0],
        "start_date": ["20261213", "20261213"], "end_date": ["20270312", "20270312"],
    })
    cd = pd.DataFrame({"service_id": ["wk", "extra"], "date": ["20261216", "20261215"],
                       "exception_type": [2, 1]})
    assert active_services(cal, cd, dt.date(2026, 12, 15)) == {"wk", "extra"}
    assert active_services(cal, cd, dt.date(2026, 12, 16)) == set()
    assert active_services(cal, cd, dt.date(2026, 12, 19)) == {"sat"}


def test_line_family():
    assert [line_family(x) for x in ["10", "10A", "10Y", "H30", "900", "4B"]] == [
        "10", "10", "10", "H30", "900", "4"]


def test_headway_even_and_uneven():
    w = TimeWindow.hours("w", 6, 7)
    even = np.array([6 * H + m * 60 for m in (0, 15, 30, 45)])
    r = headway_stats(even, w)
    assert r["trips"] == 4 and r["avg_headway_min"] == 15 and r["gap_cv"] == 0
    uneven = np.array([6 * H + m * 60 for m in (0, 5, 10, 50)])
    r = headway_stats(uneven, w)
    assert r["max_gap_min"] == 40 and r["gap_cv"] > 0.5


def test_max_concurrent_back_to_back_does_not_overlap():
    assert max_concurrent(np.array([0, 10]), np.array([10, 20]))[0] == 1
    assert max_concurrent(np.array([0, 5]), np.array([10, 20]))[0] == 2


def _trips(rows):
    """rows: (start_min, end_min, from_x, to_x); all on y = 0."""
    return pd.DataFrame([
        {"start_s": s * 60, "end_s": e * 60, "first_x": a, "first_y": 0.0,
         "last_x": b, "last_y": 0.0}
        for s, e, a, b in rows
    ])


def test_chaining_respects_layover_and_location():
    # A->B 0-20, B->A 30-50: one bus with 5 min layover, two with 15 min.
    t = _trips([(0, 20, 0, 5000), (30, 50, 5000, 0)])
    assert chain_trips(t, ChainParams(min_layover_min=5))["block"].nunique() == 1
    assert chain_trips(t, ChainParams(min_layover_min=15))["block"].nunique() == 2
    # Second trip starts 3 km away from where the first ended: cannot chain.
    t = _trips([(0, 20, 0, 5000), (30, 50, 2000, 0)])
    assert chain_trips(t, ChainParams(link_radius_m=300))["block"].nunique() == 2


def test_fleet_peak_excludes_long_idle():
    # One bus does a morning and an afternoon trip with a long break; a second bus runs midday.
    t = _trips([(0, 30, 0, 0), (300, 330, 0, 0), (100, 130, 9000, 9000)])
    r = fleet_estimate(t, ChainParams(min_layover_min=5, max_idle_min=60))
    assert r["chained_blocks"] == 2
    assert r["chained_peak_vehicles"] == 1
    assert r["lower_bound_vehicles"] == 1


@pytest.mark.parametrize("layover", [0, 5, 10])
def test_lower_bound_not_above_chained(layover):
    rng = np.random.default_rng(1)
    starts = np.sort(rng.integers(0, 600, 40))
    rows = [(int(s), int(s) + 25, float(rng.integers(0, 2)) * 4000,
             float(rng.integers(0, 2)) * 4000)
            for s in starts]
    r = fleet_estimate(_trips(rows), ChainParams(min_layover_min=layover, max_idle_min=10_000))
    assert r["lower_bound_vehicles"] <= r["chained_peak_vehicles"]
