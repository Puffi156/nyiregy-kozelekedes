"""Build the first HTML maps of the Nyíregyháza network for one service day.

Usage (from the repo root, after scripts/describe_network.py):
    uv run python scripts/build_maps.py [--date 2026-12-15]

Writes:
    outputs/maps/network_frequency_<date>.html  segments coloured by trips per day (both ways)
    outputs/maps/stops_departures_<date>.html   stop places coloured by departures per hour
"""

from __future__ import annotations

import argparse
import datetime as dt
import html

import branca.colormap as cm
import folium
import numpy as np
import pandas as pd

from nyiregy.gtfs import load_subset
from nyiregy.paths import MAPS, PROCESSED, ROOT

OSM_TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
OSM_ATTR = ('&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> '
            'közreműködők (ODbL)')
GTFS_ATTR = "Menetrend: KTI nyilvános GTFS (CC0)"
CENTRE = (47.955, 21.717)


def base_map() -> folium.Map:
    m = folium.Map(location=CENTRE, zoom_start=12, tiles=None, control_scale=True)
    folium.TileLayer(OSM_TILES, attr=f"{OSM_ATTR} | {GTFS_ATTR}", name="OpenStreetMap",
                     max_zoom=19).add_to(m)
    return m


def add_title(m: folium.Map, title: str, note: str) -> None:
    box = (
        '<div style="position:fixed;top:10px;left:50px;z-index:9999;background:white;'
        'padding:8px 12px;border:1px solid #999;border-radius:4px;font:13px sans-serif;'
        f'max-width:420px"><b>{html.escape(title)}</b><br>{html.escape(note)}</div>'
    )
    m.get_root().html.add_child(folium.Element(box))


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


def network_map(g: dict[str, pd.DataFrame], corridors: pd.DataFrame, day: dt.date) -> folium.Map:
    shapes = {k: v.sort_values("shape_pt_sequence") for k, v in g["shapes"].groupby("shape_id")}
    vmax = float(corridors["trips"].quantile(0.98))
    cmap = cm.linear.YlOrRd_09.scale(0, vmax)
    cmap.caption = f"Járatok száma a szakaszon, {day:%Y-%m-%d} (mindkét irány)"
    m = base_map()
    names = g["stops"].set_index("stop_id")["stop_name"]
    for r in corridors.sort_values("trips").itertuples(index=False):
        coords = segment_coords(shapes, r.shape_id, r.dist_from, r.dist_to)
        if len(coords) < 2:
            continue
        tip = (f"{names.get(r.seg_a, r.seg_a)} / {names.get(r.seg_b, r.seg_b)}: "
               f"{r.trips} járat/nap, vonalak: {r.lines}")
        folium.PolyLine(coords, color=cmap(min(r.trips, vmax)),
                        weight=2 + 6 * min(r.trips, vmax) / vmax, opacity=0.9,
                        tooltip=tip).add_to(m)
    cmap.add_to(m)
    add_title(m, "Nyíregyháza helyi buszhálózat: járatsűrűség szakaszonként",
              f"Egy hétköznap ({day:%Y-%m-%d}) összes járata megálló-megálló szakaszokra bontva, "
              "a két irány összeadva. Forrás: KTI GTFS, saját számítás.")
    return m


def stops_map(stops: pd.DataFrame, day: dt.date) -> folium.Map:
    layers = [("h07", "07:00-08:00 (reggeli csúcsóra)"), ("h10", "10:00-11:00 (napközben)")]
    vmax = float(max(stops[c].max() for c, _ in layers))
    cmap = cm.linear.viridis.scale(0, vmax)
    cmap.caption = "Indulások száma óránként a megállóhelyről (minden irány és vonal)"
    m = base_map()
    hours = [c for c in stops.columns if c.startswith("h") and c[1:].isdigit()]
    for i, (col, label) in enumerate(layers):
        fg = folium.FeatureGroup(name=label, show=(i == 0), overlay=False)
        for r in stops.sort_values(col).itertuples(index=False):
            v = getattr(r, col)
            profile = " ".join(f"{h[1:]}:{getattr(r, h)}" for h in hours if getattr(r, h))
            popup = (f"<b>{html.escape(r.stop_name)}</b><br>{label}: {v} indulás<br>"
                     f"Egész nap: {r.departures_day}<br>Vonalak ({r.n_lines}): "
                     f"{html.escape(str(r.lines))}<br><small>Óránként: {profile}</small>")
            folium.CircleMarker(
                (r.stop_lat, r.stop_lon), radius=3 + 9 * (v / vmax) ** 0.5,
                color="#333" if v else "#c00", weight=1, fill=True,
                fill_color=cmap(v) if v else "#ffffff", fill_opacity=0.9,
                tooltip=f"{r.stop_name}: {v}/óra", popup=folium.Popup(popup, max_width=320),
            ).add_to(fg)
        fg.add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)
    cmap.add_to(m)
    add_title(m, "Nyíregyháza: indulások óránként megállóhelyenként",
              f"Hétköznap ({day:%Y-%m-%d}). Az oldalpár megállói egy megállóhelynek számítanak. "
              "Piros keret: abban az órában nincs indulás. Forrás: KTI GTFS, saját számítás.")
    return m


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="2026-12-15")
    day = dt.date.fromisoformat(ap.parse_args().date)
    tag = day.strftime("%Y%m%d")
    MAPS.mkdir(parents=True, exist_ok=True)
    g = load_subset()
    corridors = pd.read_csv(PROCESSED / f"corridors_{tag}.csv")
    stops = pd.read_csv(PROCESSED / f"stops_{tag}.csv")
    for name, m in (("network_frequency", network_map(g, corridors, day)),
                    ("stops_departures", stops_map(stops, day))):
        path = MAPS / f"{name}_{tag}.html"
        m.save(str(path))
        print(f"saved {path.relative_to(ROOT)} ({path.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
