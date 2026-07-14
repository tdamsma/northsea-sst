"""OISST source map: the 0.25° grid cells used for the coastal mean, colored
by the latest day's SST anomaly vs the day-of-year climatology.

-> figures/northsea_map_oisst.png
"""

from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd
import xarray as xr
from matplotlib.patches import Polygon as MplPolygon

import map_base
from download_oisst import LAT_MIN, LAT_MAX, LON_MIN, LON_MAX, RAW_DIR
from region import BUFFER_KM, coastal_cell_mask

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "figures" / "northsea_map_oisst.png"


def _doy_climatology(target_doy: int, lat, lon, window: int = 7) -> np.ndarray:
    """Per-cell mean SST for day-of-year within ±window days, across all years."""
    das = []
    for p in sorted(RAW_DIR.glob("oisst_*.nc")):
        if "_day_" in p.name:
            continue  # skip NRT single-day files; the year files span the record
        with xr.open_dataset(p) as yds:
            das.append(yds["sst"].squeeze(drop=True).load())
    sst = xr.concat(das, dim="time").sortby("time")
    doy = sst["time"].dt.dayofyear
    dist = np.minimum(np.abs(doy - target_doy), 365 - np.abs(doy - target_doy))
    clim = sst.where(dist <= window, drop=False).mean("time", skipna=True)
    return clim.reindex(latitude=lat, longitude=lon).values


def main() -> None:
    day_file = sorted(RAW_DIR.glob("oisst_day_*.nc"))[-1]
    ds = xr.open_dataset(day_file).isel(time=0, zlev=0, drop=True)
    sst = (ds["sst"].sel(lat=slice(LAT_MIN, LAT_MAX), lon=slice(LON_MIN, LON_MAX))
           .rename({"lat": "latitude", "lon": "longitude"}))
    lat, lon = sst["latitude"].values, sst["longitude"].values
    day = pd.Timestamp(day_file.stem.split("_")[-1])

    clim = _doy_climatology(int(day.dayofyear), lat, lon)
    anom = sst.values - clim
    used = np.isfinite(sst.values) & np.isfinite(clim) & coastal_cell_mask(lat, lon)
    anom_used = np.where(used, anom, np.nan)

    fig = map_base.make_fig()
    ax, data_crs = map_base.rd_axes(fig)

    # Project the cell-corner grid once and draw fill + outlines from the same
    # corners (cartopy's path pipeline would clip the outlines to the RD CRS's
    # validity bbox, 53.7 N / 7.22 E, detaching them from their cells).
    lon_e = np.concatenate([lon - 0.125, [lon[-1] + 0.125]])
    lat_e = np.concatenate([lat - 0.125, [lat[-1] + 0.125]])
    LONE, LATE = np.meshgrid(lon_e, lat_e)
    pts = ax.projection.transform_points(data_crs, LONE, LATE)
    Xe, Ye = pts[..., 0], pts[..., 1]
    mesh = ax.pcolormesh(Xe, Ye, anom_used, cmap=map_base.ANOM_CMAP,
                         vmin=-map_base.ANOM_VLIM, vmax=map_base.ANOM_VLIM,
                         shading="flat", zorder=3)
    for i, j in zip(*np.where(used)):
        cs = [(Xe[i, j], Ye[i, j]), (Xe[i, j + 1], Ye[i, j + 1]),
              (Xe[i + 1, j + 1], Ye[i + 1, j + 1]), (Xe[i + 1, j], Ye[i + 1, j])]
        ax.add_patch(MplPolygon(cs, closed=True, facecolor="none",
                                edgecolor="#1a1a1a", linewidth=0.5, zorder=4))

    map_base.draw_basemap(ax, data_crs)
    map_base.add_anomaly_colorbar(fig, mesh, "1981–2026 day-of-year mean")
    map_base.titles(
        fig,
        f"Dutch North Sea coastal SST anomaly (OISST) — {day:%d %B %Y}",
        f"the {int(used.sum())} OISST 0.25° cells in the coastal mean (ocean, "
        f"≤ {BUFFER_KM:.0f} km from the coast), colored by deviation "
        f"from the day-of-year normal (red = warmer)",
        "Data: NOAA OISST v2.1 (0.25° daily, incl. preliminary)")

    OUT.parent.mkdir(exist_ok=True)
    fig.savefig(OUT, dpi=200)
    print(f"Wrote {OUT}  ({int(used.sum())} cells, {day:%Y-%m-%d})")


if __name__ == "__main__":
    main()
