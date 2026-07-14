"""OSTIA source map: the 0.05° cells used for the coastal mean, colored by the
latest day's SST anomaly vs the day-of-year climatology (streamed from CMEMS).

At 0.05° per-cell outlines would be soup, so only the outer boundary of the
used region is drawn. Requires a Copernicus Marine login (see
download_ostia.py). -> figures/northsea_map_ostia.png
"""

from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection

import map_base
from download_ostia import NRT_ID, REP_ID, _open_box
from region import BUFFER_KM, coastal_cell_mask

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "figures" / "northsea_map_ostia.png"


def _mask_boundary_segments(mask: np.ndarray, Xe: np.ndarray, Ye: np.ndarray):
    """Line segments (projected coords) along the outer edge of the mask."""
    segs = []
    nlat, nlon = mask.shape
    for i in range(nlat):
        for j in range(nlon):
            if not mask[i, j]:
                continue
            if i == 0 or not mask[i - 1, j]:      # south edge
                segs.append([(Xe[i, j], Ye[i, j]), (Xe[i, j + 1], Ye[i, j + 1])])
            if i == nlat - 1 or not mask[i + 1, j]:  # north edge
                segs.append([(Xe[i + 1, j], Ye[i + 1, j]),
                             (Xe[i + 1, j + 1], Ye[i + 1, j + 1])])
            if j == 0 or not mask[i, j - 1]:      # west edge
                segs.append([(Xe[i, j], Ye[i, j]), (Xe[i + 1, j], Ye[i + 1, j])])
            if j == nlon - 1 or not mask[i, j + 1]:  # east edge
                segs.append([(Xe[i, j + 1], Ye[i, j + 1]),
                             (Xe[i + 1, j + 1], Ye[i + 1, j + 1])])
    return segs


def main() -> None:
    nrt = _open_box(NRT_ID)["analysed_sst"]
    latest = nrt.isel(time=-1).load()
    day = pd.Timestamp(latest["time"].values).normalize()
    lat, lon = latest["latitude"].values, latest["longitude"].values

    # climatology: same day-of-year ±7 days across the reprocessed archive
    rep = _open_box(REP_ID)["analysed_sst"]
    doy = rep["time"].dt.dayofyear
    dist = np.minimum(np.abs(doy - int(day.dayofyear)),
                      365 - np.abs(doy - int(day.dayofyear)))
    print(f"streaming climatology window ({int((dist <= 7).sum())} days)...")
    clim = (rep.sel(time=dist <= 7).load()
            .mean("time", skipna=True)
            .reindex(latitude=lat, longitude=lon, method="nearest",
                     tolerance=0.01))
    anom = latest.values - clim.values  # K - K = degC difference

    used = (np.isfinite(latest.values) & np.isfinite(clim.values)
            & coastal_cell_mask(lat, lon))
    anom_used = np.where(used, anom, np.nan)

    fig = map_base.make_fig()
    ax, data_crs = map_base.rd_axes(fig)

    h = float(np.diff(lon).mean()) / 2.0
    lon_e = np.concatenate([lon - h, [lon[-1] + h]])
    lat_e = np.concatenate([lat - h, [lat[-1] + h]])
    LONE, LATE = np.meshgrid(lon_e, lat_e)
    pts = ax.projection.transform_points(data_crs, LONE, LATE)
    Xe, Ye = pts[..., 0], pts[..., 1]
    mesh = ax.pcolormesh(Xe, Ye, anom_used, cmap=map_base.ANOM_CMAP,
                         vmin=-map_base.ANOM_VLIM, vmax=map_base.ANOM_VLIM,
                         shading="flat", zorder=3)
    ax.add_collection(LineCollection(_mask_boundary_segments(used, Xe, Ye),
                                     colors="#1a1a1a", linewidths=0.7,
                                     zorder=4))

    map_base.draw_basemap(ax, data_crs)
    map_base.add_anomaly_colorbar(fig, mesh, "1981–2026 day-of-year mean")
    map_base.titles(
        fig,
        f"Dutch North Sea coastal SST anomaly (OSTIA) — {day:%d %B %Y}",
        f"the {int(used.sum())} OSTIA 0.05° cells in the coastal mean (ocean, "
        f"≤ {BUFFER_KM:.0f} km from the coast), colored by deviation "
        f"from the day-of-year normal (red = warmer)",
        "Data: Copernicus Marine OSTIA L4 (REP climatology + NRT latest day)")

    OUT.parent.mkdir(exist_ok=True)
    fig.savefig(OUT, dpi=200)
    print(f"Wrote {OUT}  ({int(used.sum())} cells, {day:%Y-%m-%d})")


if __name__ == "__main__":
    main()
