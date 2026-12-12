"""Render the LinkedIn image and video for the coordinated headway results (Optifind style).

Usage (from the repo root, after scripts/export_web.py):
    uv run python scripts/make_linkedin_media.py [--video] [--fps 30] [--preview-frames PREFIX]

Reads site/data.js (the same data as the website) and writes:
    outputs/linkedin/coordination_post.png   1080 x 1350 still image
    outputs/linkedin/coordination_video.mp4  only with --video: a simple matplotlib version.
                                             The published video is rendered with Remotion
                                             from video/ (see README), which writes the same path.
    site/assets/preview.png                  copy of the still image for the website preview

Design follows optifindlabs.com: deep navy background with a faint grid, green accent, white
display type, small monospace labels. Text is kept to a minimum; the explanation goes in the
post. The map is drawn from the GTFS shapes only (no web map tiles). The mean wait shown in the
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
from matplotlib.patches import Arc, Circle  # noqa: E402

from nyiregy.coordination import mean_wait_s  # noqa: E402
from nyiregy.network import TimeWindow  # noqa: E402
from nyiregy.paths import OUTPUTS, ROOT  # noqa: E402

OUT = OUTPUTS / "linkedin"
W_PX, H_PX, DPI = 1080, 1350, 100

# optifindlabs.com tokens
BG = "#0e1a2e"
NAVY_LINE = "#2c4061"
WHITE = "#ffffff"
MUTED = "#b4bfcc"
SLATE = "#5a6676"
GREEN = "#3dd6a3"
GREEN_MID = "#1d9e75"
WORSE = "#e5735f"
WORSE_SOFT = "#a8584a"
DISPLAY = ["Segoe UI", "DejaVu Sans"]
MONO = ["Cascadia Mono", "Consolas", "DejaVu Sans Mono"]
GAIN_STEPS = [(1, GREEN), (0.25, GREEN_MID), (-0.25, SLATE), (-1, WORSE_SOFT), (-math.inf, WORSE)]

plt.rcParams.update({
    "font.family": DISPLAY,
    "figure.facecolor": BG,
    "axes.facecolor": "none",
    "savefig.facecolor": BG,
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
        self.gain_mid: dict[int, float] = {}
        tmp: dict[int, list[float]] = {}
        for u in d["units"]:
            if u["w"] == "midday":
                tmp.setdefault(u["f"], []).append(u["gain"])
        self.gain_mid = {f: float(np.mean(v)) for f, v in tmp.items()}
        pts = np.vstack(self.feat)
        self.bounds = (pts[:, 0].min(), pts[:, 0].max(), pts[:, 1].min(), pts[:, 1].max())
        a = self.all
        self.extra_buses = (
            max(0, a["chained_peak_vehicles_after"] - a["chained_peak_vehicles_before"])
            + max(0, a["lower_bound_vehicles_after"] - a["lower_bound_vehicles_before"]))
        w0, w1 = d["meta"]["windows"][self.unit["w"]]
        self.w0, self.w1 = w0, w1
        self.win = TimeWindow("w", int(w0 * 60), int(w1 * 60))

    # ---------- chrome ----------
    def background(self, fig):
        step = 1 / 20
        for i in range(1, 20):
            fig.lines.append(plt.Line2D([i * step] * 2, [0, 1], transform=fig.transFigure,
                                        color=MUTED, alpha=0.06, lw=1))
        for j in range(1, 25):
            y = j * step * W_PX / H_PX
            fig.lines.append(plt.Line2D([0, 1], [y, y], transform=fig.transFigure, color=MUTED,
                                        alpha=0.06, lw=1))

    def label(self, fig, x, y, text, color=MUTED, size=14, alpha=1.0, ha="left"):
        fig.text(x, y, text.upper(), fontfamily=MONO, fontsize=size, color=color, alpha=alpha,
                 ha=ha, va="center")

    def wordmark(self, fig, x, y, size=30, alpha=1.0, ha="right"):
        t = fig.text(x, y, "optifind", fontsize=size, fontweight="semibold", color=WHITE,
                     ha=ha, va="center", alpha=alpha)
        fig.canvas.draw_idle()
        r = fig.canvas.get_renderer()
        bb = t.get_window_extent(renderer=r).transformed(fig.transFigure.inverted())
        # small arc with two dots above the word, after the logo on optifindlabs.com
        cx, cy = bb.x0 + bb.width * 0.42, bb.y1 + 0.004
        w = bb.width * 0.16
        h = w * W_PX / H_PX
        fig.patches.append(Arc((cx, cy), w, h * 1.3, theta1=20, theta2=160, color=GREEN,
                               lw=2.2 * size / 30, transform=fig.transFigure, alpha=alpha))
        for ang in (20, 160):
            px = cx + w / 2 * math.cos(math.radians(ang))
            py = cy + h * 1.3 / 2 * math.sin(math.radians(ang))
            fig.patches.append(Circle((px, py), 0.0045 * size / 30, color=GREEN,
                                      transform=fig.transFigure, alpha=alpha))

    def source(self, fig, alpha=1.0):
        self.label(fig, 0.06, 0.035, f"Forrás: KTI GTFS (CC0), hétköznap "
                   f"{self.d['meta']['date'].replace('-', '.')}", size=11, alpha=alpha)

    # ---------- map ----------
    def map_axes(self, fig, rect, net_progress=1.0, shared_progress=1.0, mode="plain",
                 alpha=1.0):
        ax = fig.add_axes(rect)
        ax.set_axis_off()
        tmax = max(self.net_w)
        n_net = int(round(len(self.net) * net_progress))
        if n_net:
            ax.add_collection(LineCollection(
                self.net[:n_net], colors=NAVY_LINE, alpha=alpha,
                linewidths=[0.8 + 2.4 * t / tmax for t in self.net_w[:n_net]]))
        if shared_progress > 0:
            if mode == "gain":
                keys = sorted(self.gain_mid, key=lambda f: abs(self.gain_mid[f]))
                keys = keys[: int(round(len(keys) * shared_progress))]
                ax.add_collection(LineCollection(
                    [self.feat[f] for f in keys],
                    colors=[gain_colour(self.gain_mid[f]) for f in keys],
                    linewidths=4.5, alpha=alpha, capstyle="round"))
            else:
                n = int(round(len(self.feat) * shared_progress))
                ax.add_collection(LineCollection(self.feat[:n], colors=GREEN, linewidths=3.6,
                                                 alpha=alpha, capstyle="round"))
        x0, x1, y0, y1 = self.bounds
        pad = 0.06 * (x1 - x0)
        ax.set_xlim(x0 - pad, x1 + pad)
        ax.set_ylim(y0 - pad, y1 + pad)
        ax.set_aspect("equal", adjustable="datalim")
        return ax

    def gain_legend(self, fig, x, y, alpha=1.0):
        for i, (lab, c) in enumerate([("kevesebb várakozás", GREEN), ("több", WORSE)]):
            yy = y - i * 0.028
            fig.lines.append(plt.Line2D([x, x + 0.035], [yy, yy], transform=fig.transFigure,
                                        color=c, lw=5, solid_capstyle="round", alpha=alpha))
            self.label(fig, x + 0.048, yy, lab, size=12, alpha=alpha)

    # ---------- timeline ----------
    def after_deps(self, progress):
        offs = self.d["offset_by_line"]
        return np.array([t + offs[li] * progress for t, li in self.unit["deps"]])

    def mean_after(self, progress):
        return mean_wait_s(self.after_deps(progress) * 60, self.win) / 60

    def timeline_axes(self, fig, rect, progress, alpha=1.0, show_after=True):
        w0, w1 = self.w0, self.w1
        before = np.array([t for t, _ in self.unit["deps"]])
        rows = [("ma", before, SLATE, MUTED, 1.0)]
        if show_after:
            rows.append(("eltolva", self.after_deps(progress), GREEN_MID, GREEN, 0.0))
        ax = fig.add_axes(rect)
        ax.set_axis_off()
        ax.set_xlim(w0 - (w1 - w0) * 0.13, w1 + 1)
        ax.set_ylim(-0.22, 1.85)
        hmax = 30.0
        for t in np.arange(w0, w1 + 0.1, 60):
            ax.text(t, -0.17, hhmm(t), ha="center", va="center", fontsize=12, color=SLATE,
                    fontfamily=MONO, alpha=alpha)
        for label, deps, fill, dot, base in rows:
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
            yy = base + np.array(ys) / hmax * 0.72
            ax.fill(xs, yy, color=fill, alpha=0.45 * alpha, lw=0, zorder=1)
            ax.plot(xs, yy, color=dot, lw=1.2, alpha=0.8 * alpha, zorder=2)
            mw = mean_wait_s(deps * 60, self.win) / 60
            ax.plot([w0, w1], [base + mw / hmax * 0.72] * 2, color=WHITE, lw=1.4,
                    ls=(0, (4, 3)), alpha=0.8 * alpha, zorder=3)
            ax.text(w0 - (w1 - w0) * 0.12, base + 0.12, label.upper(), fontsize=13,
                    fontfamily=MONO, color=dot, alpha=alpha, va="center")
            m = (deps >= w0) & (deps <= w1)
            ax.scatter(deps[m], np.full(m.sum(), base), s=70, c=dot, edgecolors=BG,
                       linewidths=2, alpha=alpha, zorder=4)
        return ax

    # ---------- stats ----------
    def stats(self, fig, y, alpha=1.0, size=44):
        a = self.all
        items = [
            (f"{f1(a['excess_removed_pct'])}%", "kevesebb\ntöbbletvárakozás"),
            (f"{self.extra_buses}", "új busz"),
            (f"{thousands(a['vehicle_km_after'])}", "km/nap,\nváltozatlan"),
        ]
        for i, (v, k) in enumerate(items):
            x = 0.06 + i * 0.31
            fig.text(x, y, v, fontsize=size, fontweight="bold", color=GREEN, va="center",
                     alpha=alpha)
            fig.text(x, y - 0.038, k.upper(), fontfamily=MONO, fontsize=12, color=MUTED,
                     va="top", linespacing=1.4, alpha=alpha)

    def headline(self, fig, y, size=54, alpha=1.0):
        fig.text(0.06, y, "Ugyanannyi busz,\negyenletesebb követés.", fontsize=size,
                 fontweight="bold", color=WHITE, va="center", linespacing=1.02, alpha=alpha)

    # ---------- still image ----------
    def still(self, path):
        fig = plt.figure(figsize=(W_PX / DPI, H_PX / DPI), dpi=DPI)
        self.background(fig)
        self.label(fig, 0.06, 0.95, "Nyíregyháza · helyi buszhálózat", color=GREEN)
        self.headline(fig, 0.865)
        self.map_axes(fig, [0.04, 0.42, 0.92, 0.36], mode="gain")
        self.gain_legend(fig, 0.66, 0.445)
        u = self.unit
        self.label(fig, 0.06, 0.385, f"{u['from']} → {u['to']}, {hhmm(self.w0)}-{hhmm(self.w1)}",
                   size=12)
        fig.text(0.94, 0.385, f"{f1(u['wb'])} → {f1(u['wa'])} perc", fontsize=24,
                 fontweight="bold", color=WHITE, ha="right", va="center")
        self.timeline_axes(fig, [0.06, 0.20, 0.88, 0.165], progress=1.0)
        self.stats(fig, 0.15, size=40)
        self.source(fig)
        self.wordmark(fig, 0.94, 0.038, size=26)
        fig.savefig(path, dpi=DPI)
        plt.close(fig)

    # ---------- video ----------
    SCENES = [("title", 3.5), ("network", 5.0), ("timeline", 8.5), ("gain", 4.0), ("end", 5.0)]

    def frame(self, fig, t):
        fig.clf()
        self.background(fig)
        start = 0.0
        name = self.SCENES[-1][0]
        for nm, dur in self.SCENES:
            if t < start + dur:
                name = nm
                break
            start += dur
        s = t - start
        fade = ease(s / 0.6)
        small_head = name != "title"
        if small_head:
            self.label(fig, 0.06, 0.95, "Nyíregyháza · helyi buszhálózat", color=GREEN)
            fig.text(0.06, 0.905, "Ugyanannyi busz, egyenletesebb követés.", fontsize=26,
                     fontweight="bold", color=WHITE, va="center")
        if name == "title":
            self.label(fig, 0.06, 0.66, "Nyíregyháza · helyi buszhálózat", color=GREEN,
                       alpha=fade)
            self.headline(fig, 0.57 + 0.02 * (1 - fade), size=62, alpha=fade)
            self.map_axes(fig, [0.04, 0.06, 0.92, 0.34], shared_progress=0,
                          alpha=0.7 * ease((s - 0.4) / 1.2))
        elif name == "network":
            self.map_axes(fig, [0.04, 0.12, 0.92, 0.72], net_progress=ease(s / 1.6),
                          shared_progress=ease((s - 1.4) / 2.6))
            self.label(fig, 0.06, 0.84, f"{len(self.feat)} közös szakasz", color=GREEN,
                       alpha=ease((s - 1.4) / 0.6), size=16)
        elif name == "timeline":
            u = self.unit
            self.label(fig, 0.06, 0.82, f"{u['from']} → {u['to']}", size=15, alpha=fade)
            self.label(fig, 0.06, 0.79, f"{hhmm(self.w0)}-{hhmm(self.w1)}", size=15, alpha=fade)
            p = ease((s - 2.5) / 3.5)
            self.timeline_axes(fig, [0.06, 0.30, 0.88, 0.42], progress=p, show_after=s > 0.6)
            fig.text(0.06, 0.19, f"{f1(u['wb'])}", fontsize=64, fontweight="bold", color=MUTED,
                     va="center", alpha=fade)
            fig.text(0.30, 0.19, "→", fontsize=50, color=SLATE, va="center", alpha=fade)
            fig.text(0.42, 0.19, f"{f1(self.mean_after(p))}", fontsize=64, fontweight="bold",
                     color=GREEN, va="center", alpha=fade)
            self.label(fig, 0.06, 0.12, "átlagos várakozás, perc", size=13, alpha=fade)
        elif name == "gain":
            self.map_axes(fig, [0.04, 0.12, 0.92, 0.72], shared_progress=ease(s / 1.5),
                          mode="gain")
            self.gain_legend(fig, 0.66, 0.15, alpha=ease((s - 1.0) / 0.6))
        else:
            self.stats(fig, 0.62, alpha=fade, size=56)
            self.wordmark(fig, 0.5, 0.30, size=54, ha="center", alpha=ease((s - 1.2) / 0.8))
        self.source(fig)
        if name != "end":
            self.wordmark(fig, 0.94, 0.038, size=26)

    def video(self, path, fps):
        total = sum(d for _, d in self.SCENES)
        fig = plt.figure(figsize=(W_PX / DPI, H_PX / DPI), dpi=DPI)
        writer = FFMpegWriter(fps=fps, codec="libx264", bitrate=6000,
                              extra_args=["-pix_fmt", "yuv420p", "-movflags", "+faststart"])
        with writer.saving(fig, str(path), DPI):
            for i in range(int(total * fps)):
                self.frame(fig, i / fps)
                writer.grab_frame(facecolor=BG)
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
    ap.add_argument("--video", action="store_true",
                    help="also render the simple matplotlib video (overwrites the Remotion one)")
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
        m.frames_png([2.5, 7.5, 10.0, 15.5, 19.0, 25.0], args.preview_frames)
    elif args.video:
        mp4 = OUT / "coordination_video.mp4"
        secs = m.video(mp4, args.fps)
        print(f"wrote {mp4.relative_to(ROOT)} ({secs:.1f} s, {mp4.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
