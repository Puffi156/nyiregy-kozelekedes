"""Road geometry of stop-to-stop segments, cut from GTFS shapes by shape_dist_traveled."""

from __future__ import annotations

import numpy as np
import pandas as pd


def shapes_by_id(shapes: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Shape points grouped by shape_id and sorted along the shape."""
    return {k: v.sort_values("shape_pt_sequence") for k, v in shapes.groupby("shape_id")}


def _interp(s: pd.DataFrame, d: float):
    dist = s["shape_dist_traveled"].to_numpy()
    if d < dist[0] or d > dist[-1]:
        return None
    return (float(np.interp(d, dist, s["shape_pt_lat"])),
            float(np.interp(d, dist, s["shape_pt_lon"])))


def segment_coords(shapes: dict[str, pd.DataFrame], shape_id: str, d0: float, d1: float) -> list:
    """Shape points between two distances along the shape, as (lat, lon) pairs."""
    s = shapes[shape_id]
    lo, hi = min(d0, d1), max(d0, d1)
    inner = s[(s["shape_dist_traveled"] > lo) & (s["shape_dist_traveled"] < hi)]
    pts = [_interp(s, lo), *zip(inner["shape_pt_lat"], inner["shape_pt_lon"], strict=True),
           _interp(s, hi)]
    return [p for p in pts if p is not None]
