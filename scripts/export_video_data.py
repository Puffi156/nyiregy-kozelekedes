"""Export the data the Remotion video needs to video/src/data.json.

Usage (from the repo root, after scripts/export_web.py):
    uv run python scripts/export_video_data.py

Reads site/data.js, so the video shows the same numbers as the website. Coordinates are
projected to EOV (EPSG:23700) and scaled to a pixel box, so the map keeps true proportions.
The mean wait during the timeline morph is precomputed here with
nyiregy.coordination.mean_wait_s (the function used in the analysis) at evenly spaced steps,
so the video does not reimplement the formula.
"""

from __future__ import annotations

import json

import numpy as np
from pyproj import Transformer

from nyiregy.coordination import mean_wait_s
from nyiregy.network import TimeWindow
from nyiregy.paths import ROOT

OUT = ROOT / "video" / "src" / "data.json"
MAP_W, MAP_H = 1000.0, 1000.0
MORPH_STEPS = 60


def load_data() -> dict:
    text = (ROOT / "site" / "data.js").read_text(encoding="utf-8")
    return json.loads(text[text.index("{"): text.rindex("}") + 1])


def main() -> None:
    d = load_data()
    tr = Transformer.from_crs(4326, 23700, always_xy=True)

    def proj(coords):
        lon = [c[1] for c in coords]
        lat = [c[0] for c in coords]
        x, y = tr.transform(lon, lat)
        return np.column_stack([x, y])

    net = [proj(n["c"]) for n in d["network"]]
    feat = [proj(c) for c in d["features"]]
    pts = np.vstack(feat)
    x0, y0 = pts.min(axis=0)
    x1, y1 = pts.max(axis=0)
    scale = min(MAP_W / (x1 - x0), MAP_H / (y1 - y0))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2

    def path(a):
        px = MAP_W / 2 + (a[:, 0] - cx) * scale
        py = MAP_H / 2 - (a[:, 1] - cy) * scale
        return "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in zip(px, py, strict=True))

    def length(a):
        return float(np.hypot(*np.diff(a, axis=0).T).sum() * scale)

    centre = np.array([cx, cy])

    def radius(a):
        return round(float(np.linalg.norm(a.mean(axis=0) - centre) * scale), 1)

    network = sorted(
        ({"d": path(a), "t": n["t"], "len": round(length(a), 1), "r": radius(a)}
         for a, n in zip(net, d["network"], strict=True)),
        key=lambda n: n["r"])

    gain_mid: dict[int, list[float]] = {}
    for u in d["units"]:
        if u["w"] == "midday":
            gain_mid.setdefault(u["f"], []).append(u["gain"])
    features = [
        {"d": path(a), "len": round(length(a), 1), "r": radius(a),
         "gain": round(float(np.mean(gain_mid[i])), 2) if i in gain_mid else None}
        for i, a in enumerate(feat)]

    u = d["units"][d["example"]]
    w0, w1 = d["meta"]["windows"][u["w"]]
    win = TimeWindow("w", int(w0 * 60), int(w1 * 60))
    offs = d["offset_by_line"]
    deps = [{"t": t, "shift": offs[li]} for t, li in u["deps"]]
    morph = []
    for k in range(MORPH_STEPS + 1):
        p = k / MORPH_STEPS
        dd = np.array([x["t"] + x["shift"] * p for x in deps]) * 60
        morph.append(round(mean_wait_s(dd, win) / 60, 3))
    ex_mid = feat[u["f"]].mean(axis=0)

    by_w = {r["window"]: r for r in d["summary"]}
    s = by_w["all"]
    extra = (max(0, s["chained_peak_vehicles_after"] - s["chained_peak_vehicles_before"])
             + max(0, s["lower_bound_vehicles_after"] - s["lower_bound_vehicles_before"]))
    out = {
        "map": {"w": MAP_W, "h": MAP_H, "tmax": max(n["t"] for n in d["network"])},
        "network": network,
        "features": features,
        "example": {
            "from": u["from"], "to": u["to"], "lines": u["lines"],
            "w0": w0, "w1": w1, "before": u["wb"], "after": u["wa"],
            "feature": u["f"],
            "x": round(float(MAP_W / 2 + (ex_mid[0] - cx) * scale), 1),
            "y": round(float(MAP_H / 2 - (ex_mid[1] - cy) * scale), 1),
            "deps": deps, "morph": morph,
        },
        "stats": {
            "excess_removed_pct": s["excess_removed_pct"],
            "midday_excess_removed_pct": by_w["midday"]["excess_removed_pct"],
            "extra_buses": extra,
            "vehicle_km": s["vehicle_km_after"],
            "vehicle_km_before": s["vehicle_km_before"],
            "shared_segments": len(features),
            "max_shift_min": s["max_shift_min"],
        },
        "date": d["meta"]["date"],
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1e3:.0f} kB)")


if __name__ == "__main__":
    main()
