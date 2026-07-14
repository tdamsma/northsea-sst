"""Cartesian (non-polar) counterpart of `polar_plot`.

Same seasonal "spaghetti" — one line per year coloured by decade, the
day-of-year mean with its ±2σ band, and the last 365 days highlighted — but on
a linear day-of-year x-axis (Jan → Dec) instead of a polar angle. It reuses the
palette, climatology and colours from `polar_plot` so the two views read as the
same chart unrolled.
"""

from __future__ import annotations

import matplotlib.patheffects as patheffects
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

from polar_plot import (BG, MEAN_COLOR, RECENT_COLOR, _MONTH_NAMES,
                        _MONTH_START_DOY, _climatology, _day_of_year_fraction,
                        _decade_palette)


def plot_line_sst(
    df: pd.DataFrame,
    out_path: str,
    title: str = "North Sea SST — seasonal cycle by year",
    source_note: str = "Source: synthetic prototype data",
    dpi: int = 200,
    recent_days: int = 365,
    year_linewidth: float = 0.9,
    clim_df: pd.DataFrame | None = None,
    smooth_days: int = 5,
):
    """Linear seasonal SST chart (x = day of year, y = SST °C).

    Mirrors `polar_plot.plot_polar_sst`: `df` needs ``date`` and ``sst`` (°C);
    `clim_df` (daily) drives the mean/±2σ if given. Year lines are smoothed with
    a centred `smooth_days` moving average."""
    df = df[["date", "sst"]].copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.dropna(subset=["date", "sst"]).sort_values("date")
    if smooth_days > 1:
        df["sst"] = df["sst"].rolling(smooth_days, center=True, min_periods=1).mean()
    df["date_year"] = df["date"].dt.year
    df["doy"] = _day_of_year_fraction(df["date"]) * 365.0
    df["decade"] = (df["date_year"] // 10) * 10

    decades = sorted(df["decade"].unique())
    palette = _decade_palette(decades)

    # climatology on a day-of-year axis (reuse the polar helper, angle -> doy)
    cdf = clim_df if clim_df is not None else df
    cdf = cdf[["date", "sst"]].copy()
    cdf["date"] = pd.to_datetime(cdf["date"])
    cdf["date_year"] = cdf["date"].dt.year
    th, mean, std = _climatology(cdf)
    doy_c = th / (2.0 * np.pi) * 365.0

    plt.style.use("default")
    fig, ax = plt.subplots(figsize=(13.0, 6.6), facecolor=BG)
    ax.set_facecolor(BG)

    # one line per year, coloured by decade
    for year, g in df.groupby("date_year"):
        ax.plot(g["doy"].to_numpy(), g["sst"].to_numpy(),
                color=palette[(year // 10) * 10], linewidth=year_linewidth,
                alpha=0.85, solid_capstyle="round", zorder=2)

    # day-of-year mean + ±2σ (white base + black dashes, like the polar chart)
    for sgn in (-1, 1):
        r_sigma = mean + sgn * 2 * std
        ax.plot(doy_c, r_sigma, color="white", linewidth=1.2, zorder=6)
        ax.plot(doy_c, r_sigma, color=MEAN_COLOR, linewidth=1.2, dashes=(4, 4),
                zorder=6)
    ax.plot(doy_c, mean, color=MEAN_COLOR, linewidth=2.4, zorder=7)

    # last N days in magenta (split per year -> two segments across New Year)
    cutoff = df["date"].max() - pd.Timedelta(days=recent_days)
    recent = df[df["date"] > cutoff]
    for _, g in recent.groupby("date_year"):
        ax.plot(g["doy"].to_numpy(), g["sst"].to_numpy(), color=RECENT_COLOR,
                linewidth=2.0, solid_capstyle="round", zorder=8)
    last = df.iloc[-1]
    halo = [patheffects.withStroke(linewidth=2.5, foreground="white")]
    ax.plot([last["doy"]], [last["sst"]], marker="o", markersize=5.5,
            markerfacecolor=RECENT_COLOR, markeredgecolor="white",
            markeredgewidth=1.0, linestyle="none", zorder=9)
    ax.annotate(f"latest — {last['date']:%-d %b %Y}: {last['sst']:.1f}°C",
                xy=(last["doy"], last["sst"]), xytext=(0, 11),
                textcoords="offset points", ha="center", va="bottom",
                fontsize=9.5, fontweight="bold", color=RECENT_COLOR,
                path_effects=halo, zorder=10)

    # --- axes cosmetics ---------------------------------------------------
    starts = np.array(_MONTH_START_DOY, dtype=float) - 1.0  # month boundaries
    centers = (starts + np.append(starts[1:], 365.0)) / 2.0  # month midpoints
    ax.set_xlim(0, 365)
    ax.set_xticks(centers)
    ax.set_xticklabels(_MONTH_NAMES)
    ax.set_xticks(starts, minor=True)
    ax.tick_params(axis="x", which="major", length=0)
    ax.tick_params(axis="both", colors="#444444", labelsize=10)
    ax.grid(axis="x", which="minor", color="white", linewidth=0.8)
    ax.grid(axis="y", color="white", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_ylabel("SST (°C)", fontsize=11, color="#222222")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#9a9a9a")

    # legend: same entries as the polar chart
    handles = [Line2D([], [], color=palette[d], lw=3,
                      label=f"{d}s" if d < 2020 else f"{d}s (to {int(df['date_year'].max())})")
               for d in decades]
    handles += [
        Line2D([], [], color=MEAN_COLOR, lw=2.4, label="day-of-year mean"),
        Line2D([], [], color=MEAN_COLOR, lw=1.2, dashes=(4, 4), label="mean ± 2σ"),
        Line2D([], [], color=RECENT_COLOR, lw=2.4, label=f"last {recent_days} days"),
    ]
    ax.legend(handles=handles, loc="upper left", ncol=2, fontsize=9,
              frameon=False, columnspacing=1.4, handlelength=1.8)

    ax.set_title(title, fontsize=15, color="#111111", pad=26, loc="left")
    ax.text(0.0, 1.015, "the polar seasonal chart unrolled — one line per year, coloured by decade",
            transform=ax.transAxes, ha="left", va="bottom", fontsize=9.5,
            color="0.4")
    fig.text(0.01, 0.01, source_note, ha="left", fontsize=8, color="0.5")

    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out_path, dpi=dpi, facecolor=BG)
    return fig, ax
