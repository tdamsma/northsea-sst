"""RWS source map: the in-situ station locations, colored by the anomaly of
each station's latest measurement vs its own day-of-year climatology.

Stations without a recent measurement (> 14 days old) are drawn as hollow
grey dots. -> figures/northsea_map_rws.png
"""

from __future__ import annotations

import pathlib

import ddlpy
import matplotlib.patheffects as patheffects
import numpy as np
import pandas as pd
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable

import map_base
from download_rws import CACHE_DIR, STATIONS

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "figures" / "northsea_map_rws.png"
STALE_DAYS = 14
CLIM_WINDOW = 7  # +/- days around the day-of-year


def _station_coords() -> pd.DataFrame:
    locs = ddlpy.locations()
    t = locs[(locs["Grootheid.Code"] == "T") & (locs["Compartiment.Code"] == "OW")]
    return (t.reset_index()[["Code", "Naam", "Lat", "Lon"]]
            .drop_duplicates("Code").set_index("Code"))


def _latest_anomaly(code: str, today: pd.Timestamp):
    """("live", date, anomaly) | ("stale", None, None) | ("missing", None, None).

    Anomaly = the station's latest daily mean minus its own day-of-year
    climatology (±CLIM_WINDOW days across all cached years).
    """
    f = CACHE_DIR / f"{code}.csv"
    if not f.exists():
        return "missing", None, None
    df = pd.read_csv(f, parse_dates=["date"])
    if df.empty:
        return "missing", None, None
    last = df.iloc[-1]
    if (today - last["date"]).days > STALE_DAYS:
        return "stale", None, None
    doy = df["date"].dt.dayofyear.to_numpy()
    d0 = int(last["date"].dayofyear)
    dist = np.minimum(np.abs(doy - d0), 365 - np.abs(doy - d0))
    clim = df.loc[dist <= CLIM_WINDOW, "temp"].mean()
    return "live", last["date"], float(last["temp"] - clim)


def main() -> None:
    coords = _station_coords()
    today = pd.Timestamp.today().normalize()

    fig = map_base.make_fig()
    ax, data_crs = map_base.rd_axes(fig)
    map_base.draw_basemap(ax, data_crs)

    norm = Normalize(-map_base.ANOM_VLIM, map_base.ANOM_VLIM)
    from matplotlib import colormaps
    cmap = colormaps[map_base.ANOM_CMAP]
    halo = [patheffects.withStroke(linewidth=2.2, foreground="white")]

    latest_dates, n_live = [], 0
    for code in STATIONS:
        if code not in coords.index:
            continue
        la, lo = float(coords.loc[code, "Lat"]), float(coords.loc[code, "Lon"])
        x, y = ax.projection.transform_point(lo, la, data_crs)
        status, last_date, a = _latest_anomaly(code, today)
        if status == "missing":
            continue
        if status == "stale":
            ax.plot(x, y, "o", markersize=9, markerfacecolor="white",
                    markeredgecolor="#888888", markeredgewidth=1.4, zorder=7)
            note = "no recent data"
        else:
            ax.plot(x, y, "o", markersize=13, markerfacecolor=cmap(norm(a)),
                    markeredgecolor="#1a1a1a", markeredgewidth=1.0, zorder=7)
            latest_dates.append(last_date)
            n_live += 1
            note = f"{a:+.1f}°"
        name = str(coords.loc[code, "Naam"]).split(",")[0]
        ax.annotate(f"{name}\n{note}", (x, y), xytext=(10, 0),
                    textcoords="offset points", ha="left", va="center",
                    fontsize=8, color="#222222", path_effects=halo, zorder=8)

    day = max(latest_dates) if latest_dates else today
    sm = ScalarMappable(norm=norm, cmap=cmap)
    map_base.add_anomaly_colorbar(fig, sm, "station day-of-year mean")
    map_base.titles(
        fig,
        f"Dutch coastal water temperature anomaly (RWS stations) — {day:%d %B %Y}",
        f"{n_live} RWS stations reporting within {STALE_DAYS} days, colored by "
        f"deviation of the latest daily mean from the station's day-of-year "
        f"normal (red = warmer)",
        "Data: Rijkswaterstaat waterinfo.rws.nl (validated + recent raw)")

    OUT.parent.mkdir(exist_ok=True)
    fig.savefig(OUT, dpi=200)
    print(f"Wrote {OUT}  ({n_live} live stations, {day:%Y-%m-%d})")


if __name__ == "__main__":
    main()
