"""Export the coordinated headway results as a small data file for the static website.

Usage (from the repo root, after scripts/describe_network.py and scripts/coordinate_headways.py):
    uv run python scripts/export_web.py [--date 2026-12-15]

Writes site/data.js (window.DATA = {...}). Every number in it is read from the CSVs in
data/processed/ or recomputed from the GTFS subset; nothing is typed in by hand.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json

import pandas as pd

from nyiregy.coordination import shared_segments
from nyiregy.geometry import segment_coords, shapes_by_id
from nyiregy.gtfs import load_subset
from nyiregy.network import AM_PEAK, MIDDAY, PM_PEAK, _natural_key, day_stop_times, day_trips
from nyiregy.paths import PROCESSED, ROOT

SITE = ROOT / "site"
WINDOWS = {w.name: w for w in (AM_PEAK, MIDDAY, PM_PEAK)}
TAIL_MIN = 45  # departures kept after the window end, so the last wait is visible


def _coords(shapes, row) -> list[list[float]]:
    pts = segment_coords(shapes, row.shape_id, row.dist_from, row.dist_to)
    return [[round(lat, 5), round(lon, 5)] for lat, lon in pts]


def _records(df: pd.DataFrame) -> list[dict]:
    return json.loads(df.to_json(orient="records", force_ascii=False))


def build(day: dt.date) -> dict:
    tag = day.strftime("%Y%m%d")
    g = load_subset()
    trips = day_trips(g, day)
    st = day_stop_times(g, trips)
    parent = g["stops"].set_index("stop_id")["parent_station"]
    hops = shared_segments(st, trips.set_index("trip_id")["line"], parent)

    corridors = pd.read_csv(PROCESSED / f"corridors_{tag}.csv")
    seg = pd.read_csv(PROCESSED / f"coordination_segments_{tag}.csv")
    summary = pd.read_csv(PROCESSED / f"coordination_summary_{tag}.csv")
    offsets = pd.read_csv(PROCESSED / f"coordination_offsets_{tag}.csv", dtype={"line": str})
    fleet = pd.read_csv(PROCESSED / f"coordination_fleet_check_{tag}.csv")
    sens = pd.read_csv(PROCESSED / f"coordination_sensitivity_{tag}.csv")
    off_min = offsets.set_index("line")["offset_min"]

    shapes = shapes_by_id(g["shapes"])
    corridors["key"] = corridors["seg_a"].astype(str) + "|" + corridors["seg_b"].astype(str)
    geo = {r.key: _coords(shapes, r) for r in corridors.itertuples(index=False)}
    network = [{"c": geo[r.key], "t": int(r.trips)} for r in corridors.itertuples(index=False)
               if len(geo[r.key]) >= 2]

    lines = sorted(trips["line"].unique(), key=_natural_key)
    line_idx = {ln: i for i, ln in enumerate(lines)}
    features: dict[str, list[int]] = {}
    units = []
    by_hop = dict(list(hops.groupby(["from_place", "to_place"])))
    for r in seg.itertuples(index=False):
        a, b = sorted([str(r.from_place), str(r.to_place)])
        key = f"{a}|{b}"
        if len(geo.get(key, [])) < 2:
            continue
        w = WINDOWS[r.window]
        h = by_hop[(r.from_place, r.to_place)]
        h = h[(h["dep_s"] >= w.start - 15 * 60) & (h["dep_s"] < w.end + TAIL_MIN * 60)]
        deps = sorted([round(d / 60, 2), line_idx[ln]]
                      for d, ln in zip(h["dep_s"], h["line"], strict=True))
        features.setdefault(key, []).append(len(units))
        units.append({
            "from": r.from_name.removeprefix("Nyíregyháza, "),
            "to": r.to_name.removeprefix("Nyíregyháza, "),
            "w": r.window, "lines": str(r.lines).split(), "n": int(r.trips_in_window),
            "even": r.even_spacing_wait_min, "wb": r.mean_wait_before_min,
            "wa": r.mean_wait_after_min, "gb": r.max_gap_before_min, "ga": r.max_gap_after_min,
            "gain": r.gain_min, "deps": deps,
        })
    keys = list(features)
    for i, k in enumerate(keys):
        for u in features[k]:
            units[u]["f"] = i

    mid = [i for i, u in enumerate(units) if u["w"] == MIDDAY.name]
    example = max(mid, key=lambda i: units[i]["gain"])
    n_all = int(summary.loc[summary["window"] == "all", "segment_windows"].iloc[0])
    if n_all != len(units):
        raise ValueError(f"{n_all - len(units)} segment-windows have no geometry")

    return {
        "meta": {
            "date": day.isoformat(),
            "windows": {k: [w.start / 60, w.end / 60] for k, w in WINDOWS.items()},
            "trips_day": len(trips), "line_numbers": len(lines),
        },
        "summary": _records(summary),
        "fleet": _records(fleet),
        "sensitivity": _records(sens),
        "offsets": _records(offsets[offsets["trips_day"] > 0][
            ["line", "offset_min", "offset_without_fleet_limit_min", "trips_day"]]),
        "lines": lines,
        "offset_by_line": [int(off_min.get(ln, 0)) for ln in lines],
        "network": network,
        "features": [geo[k] for k in keys],
        "units": units,
        "example": example,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="2026-12-15")
    day = dt.date.fromisoformat(ap.parse_args().date)
    data = build(day)
    SITE.mkdir(exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    out = SITE / "data.js"
    out.write_text(f"window.DATA = {text};\n", encoding="utf-8")
    ex = data["units"][data["example"]]
    print(f"wrote {out.relative_to(ROOT)} ({out.stat().st_size / 1e3:.0f} kB): "
          f"{len(data['network'])} network segments, {len(data['features'])} shared features, "
          f"{len(data['units'])} units; example {ex['from']} -> {ex['to']} ({ex['w']}): "
          f"{ex['wb']} -> {ex['wa']} min")


if __name__ == "__main__":
    main()
