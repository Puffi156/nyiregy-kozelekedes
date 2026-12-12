"""Render the LinkedIn image and video for the coordinated headway results.

Usage (from the repo root, after scripts/export_web.py):
    uv run python scripts/make_linkedin_media.py [--no-video] [--fps 30]

Reads site/data.js (the same data as the website) and writes:
    outputs/linkedin/coordination_post.png   1080 x 1350 still image
    outputs/linkedin/coordination_video.mp4  1080 x 1350, about 26 seconds, no sound
    site/assets/preview.png                  copy of the still image for the website preview

The map is drawn from the GTFS shapes only (no web map tiles). The mean wait shown during the
animation is recomputed with nyiregy.coordination.mean_wait_s, the function used in the analysis.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil

import imageio_ffmpeg
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.animation import FFMpegWriter  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

from nyiregy.coordination import mean_wait_s  # noqa: E402
from nyiregy.network import TimeWindow  # noqa: E402
from nyiregy.paths import OUTPUTS, ROOT  # noqa: E402

OUT = OUTPUTS / "linkedin"
W_PX, H_PX, DPI = 1080, 1350, 100

PAGE = "#f9f9f9"
INK = "#191919"
INK2 = "#666666"
GRID = "#e7e7e7"
ACCENT = "#257de0"
NET = "#d6d6d6"
SAW_BEFORE = "#f2c4b0"
SAW_AFTER = "#b6d5f8"
SLOTS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"]
OTHER = "#9c9c9c"
GAIN_STEPS = [(2, "#0f4a96"), (1, "#2370cd"), (0.25, "#6aabf1"), (-0.25, "#8f8f8f"),
              (-1, "#f39a9a"), (-2, "#ec4647"), (-math.inf, "#b42324")]
WIN_HU = {"am_peak": "reggeli csúcs", "midday": "napközben", "pm_peak": "délutáni csúcs"}

plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"],
    "figure.facecolor": PAGE,
    "axes.facecolor": PAGE,
    "savefig.facecolor": PAGE,
    "animation.ffmpeg_path": imageio_ffmpeg.get_ffmpeg_exe(),
})


def load_data() -> dict:
    text = (ROOT / "site" / "data.js").read_text(encoding="utf-8")
    return json.loads(text[text.index("{"): text.rindex("}") + 1])


def f1(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def thousands(x: float) -> str:
    return f"{x:,.0f}".replace(",", " ")


def hhmm(m: float) -> str:
    r = round(m)
    return f"{r // 60:02d}:{r % 60:02d}"


def ease(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return 2 * x * x if x < 0.5 else 1 - (-2 * x + 2) ** 2 / 2


def gain_colour(g: float) -> str:
    return next(c for t, c in GAIN_STEPS if g >= t)


def shift_text(o: int) -> str:
    if o == 0:
        return "nem mozdul"
    return f"{o} perccel később" if o > 0 else f"{-o} perccel korábban"


class Media:
    def __init__(self, d: dict):
        self.d = d
        self.byw = {r["window"]: r for r in d["summary"]}
        self.all = self.byw["all"]
        self.unit = d["units"][d["example"]]
        kx = math.cos(math.radians(47.95))
        self.net = [np.array([[lon * kx, lat] for lat, lon in n["c"]]) for n in d["network"]]
        self.net_w = [n["t"] for n in d["network"]]
        self.feat = [np.array([[lon * kx, lat] for lat, lon in c]) for c in d["features"]]
        self.gain_mid: dict[int, list[float]] = {}
        for u in d["units"]:
            if u["w"] == "midday":
                self.gain_mid.setdefault(u["f"], []).append(u["gain"])
        pts = np.vstack(self.feat)
        self.bounds = (pts[:, 0].min(), pts[:, 0].max(), pts[:, 1].min(), pts[:, 1].max())

    # ---------- building blocks ----------
    def map_axes(self, fig, rect, shared_progress=1.0, mode="plain", alpha=1.0):
        ax = fig.add_axes(rect)
        ax.set_axis_off()
        tmax = max(self.net_w)
        ax.add_collection(LineCollection(self.net, colors=NET, alpha=alpha,
                                         linewidths=[0.6 + 2.2 * t / tmax for t in self.net_w]))
        n = int(round(len(self.feat) * shared_progress))
        if n and mode == "gain":
            keys = sorted(self.gain_mid, key=lambda f: abs(float(np.mean(self.gain_mid[f]))))
            keys = keys[: int(round(len(keys) * shared_progress))]
            ax.add_collection(LineCollection(
                [self.feat[f] for f in keys],
                colors=[gain_colour(float(np.mean(self.gain_mid[f]))) for f in keys],
                linewidths=4.2, alpha=alpha, capstyle="round"))
        elif n:
            ax.add_collection(LineCollection(self.feat[:n], colors=ACCENT, linewidths=3.6,
                                             alpha=alpha, capstyle="round"))
        x0, x1, y0, y1 = self.bounds
        pad = 0.08 * (x1 - x0)
        ax.set_xlim(x0 - pad, x1 + pad)
        ax.set_ylim(y0 - pad, y1 + pad)
        ax.set_aspect("equal", adjustable="datalim")
        return ax

    def timeline_axes(self, fig, rect, progress, alpha=1.0, show_after=True):
        u = self.unit
        w0, w1 = self.d["meta"]["windows"][u["w"]]
        win = TimeWindow("w", int(w0 * 60), int(w1 * 60))
        offs = self.d["offset_by_line"]
        before = np.array([t for t, _ in u["deps"]])
        after = np.array([t + offs[li] * progress for t, li in u["deps"]])
        cols = {ln: (SLOTS[i] if i < len(SLOTS) else OTHER) for i, ln in enumerate(u["lines"])}
        dot_cols = np.array([cols.get(self.d["lines"][li], OTHER) for _, li in u["deps"]])
        rows = [("Ma", before, SAW_BEFORE, 1.0)]
        if show_after:
            rows.append(("Eltolással", after, SAW_AFTER, 0.0))
        ax = fig.add_axes(rect)
        ax.set_axis_off()
        ax.set_xlim(w0 - (w1 - w0) * 0.20, w1 + 2)
        ax.set_ylim(-0.25, 1.9)
        hmax = 30.0
        for t in np.arange(w0, w1 + 0.1, 30):
            ax.plot([t, t], [-0.05, 1.82], color=GRID, lw=1, alpha=alpha, zorder=0)
            ax.text(t, -0.2, hhmm(t), ha="center", va="center", fontsize=13, color=INK2,
                    alpha=alpha)
        for label, deps, fill, base in rows:
            d = np.sort(deps)
            inside = d[(d > w0) & (d < w1)]
            nxt_after = d[d >= w1][0]
            xs, ys, prev = [w0], [0.0], w0
            for i, n in enumerate([*inside, nxt_after]):
                end = inside[i] if i < len(inside) else w1
                xs += [prev, end]
                ys += [n - prev, n - end]
                prev = end
            xs.append(w1)
            ys.append(0.0)
            ax.fill(xs, base + np.array(ys) / hmax * 0.72, color=fill, alpha=alpha, lw=0,
                    zorder=1)
            ax.plot([w0, w1], [base, base], color="#c2c2c2", lw=1, alpha=alpha, zorder=2)
            mw = mean_wait_s(deps * 60, win) / 60
            ax.plot([w0, w1], [base + mw / hmax * 0.72] * 2, color=INK, lw=1.6, ls=(0, (4, 3)),
                    alpha=alpha, zorder=3)
            lx = w0 - (w1 - w0) * 0.19
            ax.text(lx, base + 0.42, label, fontsize=17, fontweight="bold", color=INK,
                    alpha=alpha, va="center")
            ax.text(lx, base + 0.18, f"átlag {f1(mw)} perc", fontsize=15, color=INK,
                    alpha=alpha, va="center")
            m = (deps >= w0) & (deps <= w1)
            ax.scatter(deps[m], np.full(m.sum(), base), s=110, c=list(dot_cols[m]),
                       edgecolors=PAGE, linewidths=2, alpha=alpha, zorder=4)
        return ax

    def legend_lines(self, fig, x, y, alpha=1.0):
        offs = self.d["offset_by_line"]
        for i, ln in enumerate(self.unit["lines"]):
            o = offs[self.d["lines"].index(ln)]
            xi, yi = x + (i % 2) * 0.45, y - (i // 2) * 0.032
            fig.text(xi, yi, "●", color=SLOTS[i] if i < len(SLOTS) else OTHER, fontsize=17,
                     va="center", alpha=alpha)
            fig.text(xi + 0.028, yi, f"{ln}. vonal: {shift_text(o)}", fontsize=15, color=INK2,
                     va="center", alpha=alpha)

    def tiles(self, fig, y, h, alpha=1.0):
        a = self.all
        items = [
            (f"{f1(a['excess_removed_pct'])}%", "kevesebb többletvárakozás\na közös szakaszokon"),
            (f"{f1(self.byw['midday']['excess_removed_pct'])}%",
             "napközben, amikor\na menetrend ütemes"),
            (f"{a['chained_peak_vehicles_before']} → {a['chained_peak_vehicles_after']}",
             f"becsült busz csúcsban,\n{thousands(a['vehicle_km_after'])} km/nap változatlan"),
        ]
        gap, x0 = 0.02, 0.05
        w = (0.90 - gap * (len(items) - 1)) / len(items)
        for i, (v, k) in enumerate(items):
            x = x0 + i * (w + gap)
            fig.patches.append(FancyBboxPatch(
                (x, y), w, h, boxstyle="round,pad=0,rounding_size=0.012",
                transform=fig.transFigure, facecolor="white", edgecolor="#e2e2e2", lw=1.2,
                alpha=alpha))
            fig.text(x + 0.025, y + h * 0.66, v, fontsize=34, fontweight="bold", color=INK,
                     va="center", alpha=alpha)
            fig.text(x + 0.025, y + h * 0.27, k, fontsize=13.5, color=INK2, va="center",
                     linespacing=1.3, alpha=alpha)

    def header(self, fig, alpha=1.0, big=False):
        fig.text(0.05, 0.955, "NYÍREGYHÁZA, HELYI BUSZHÁLÓZAT", fontsize=14, color=ACCENT,
                 fontweight="bold", alpha=alpha)
        if big:
            fig.text(0.05, 0.875, "Ugyanannyi busz,\negyenletesebb követés", fontsize=50,
                     fontweight="bold", color=INK, va="center", linespacing=1.05, alpha=alpha)
        else:
            fig.text(0.05, 0.915, "Ugyanannyi busz, egyenletesebb követés", fontsize=30,
                     fontweight="bold", color=INK, va="center", alpha=alpha)

    def footer(self, fig, alpha=1.0):
        fig.text(0.05, 0.025, "Forrás: KTI nyilvános GTFS menetrend (CC0), hétköznap "
                 f"{self.d['meta']['date'].replace('-', '.')}. Saját számítás.",
                 fontsize=12, color=INK2, alpha=alpha)
        fig.text(0.95, 0.025, "Optifind", fontsize=15, fontweight="bold", color=ACCENT,
                 ha="right", alpha=alpha)

    def example_caption(self, fig, y, alpha=1.0):
        u = self.unit
        w0, w1 = self.d["meta"]["windows"][u["w"]]
        fig.text(0.05, y, f"Példa: {u['from']} → {u['to']}, {WIN_HU[u['w']]} {hhmm(w0)} és "
                 f"{hhmm(w1)} között", fontsize=17, fontweight="bold", color=INK, alpha=alpha)
        fig.text(0.05, y - 0.027, f"{u['n']} busz {len(u['lines'])} vonallal. A fűrészfog "
                 "magassága: mennyit vár, aki abban a percben ér a megállóba.", fontsize=14,
                 color=INK2, alpha=alpha)

    # ---------- still image ----------
    def still(self, path):
        fig = plt.figure(figsize=(W_PX / DPI, H_PX / DPI), dpi=DPI)
        self.header(fig, big=True)
        fig.text(0.05, 0.775, f"Ha a vonalak menetrendjét legfeljebb {self.all['max_shift_min']} "
                 "perccel eltoljuk, a közös szakaszokon\negyenletesebben jönnek a buszok. "
                 "Új busz, extra kilométer és új járat nélkül.", fontsize=17, color=INK,
                 va="center", linespacing=1.35)
        self.map_axes(fig, [0.03, 0.47, 0.60, 0.27], mode="gain")
        fig.text(0.65, 0.715, "Napközben, közös szakaszok", fontsize=15, fontweight="bold",
                 color=INK)
        legend = [("legalább 1 perccel kevesebb várakozás", "#2370cd"),
                  ("kicsit kevesebb", "#6aabf1"), ("nagyjából változatlan", "#8f8f8f"),
                  ("kicsit több", "#f39a9a"), ("legalább 1 perccel több", "#ec4647")]
        for i, (lab, c) in enumerate(legend):
            yy = 0.685 - i * 0.03
            fig.lines.append(plt.Line2D([0.65, 0.685], [yy, yy], transform=fig.transFigure,
                                        color=c, lw=5, solid_capstyle="round"))
            fig.text(0.695, yy, lab, fontsize=13, color=INK2, va="center")
        mid = self.byw["midday"]
        fig.text(0.65, 0.505, f"{mid['improved_1min_plus']} szakaszon legalább 1 perccel\n"
                 f"jobb, {mid['worse_1min_plus']} szakaszon legalább 1 perccel\nrosszabb.",
                 fontsize=13, color=INK2, va="center", linespacing=1.35)
        self.example_caption(fig, 0.445)
        self.timeline_axes(fig, [0.05, 0.225, 0.90, 0.185], progress=1.0)
        self.tiles(fig, 0.065, 0.13)
        self.footer(fig)
        fig.savefig(path, dpi=DPI)
        plt.close(fig)

    # ---------- video ----------
    SCENES = [("title", 4.0), ("network", 5.0), ("timeline", 9.0), ("gain", 4.0), ("tiles", 6.0)]

    def frame(self, fig, t):
        fig.clf()
        start = 0.0
        name, dur = self.SCENES[-1]
        for name, dur in self.SCENES:  # noqa: B007
            if t < start + dur:
                break
            start += dur
        s = t - start
        fade_in = ease(s / 0.6)
        if name == "title":
            self.header(fig, big=True, alpha=fade_in)
            fig.text(0.05, 0.74, "Ahol több vonal halad ugyanazon az utcán,\naz utas azzal megy, "
                     "amelyik előbb jön.\n\nMi történik, ha a vonalak menetrendjét\n"
                     f"legfeljebb {self.all['max_shift_min']} perccel eltoljuk?", fontsize=26,
                     color=INK, va="top", linespacing=1.4, alpha=ease((s - 0.6) / 0.8))
            self.map_axes(fig, [0.05, 0.08, 0.90, 0.34], shared_progress=0, alpha=fade_in)
        elif name == "network":
            self.header(fig)
            fig.text(0.05, 0.86, f"{len(self.feat)} közös utcaszakasz, ahol legalább két vonal "
                     "jár együtt", fontsize=20, color=INK, alpha=fade_in)
            fig.text(0.05, 0.83, "és ma sem kell 30 percnél tovább várni a buszra",
                     fontsize=16, color=INK2, alpha=fade_in)
            self.map_axes(fig, [0.03, 0.10, 0.94, 0.70], shared_progress=ease((s - 0.5) / 3.5))
        elif name == "timeline":
            self.header(fig)
            self.example_caption(fig, 0.855)
            p = ease((s - 3.5) / 3.0)
            self.timeline_axes(fig, [0.05, 0.36, 0.90, 0.44], progress=p, show_after=s > 0.8)
            self.legend_lines(fig, 0.05, 0.30, alpha=ease((s - 3.5) / 0.8))
            msg = ("Ma a buszok sokszor szorosan egymás után jönnek, utánuk hosszú szünet."
                   if s < 3.5 else "Néhány perces eltolás után egyenletesebben jönnek.")
            fig.text(0.05, 0.19, msg, fontsize=20, fontweight="bold", color=INK)
            u = self.unit
            fig.text(0.05, 0.15, f"Átlagos várakozás {f1(u['wb'])} helyett {f1(u['wa'])} perc, "
                     f"leghosszabb szünet {u['gb']:.0f} helyett {u['ga']:.0f} perc.",
                     fontsize=17, color=INK2, alpha=ease((s - 6.5) / 0.8))
        elif name == "gain":
            self.header(fig)
            fig.text(0.05, 0.86, "Az egész hálózaton, napközben", fontsize=20, color=INK)
            fig.text(0.05, 0.83, "kék: kevesebb várakozás, piros: több, szürke: nagyjából "
                     "ugyanannyi", fontsize=16, color=INK2)
            self.map_axes(fig, [0.03, 0.10, 0.94, 0.70], shared_progress=ease(s / 1.5),
                          mode="gain")
        else:
            self.header(fig)
            fig.text(0.05, 0.85, "Ugyanannyi erőforrásból", fontsize=22, color=INK, alpha=fade_in)
            self.tiles(fig, 0.62, 0.17, alpha=fade_in)
            a = self.all
            fig.text(0.05, 0.55, f"Átlagosan {f1(a['mean_wait_before_min'])} helyett "
                     f"{f1(a['mean_wait_after_min'])} perc várakozás a vizsgált szakaszokon.\n"
                     "Szerény, de olcsó első lépés. A nagyobb lehetőség a közös ütem:\n"
                     "ha az egy utcán járó vonalak azonos alapütemre kerülnek.",
                     fontsize=20, color=INK, va="top", linespacing=1.45,
                     alpha=ease((s - 0.8) / 0.8))
            fig.text(0.05, 0.38, "Amit a modell nem lát: vonatcsatlakozás, iskolakezdés, "
                     "műszakok,\nsofőrbeosztás. Minden eltolást ezekhez képest ellenőrizni kell.",
                     fontsize=16, color=INK2, va="top", linespacing=1.4,
                     alpha=ease((s - 1.6) / 0.8))
            fig.text(0.05, 0.22, "Interaktív térkép, módszertan és kód:\na link a bejegyzésben.",
                     fontsize=24, fontweight="bold", color=ACCENT, va="top", linespacing=1.3,
                     alpha=ease((s - 2.4) / 0.8))
        self.footer(fig)

    def video(self, path, fps):
        total = sum(d for _, d in self.SCENES)
        fig = plt.figure(figsize=(W_PX / DPI, H_PX / DPI), dpi=DPI)
        writer = FFMpegWriter(fps=fps, codec="libx264", bitrate=6000,
                              extra_args=["-pix_fmt", "yuv420p", "-movflags", "+faststart"])
        with writer.saving(fig, str(path), DPI):
            for i in range(int(total * fps)):
                self.frame(fig, i / fps)
                writer.grab_frame(facecolor=PAGE)
        plt.close(fig)
        return total

    def frames_png(self, times, prefix):
        fig = plt.figure(figsize=(W_PX / DPI, H_PX / DPI), dpi=DPI)
        for t in times:
            self.frame(fig, t)
            fig.savefig(f"{prefix}_{t:05.1f}.png", dpi=DPI / 2)
        plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-video", action="store_true")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--preview-frames", metavar="PREFIX",
                    help="instead of the video, save a few half-size frames for checking")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    m = Media(load_data())
    png = OUT / "coordination_post.png"
    m.still(png)
    (ROOT / "site" / "assets").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(png, ROOT / "site" / "assets" / "preview.png")
    print(f"wrote {png.relative_to(ROOT)}")
    if args.preview_frames:
        m.frames_png([2.5, 7.0, 10.5, 16.0, 20.0, 25.0], args.preview_frames)
    elif not args.no_video:
        mp4 = OUT / "coordination_video.mp4"
        secs = m.video(mp4, args.fps)
        print(f"wrote {mp4.relative_to(ROOT)} ({secs:.1f} s, {mp4.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
