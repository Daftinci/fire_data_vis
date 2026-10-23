"""Vertical (1080x1920) Instagram video: FRP hexbin map on top, detections line chart below.

Timeline: one frame per day with a 7-day window until the split date, then a pause where the
line chart "changes its filter" (zoom to the second period, y scale switch, chip text change),
then one frame every 3 hours with a trailing 24-hour window until the end of the data.
"""
import imageio_ffmpeg
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.animation import FFMpegWriter, FuncAnimation
from matplotlib.cm import ScalarMappable
from matplotlib.colors import LogNorm
from matplotlib.ticker import FuncFormatter, LogFormatterMathtext, MaxNLocator

from .config import BG, CHECK_DIR, EXTENT, LAT_MAX, LAT_MIN, LON_MAX, LON_MIN
from .data import daily_counts

plt.rcParams["animation.ffmpeg_path"] = imageio_ffmpeg.get_ffmpeg_exe()

FILTER_FAST = "Filter: rata-rata 7 hari"
FILTER_SLOW = "Filter: 24 jam, per 3 jam"


class StoryVideo:
    def __init__(self, df, land, idn, *, split="2026-07-01", nx=180, vmin=1.0, hold=54):
        """df: detections from data.load_fire_data(); land/idn: polygons from the geo module.

        split: first day of the slow (3-hour) part. nx: hexagons across the map width.
        vmin: lowest color value (MW per day per hexagon). hold: frames of the pause.
        """
        self.nx = nx
        self.ny = int(nx * (LAT_MAX - LAT_MIN) / (LON_MAX - LON_MIN) / np.sqrt(3))
        self.vmin = vmin
        self.hold = hold
        self._build_timeline(df, split)
        self._build_figure(land, idn)
        self._build_camera()
        self.current = {"hb": None, "area": self.area}

    # --- data -----------------------------------------------------------------------------
    def _build_timeline(self, df, split):
        self.t0 = df["datetime"].min().floor("D")
        self.t_split = pd.Timestamp(split, tz="UTC")
        t_last = df["datetime"].max()

        fast_ends = pd.date_range(self.t0 + pd.Timedelta(days=1), self.t_split, freq="D")
        slow_ends = pd.date_range(self.t_split + pd.Timedelta(hours=3), t_last.ceil("3h"), freq="3h")
        self.frames = fast_ends.append(slow_ends)
        self.is_fast = np.r_[np.ones(len(fast_ends), bool), np.zeros(len(slow_ends), bool)]
        self.k_split = len(fast_ends)

        # points sorted by time, so every frame window is a slice
        pts = df.sort_index()
        self.t_ns = pts.index.as_unit("ns").asi8
        self.lon = pts["longitude"].to_numpy()
        self.lat = pts["latitude"].to_numpy()
        self.frp = pts["frp"].to_numpy()

        # line chart: detections per day, 7-day rolling mean first, then trailing 24 h count
        daily = daily_counts(df).set_index("datetime")["Rolling 7D"]
        last24 = df.resample("h").size().rolling(24, min_periods=1).sum()
        self.line_y = np.array([
            daily.asof(end - pd.Timedelta(days=1)) if fast else last24.asof(end - pd.Timedelta(hours=1))
            for end, fast in zip(self.frames, self.is_fast)
        ])

        # video frame v shows data frame seq[v]; the data is frozen during the pause
        self.seq = np.r_[np.arange(self.k_split), np.full(self.hold, self.k_split - 1),
                         np.arange(self.k_split, len(self.frames))]

    def frame_window(self, k):
        """Slice of points in the window ending at frames[k], and the window length in days."""
        end = self.frames[k]
        start = end - pd.Timedelta(days=7 if self.is_fast[k] else 1)
        lo, hi = np.searchsorted(self.t_ns, [start.value, end.value])
        days_eff = (end - max(start, self.t0)) / pd.Timedelta(days=1)
        return slice(lo, hi), days_eff

    # --- figure ---------------------------------------------------------------------------
    def _build_figure(self, land, idn):
        self.fig = plt.figure(figsize=(5.4, 9.6), dpi=200, facecolor=BG)

        # map
        self.ax_map = ax = self.fig.add_axes([0.03, 0.575, 0.94, 0.2313])
        ax.set_facecolor(BG)
        land.plot(ax=ax, facecolor="#2b2b2b", edgecolor="#3a3a3a", lw=0.3, zorder=1)
        idn.plot(ax=ax, facecolor="#b1b1b1", edgecolor="#555555", lw=0.3, zorder=1.5)
        ax.set_xlim(LON_MIN, LON_MAX)
        ax.set_ylim(LAT_MIN, LAT_MAX)
        ax.set_aspect("equal")
        ax.set_axis_off()
        ax.set_autoscale_on(False)

        # fixed color scale for the whole video: first pass over all frames
        self.vmax = 0
        for k in range(len(self.frames)):
            sl, d = self.frame_window(k)
            if sl.stop == sl.start:
                continue
            hb = ax.hexbin(self.lon[sl], self.lat[sl], C=self.frp[sl] / d, reduce_C_function=np.sum,
                           gridsize=(self.nx, self.ny), extent=EXTENT, mincnt=1)
            arr = hb.get_array()
            if arr.size:
                self.vmax = max(self.vmax, arr.max())
            hb.remove()

        norm = LogNorm(vmin=self.vmin, vmax=self.vmax)
        ax_cb = self.fig.add_axes([0.22, 0.545, 0.56, 0.010])
        cbar = self.fig.colorbar(ScalarMappable(norm=norm, cmap="YlOrBr"), cax=ax_cb, orientation="horizontal")
        cbar.set_ticks([10 ** p for p in range(int(np.ceil(np.log10(self.vmin))),
                                               int(np.floor(np.log10(self.vmax))) + 1)])
        cbar.ax.xaxis.set_major_formatter(LogFormatterMathtext())
        cbar.ax.minorticks_off()
        cbar.set_label("Rata-rata FRP per hari per hexagon (MW, log scale)", color="white", fontsize=7)
        cbar.ax.tick_params(colors="white", labelsize=7)
        cbar.outline.set_visible(False)

        # line chart axes
        self.xs = mdates.date2num(self.frames.tz_convert(None).values)
        self.ax_line = ax = self.fig.add_axes([0.13, 0.215, 0.81, 0.245])
        ax.set_facecolor(BG)
        self.x_split = mdates.date2num(self.t_split.tz_localize(None).to_pydatetime())

    def _build_camera(self):
        """Camera of the line chart: whole year first, then (during the pause) zoom to the second
        period. The y scale is static in each part and only switches during the pause."""
        xs, line_y, ax = self.xs, self.line_y, self.ax_line
        n_video = len(self.seq)
        self.p = np.clip((np.arange(n_video) - self.k_split) / self.hold, 0, 1)  # filter switch progress
        ease = self.p * self.p * (3 - 2 * self.p)
        self.view_xl = xs[0] + (self.x_split - 3 - xs[0]) * ease
        self.view_xr = np.full(n_video, xs[-1])
        yt_fast = line_y[self.is_fast].max() * 1.3
        self.view_yt = yt_fast + (line_y.max() * 1.3 - yt_fast) * ease

        # second period highlighted in red; all data drawn in grey, colored once it is played
        ax.axvspan(self.x_split, xs[-1], facecolor="#e53935", alpha=0.22, lw=0, zorder=0.5)
        ax.fill_between(xs, line_y, color="#8a8a8a", alpha=0.25, lw=0, zorder=1.8)

        self.area = ax.fill_between(xs[:2], line_y[:2], alpha=0)
        gradient = (np.linspace(0.25, 1, 256) ** 0.8).reshape(-1, 1)
        self.im = ax.imshow(gradient, cmap="YlOrBr", aspect="auto", origin="lower", vmin=0, vmax=1,
                            extent=[xs[0], xs[-1], 0, self.view_yt[0] / 1.3], zorder=2)
        self.im.set_clip_path(self.area.get_paths()[0], transform=ax.transData)

        ax.set_xlim(self.view_xl[0], self.view_xr[0])
        ax.set_ylim(0, self.view_yt[0])
        ax.yaxis.set_major_locator(MaxNLocator(4))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
        ax.xaxis.set_major_locator(mdates.MonthLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
        ax.tick_params(axis="both", labelcolor="white", labelsize=7, length=0)
        ax.grid(axis="x", alpha=0)
        ax.grid(axis="y", alpha=.3)
        for side in ["top", "right", "left"]:
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_alpha(.8)

        self.vline, = ax.plot([xs[0], xs[0]], [0, line_y[0]], color="white", lw=2, alpha=.6, zorder=4)
        self.dot, = ax.plot([xs[0]], [line_y[0]], "o", color="white", markersize=5, zorder=6)
        self.label = ax.annotate("", xy=(xs[0], line_y[0]), xytext=(8, 22), textcoords="offset points",
                                 color="black", fontsize=7, ha="left", va="top", zorder=5,
                                 bbox=dict(boxstyle="round,pad=0.4", fc="white", alpha=0.6, ec="none"))

        # texts (kept inside Instagram's safe zone: not in the top ~13% or bottom ~18%)
        fig = self.fig
        self.date_text = fig.text(0.5, 0.875, "", color="white", fontsize=24, fontweight="bold",
                                  ha="center", va="top")
        self.mode_text = fig.text(0.5, 0.835, "", color="#bbbbbb", fontsize=8, ha="center", va="top")
        fig.text(0.13, 0.468, "Jumlah deteksi titik api per hari", color="white", fontsize=9,
                 ha="left", va="bottom")
        self.chip = fig.text(0.94, 0.468, FILTER_FAST, color="white", fontsize=6.5, ha="right", va="bottom",
                             bbox=dict(boxstyle="round,pad=0.35", fc="#2b2b2b", ec="#555555", lw=0.8))

    # --- animation ------------------------------------------------------------------------
    def update(self, v):
        k = self.seq[v]  # data frame shown at video frame v (frozen during the pause)
        end = self.frames[k]
        sl, d = self.frame_window(k)
        cur = self.current

        if cur["hb"] is not None:
            cur["hb"].remove()
            cur["hb"] = None
        if sl.stop > sl.start:
            # fresh norm per frame: a shared one keeps every removed hexbin alive (memory leak)
            cur["hb"] = self.ax_map.hexbin(
                self.lon[sl], self.lat[sl], C=self.frp[sl] / d, reduce_C_function=np.sum,
                gridsize=(self.nx, self.ny), extent=EXTENT, mincnt=1,
                cmap="YlOrBr", norm=LogNorm(vmin=self.vmin, vmax=self.vmax), zorder=2,
            )

        n_det = sl.stop - sl.start
        if self.is_fast[k]:
            self.date_text.set_text(f"{end - pd.Timedelta(seconds=1):%d %b %Y}")
            self.mode_text.set_text(f"7 hari terakhir · {n_det:,} deteksi")
        else:
            self.date_text.set_text(f"{end:%d %b %Y · %H:%M} UTC")
            self.mode_text.set_text(f"24 jam terakhir, per 3 jam · {n_det:,} deteksi")

        # line chart: grow the colored area up to frame k and move the camera
        xs, line_y, ax = self.xs, self.line_y, self.ax_line
        xi, yi = xs[k], line_y[k]
        cur["area"].remove()
        cur["area"] = ax.fill_between(xs[:k + 1], line_y[:k + 1], alpha=0)
        self.im.set_extent([xs[0], xs[-1], 0, self.view_yt[v] / 1.3])
        self.im.set_clip_path(cur["area"].get_paths()[0], transform=ax.transData)
        ax.set_xlim(self.view_xl[v], self.view_xr[v])
        ax.set_ylim(0, self.view_yt[v])

        # filter chip: fades out, switches its text halfway through the pause, fades back in
        pv = self.p[v]
        self.chip.set_text(FILTER_FAST if pv < 0.5 else FILTER_SLOW)
        self.chip.set_alpha(abs(2 * pv - 1))
        self.chip.get_bbox_patch().set_edgecolor("#ffb74d" if 0 < pv < 1 else "#555555")

        self.vline.set_data([xi, xi], [0, yi])
        self.dot.set_data([xi], [yi])
        self.label.xy = (xi, yi)
        self.label.set_text(f"{yi:,.0f} deteksi/hari")
        if (xi - self.view_xl[v]) / (self.view_xr[v] - self.view_xl[v]) > 0.7:
            self.label.set_position((-8, 22))
            self.label.set_ha("right")
        else:
            self.label.set_position((8, 22))
            self.label.set_ha("left")

    def default_stills(self):
        """Video frames worth checking: start, end of the fast part, the pause, first slow frames, end."""
        ks, h = self.k_split, self.hold
        return [0, 90, ks - 1, ks + 10, ks + h // 2, ks + h - 5, ks + h + 20, 600, len(self.seq) - 1]

    def save_stills(self, out_dir=CHECK_DIR, indices=None, dpi=200):
        out_dir.mkdir(parents=True, exist_ok=True)
        paths = []
        for v in (self.default_stills() if indices is None else indices):
            self.update(v)
            paths.append(out_dir / f"story_check_{v}.png")
            self.fig.savefig(paths[-1], dpi=dpi, facecolor=BG)
        return paths

    def render(self, path, fps=36, dpi=200, bitrate=8000, n_frames=None):
        """Render the MP4 (about 31 s at 36 fps). n_frames limits the video, for quick tests."""
        path.parent.mkdir(parents=True, exist_ok=True)
        anim = FuncAnimation(self.fig, self.update, frames=n_frames or len(self.seq))
        writer = FFMpegWriter(fps=fps, bitrate=bitrate, extra_args=["-pix_fmt", "yuv420p"])
        anim.save(path, writer=writer, dpi=dpi)
        return path
