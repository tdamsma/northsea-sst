"""Polar seasonal SST climate plot (light grey theme, decade-coloured).

One line per year on a polar axis: angle = date within the year (Jan 1 at the
bottom, running clockwise so summer sits at the top), radius = SST (°C). Years are coloured by decade on a sequential
viridis ramp (oldest light, newest dark), so time reads at a glance.
The day-of-year climatological mean and thin ±2σ lines are drawn on top, and the
most recent days are highlighted in a distinct colour.
"""

from __future__ import annotations

import calendar

import matplotlib.patheffects as patheffects
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.transforms import Bbox

_MONTH_START_DOY = [pd.Timestamp(2001, m, 1).dayofyear for m in range(1, 13)]
_MONTH_NAMES = [calendar.month_abbr[m] for m in range(1, 13)]

MEAN_COLOR = "#111111"
RECENT_COLOR = "#e6007e"  # magenta, absent from the decade palette


def _day_of_year_fraction(dates: pd.Series) -> np.ndarray:
    """Each date's position within its own year as a fraction in [0, 1) (leap-safe)."""
    doy = dates.dt.dayofyear.to_numpy(dtype=float)
    year = dates.dt.year.to_numpy()
    days_in_year = np.array([366 if calendar.isleap(int(y)) else 365 for y in year],
                            dtype=float)
    return (doy - 1.0) / days_in_year


BG = "#dedede"  # light grey canvas behind the whole figure


def _decade_palette(decades) -> dict:
    """Sequential decade colours from viridis, oldest mid-dark blue -> newest
    light (yellow-green). Multi-hue, so decades stay tellable apart; ordered,
    so time reads at a glance; not blue-red, so it does not read as a
    temperature scale (the radius already encodes temperature). The dark
    purple end of viridis is deliberately avoided: near-black year lines
    would drown out the black mean/sigma reference lines."""
    from matplotlib import colormaps

    cmap = colormaps["viridis"]
    decades = sorted(decades)
    n = len(decades)
    ts = np.linspace(0.3, 0.9, n) if n > 1 else np.array([0.9])
    return {dec: tuple(cmap(float(t))[:3]) for dec, t in zip(decades, ts)}


def _smooth_circular(y: np.ndarray, w: int) -> np.ndarray:
    """Circular moving average of width w (wraps Dec 31 <-> Jan 1)."""
    yp = np.concatenate([y[-w:], y, y[:w]])
    ys = np.convolve(yp, np.ones(w) / w, mode="same")
    return ys[w:w + len(y)]


def _climatology(df: pd.DataFrame, smooth: int = 11):
    """Smoothed day-of-year (1..365) mean and std of SST across all years.

    Computed from daily data; gaps filled by circular interpolation and the
    result smoothed so the mean/band read as clean rings, not spiky stars.
    """
    doy = df["date"].dt.dayofyear.clip(upper=365)
    g = df.assign(doy=doy).groupby(["date_year", "doy"])["sst"].mean().reset_index()
    piv = g.pivot(index="doy", columns="date_year", values="sst").reindex(range(1, 366))
    mean = np.array(piv.mean(axis=1), dtype=float)  # writable copies
    std = np.array(piv.std(axis=1), dtype=float)

    idx = np.arange(365, dtype=float)
    for arr in (mean, std):
        ok = np.isfinite(arr)
        arr[~ok] = np.interp(idx[~ok], idx[ok], arr[ok], period=365)
    mean = _smooth_circular(mean, smooth)
    std = _smooth_circular(std, smooth)

    theta = idx / 365.0 * 2.0 * np.pi
    theta = np.append(theta, 2.0 * np.pi)  # close the ring
    mean = np.append(mean, mean[0])
    std = np.append(std, std[0])
    return theta, mean, std


def plot_polar_sst(
    df: pd.DataFrame,
    out_path: str,
    title: str = "North Sea SST — seasonal cycle by year",
    source_note: str = "Source: synthetic prototype data",
    dpi: int = 200,
    recent_days: int = 365,
    year_linewidth: float = 1.3,
    clim_df: pd.DataFrame | None = None,
    boundary_offset: float = 4.0,
    smooth_days: int = 5,
):
    """Polar seasonal SST chart: translucent year lines coloured by decade, with
    the climatological mean, its ±2σ band, and the most recent `recent_days`
    highlighted. `df` needs columns ``date`` and ``sst`` (°C). `clim_df` (daily)
    is used for the mean/band if given, so a weekly plot still gets a smooth
    daily climatology. Year lines are smoothed with a centred `smooth_days`
    moving average (the climatology has its own circular smoothing)."""
    df = df[["date", "sst"]].copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.dropna(subset=["date", "sst"]).sort_values("date")
    if smooth_days > 1:  # centred moving average over the chronological
        df["sst"] = (df["sst"]        # series, so year lines are less noisy
                     .rolling(smooth_days, center=True, min_periods=1).mean())
    df["date_year"] = df["date"].dt.year
    df["theta"] = _day_of_year_fraction(df["date"]) * 2.0 * np.pi
    df["decade"] = (df["date_year"] // 10) * 10

    decades = sorted(df["decade"].unique())
    palette = _decade_palette(decades)

    plt.style.use("default")
    fig = plt.figure(figsize=(12.5, 11.2), facecolor=BG)
    ax = fig.add_subplot(111, projection="polar")
    ax.set_facecolor(BG)
    ax.set_theta_zero_location("S")  # Jan 1 at the bottom (6 o'clock)...
    ax.set_theta_direction(-1)       # ...year runs clockwise -> summer on top

    # climatology first: its mean defines the plot's seasonal outer boundary
    cdf = clim_df if clim_df is not None else df
    cdf = cdf[["date", "sst"]].copy()
    cdf["date"] = pd.to_datetime(cdf["date"])
    cdf["date_year"] = cdf["date"].dt.year
    th, mean, std = _climatology(cdf)

    # one opaque line per year, coloured by its decade
    for year, g in df.groupby("date_year"):
        ax.plot(g["theta"].to_numpy(), g["sst"].to_numpy(),
                color=palette[(year // 10) * 10], linewidth=year_linewidth,
                solid_capstyle="round", zorder=2)

    # climatological mean, plus ±2σ as black-white dashed lines (a white base
    # line with black dashes on top, like cartographic boundary lines)
    for sgn in (-1, 1):
        r_sigma = mean + sgn * 2 * std
        ax.plot(th, r_sigma, color="white", linewidth=1.1, zorder=8,
                solid_capstyle="butt")
        ax.plot(th, r_sigma, color=MEAN_COLOR, linewidth=1.1, zorder=8,
                dashes=(4, 4))
    ax.plot(th, mean, color=MEAN_COLOR, linewidth=2.2, zorder=8)

    # most recent N days, distinct colour + width (split per year -> no spoke)
    cutoff = df["date"].max() - pd.Timedelta(days=recent_days)
    recent = df[df["date"] > cutoff]
    for _, g in recent.groupby("date_year"):
        ax.plot(g["theta"].to_numpy(), g["sst"].to_numpy(), color=RECENT_COLOR,
                linewidth=2.0, solid_capstyle="round", zorder=9)

    # --- seasonal frame ---------------------------------------------------
    # The frame is not a circle: the outer edge follows the climatological
    # mean + boundary_offset, so the whole plot breathes with the yearly
    # cadence. The grid is drawn by hand, clipped to that edge; matplotlib's
    # own polar grid and ticks (which are circular and re-impose their own
    # label rotation at draw time) are switched off.
    boundary = mean + boundary_offset
    r_min = np.floor(df["sst"].min() / 2) * 2
    r_max = np.ceil(df["sst"].max() / 2) * 2
    r0 = max(r_min - 1, 0) - 4.0  # origin 4 °C below the data -> ring shape
    r1 = float(boundary.max())
    pad = 0.05 * (r1 - r0)
    ax.set_ylim(r0, r1 + 2.2 * pad)  # headroom for the month labels
    ax.set_xticks([])
    ax.set_yticks([])
    ax.grid(False)
    ax.set_frame_on(False)
    # set_frame_on alone still leaves the (invisible) patch and spine in the
    # tight-bbox computation, padding the saved figure with the full polar
    # square; hide them outright so the crop hugs the actual content.
    ax.patch.set_visible(False)
    ax.spines["polar"].set_visible(False)

    month_angles = np.array([(d - 1) / 365.0 * 2 * np.pi for d in _MONTH_START_DOY])
    theta_f = np.linspace(0.0, 2.0 * np.pi, 721)
    bound_f = np.interp(theta_f, th, boundary)
    yticks = np.arange(r_min, r_max + 0.1, 4)
    for t in yticks:  # constant-temperature rings, only where inside the edge
        ring = np.where(bound_f >= t, float(t), np.nan)
        ax.plot(theta_f, ring, color="white", linewidth=0.8, zorder=1)
    for theta_m in month_angles:  # month spokes out to the seasonal edge
        b = float(np.interp(theta_m, th, boundary))
        ax.plot([theta_m, theta_m], [r0, b], color="white", linewidth=0.8,
                zorder=1)

    # Month labels ride just outside the seasonal edge, rotated tangentially
    # so they follow the ring instead of sitting as static horizontal text.
    for name, theta_m in zip(_MONTH_NAMES, month_angles):
        b = float(np.interp(theta_m, th, boundary))
        ang = np.degrees(theta_m)
        rot = -ang + (180.0 if 90.0 < ang < 270.0 else 0.0)
        ax.text(theta_m, b + pad, name, rotation=rot, rotation_mode="anchor",
                ha="center", va="center", fontsize=11, color="#222222")

    # Degree labels on the four cardinal spokes (top/right/bottom/left),
    # from 4 °C out to the seasonal boundary at that angle. Black text with
    # a white stroke, like place labels in mapping applications.
    halo = [patheffects.withStroke(linewidth=2.5, foreground="white")]
    for ang in (0.0, 90.0, 180.0, 270.0):
        tt = float(np.deg2rad(ang))
        b = float(np.interp(tt, th, boundary))
        for t in yticks:
            if 4.0 <= t <= b:
                ax.text(tt, t, f"{t:.0f}°C", rotation=0,
                        ha="center", va="center",
                        fontsize=10, fontweight="bold", color="#111111",
                        path_effects=halo, zorder=10)

    # --- annotate a few extremes ------------------------------------------
    # Largest smoothed anomalies vs the day-of-year mean, greedily picked so
    # annotations stay angularly separated and no year repeats. Warm extremes
    # get their year label in the empty ring between the +2sigma line and the
    # seasonal edge; cold extremes go into the inner hole, skipping angles
    # near the cardinal spokes where the degree labels live.
    anom = df["sst"].to_numpy() - np.interp(df["theta"].to_numpy(), th, mean)
    order_hi = np.argsort(-anom)
    order_lo = np.argsort(anom)
    chosen: list[tuple[float, int]] = []
    # each pick: theta, radius, year, anomaly vs day-of-year mean, low?
    picks: list[tuple[float, float, int, float, bool]] = []

    # Explicit picks first: the warmest day of May, Aug, Sep and Oct and the
    # coldest day of Jan, Feb and Mar -- extreme relative to the day-of-year
    # mean (max |anomaly|), since the warmest *absolute* day of a declining
    # month is trivially its first day, which is not the extreme the eye
    # sees. The greedy picks below then keep their distance from these.
    months = df["date"].dt.month.to_numpy()
    sst_arr = df["sst"].to_numpy()
    for mo, is_low in ((5, False), (6, False), (8, False), (9, False),
                       (10, False), (1, True), (2, True), (3, True)):
        sel = np.where(months == mo)[0]
        order = sel[np.argsort(anom[sel] if is_low else -anom[sel])]
        years_taken = {yy for _, yy in chosen}
        i = next((int(k) for k in order
                  if int(df["date_year"].iloc[int(k)]) not in years_taken),
                 int(order[0]))  # skip years already annotated
        t = float(df["theta"].iloc[i])
        chosen.append((t, int(df["date_year"].iloc[i])))
        picks.append((t, float(sst_arr[i]), int(df["date_year"].iloc[i]),
                      float(anom[i]), is_low))

    def _clear_of(t: float, years: set[int], y: int, lo: bool,
                  min_sep: float = 32.0) -> bool:
        if y in years:
            return False
        if lo and min(abs(np.degrees(t) - c) for c in (0, 90, 180, 270, 360)) < 16:
            return False
        return all(min(abs(t - c), 2 * np.pi - abs(t - c)) > np.deg2rad(min_sep)
                   for c, _ in chosen)

    # ...plus a couple of coldest summer days (most negative Jun-Aug anomaly)
    summer = np.where((months >= 6) & (months <= 8))[0]
    cold_count = 0
    for i in summer[np.argsort(anom[summer])]:
        if cold_count >= 2:
            break
        i = int(i)
        t = float(df["theta"].iloc[i])
        y = int(df["date_year"].iloc[i])
        if not _clear_of(t, {yy for _, yy in chosen}, y, True, min_sep=20.0):
            continue
        chosen.append((t, y))
        picks.append((t, float(sst_arr[i]), y, float(anom[i]), True))
        cold_count += 1

    for idx_order, is_low in ((order_hi, False), (order_lo, True)):
        count = 0
        for i in idx_order:
            if count >= 3:
                break
            t = float(df["theta"].iloc[i])
            y = int(df["date_year"].iloc[i])
            if not _clear_of(t, {yy for _, yy in chosen}, y, is_low):
                continue
            chosen.append((t, y))
            picks.append((t, float(df["sst"].iloc[i]), y, float(anom[i]),
                          is_low))
            count += 1

    laid = []
    stacked = []  # labels that do not fit inside the narrow winter hole
    for t, r_pt, y, a, is_low in picks:
        b = float(np.interp(t, th, boundary))
        if is_low:
            s = float(np.interp(t, th, mean - 2 * std))
            r_txt = s - 2.6 * pad
            if r_txt < r0 + 2.2 * pad:  # hole too thin -> centre stack
                stacked.append((t, r_pt, y, a))
                continue
        else:
            r_txt = b - 0.9 * pad
        # nudge label text off the cardinal spokes (degree labels live there)
        t_txt = t
        for c in (0.0, 90.0, 180.0, 270.0, 360.0):
            d = np.degrees(t) - c
            if abs(d) < 14.0:
                t_txt = float(np.deg2rad((c + (15.0 if d >= 0 else -15.0)) % 360))
                break
        laid.append([t, r_pt, y, a, is_low, t_txt, r_txt])

    # Low labels live in the narrow winter hole where text is angularly wide;
    # spread the ones that would overlap.
    lows_sorted = sorted((L for L in laid if L[4]), key=lambda L: L[5])
    for prev, cur in zip(lows_sorted, lows_sorted[1:]):
        if np.degrees(cur[5] - prev[5]) < 26.0:
            cur[5] = prev[5] + np.deg2rad(26.0)

    for t, r_pt, y, a, is_low, t_txt, r_txt in laid:
        ax.annotate(f"{y} ({a:+.1f}°)", xy=(t, r_pt), xytext=(t_txt, r_txt),
                    ha="center", va="center", fontsize=9, color="#111111",
                    path_effects=halo, zorder=11,
                    arrowprops=dict(arrowstyle="-", color="#333333",
                                    linewidth=0.8, shrinkA=7, shrinkB=2))
        ax.plot([t], [r_pt], marker="o", markersize=3.2,
                markerfacecolor="white", markeredgecolor="#111111",
                markeredgewidth=1.0, linestyle="none", zorder=11)

    # Winter-hole labels as a stacked block in the empty centre, each with a
    # leader line out to its day. Rows straddle (never touch) the horizontal
    # cardinal spoke, where the inner degree labels sit at y=0.5.
    n_stack = len(stacked)
    y0_stack = 0.5 + (n_stack - 1) * 0.026  # centre the block vertically
    for k, (t, r_pt, y, a) in enumerate(sorted(stacked, key=lambda s: s[0])):
        ax.annotate(f"{y} ({a:+.1f}°)", xy=(t, r_pt),
                    xytext=(0.445, y0_stack - k * 0.052),
                    textcoords="axes fraction",
                    ha="center", va="center", fontsize=9, color="#111111",
                    path_effects=halo, zorder=11,
                    arrowprops=dict(arrowstyle="-", color="#333333",
                                    linewidth=0.8, shrinkA=2, shrinkB=2))
        ax.plot([t], [r_pt], marker="o", markersize=3.2,
                markerfacecolor="white", markeredgecolor="#111111",
                markeredgewidth=1.0, linestyle="none", zorder=11)

    # --- latest observation ------------------------------------------------
    # Flag the most recent day (end of the magenta recent-days line) with its
    # date and temperature, in the recent-line colour, outside the edge.
    last = df.iloc[-1]
    t_last = float(last["theta"])
    r_last = float(last["sst"])
    b_last = float(np.interp(t_last, th, boundary))
    ax.annotate(f"latest — {last['date']:%-d %b %Y}: {r_last:.1f}°C",
                xy=(t_last, r_last), xytext=(t_last, b_last + 1.0 * pad),
                ha="center", va="center", fontsize=9.5, fontweight="bold",
                color=RECENT_COLOR, path_effects=halo, zorder=12,
                arrowprops=dict(arrowstyle="-", color=RECENT_COLOR,
                                linewidth=1.0, shrinkA=4, shrinkB=3))
    ax.plot([t_last], [r_last], marker="o", markersize=4.5,
            markerfacecolor=RECENT_COLOR, markeredgecolor="white",
            markeredgewidth=1.0, linestyle="none", zorder=12)

    # The seasonal shape bulges toward the October side (now screen-right, with
    # Jan at the bottom), so the egg's visual centre sits right of the polar-
    # axis centre. Anchor the legend, titles and footer on the visual centre so
    # the tight-cropped figure reads centred instead of lop-sided. Screen-left
    # is Apr (data 90 deg), screen-right is Oct (data 270 deg).
    r_top = r1 + 2.2 * pad
    b_left = float(np.interp(np.deg2rad(90.0), th, boundary))
    b_right = float(np.interp(np.deg2rad(270.0), th, boundary))
    cx = 0.5 - (b_left - b_right) / (4.0 * (r_top - r0))

    # --- legend ---------------------------------------------------------
    handles = [Line2D([], [], color=palette[d], lw=3,
                      label=f"{d}s" if d < 2020 else f"{d}s (to {int(df['date_year'].max())})")
               for d in decades]
    handles += [
        Line2D([], [], color=MEAN_COLOR, lw=2.2, label="day-of-year mean"),
        Line2D([], [], color=MEAN_COLOR, lw=1.1, dashes=(4, 4),
               label="mean ± 2σ"),
        Line2D([], [], color=RECENT_COLOR, lw=3.2,
               label=f"last {recent_days} days"),
    ]
    # Flat legend tucked just under the winter (Jan) edge -- which now sits low
    # in the plot -- so the empty gap below the short winter arc is filled
    # instead of leaving a band of grey between the plot and the legend.
    b_jan = float(np.interp(0.0, th, boundary))
    legend_y = 0.5 - 0.5 * (b_jan + pad - r0) / (r_top - r0) - 0.012
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(cx, legend_y),
              ncol=4, fontsize=9.5, frameon=False, columnspacing=1.6,
              handlelength=1.8)

    # Summer (Jul) now fills the top of the plot, so the title sits above the
    # summer edge (just clear of the "latest" flag that rides just outside it).
    ax.text(cx, 1.030, title, transform=ax.transAxes,
            ha="center", va="bottom", fontsize=15, color="#111111")
    ax.text(cx, 1.004,
            "date runs clockwise from Jan (bottom); Jul at top   |   radius = SST",
            transform=ax.transAxes, ha="center", va="bottom",
            fontsize=9.5, color="0.4")
    ax.text(cx, legend_y - 0.105, source_note, transform=ax.transAxes,
            ha="center", va="top", fontsize=8, color="0.5")

    # bbox_inches="tight" always includes the axes' own window extent -- for
    # a polar axes that is the full square around the outer radius, which
    # pads the image asymmetrically. Crop to the visible artists instead.
    fig.canvas.draw()
    ren = fig.canvas.get_renderer()
    boxes = []
    for artist in [*ax.get_children(), *fig.texts]:
        if not artist.get_visible():
            continue
        try:
            bb = artist.get_tightbbox(ren)
        except Exception:
            continue
        if bb is not None and np.isfinite([bb.x0, bb.y0, bb.x1, bb.y1]).all() \
                and bb.width > 0 and bb.height > 0:
            boxes.append(bb)
    crop = Bbox.union(boxes).transformed(fig.dpi_scale_trans.inverted())
    fig.savefig(out_path, dpi=dpi, bbox_inches=crop.padded(0.06), facecolor=BG)
    return fig, ax


def _make_synthetic_sst(start_year=1985, n_years=40, seed=42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.date_range(f"{start_year}-01-01", f"{start_year + n_years - 1}-12-31",
                          freq="D")
    frac = _day_of_year_fraction(pd.Series(dates))
    seasonal = -6.5 * np.cos(2 * np.pi * frac - (46 / 365) * 2 * np.pi)
    warming = 1.5 * (((dates.year - start_year) + frac) / n_years)
    sst = 11 + seasonal + warming + rng.normal(0, 0.4, len(dates))
    return pd.DataFrame({"date": dates, "sst": sst})


if __name__ == "__main__":
    import os
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    plot_polar_sst(_make_synthetic_sst(), os.path.join(here, "figures", "polar_prototype.png"),
                   title="Synthetic demo")
