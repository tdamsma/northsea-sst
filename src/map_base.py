"""Shared basemap pieces for the three source maps (OISST / OSTIA / RWS).

All maps share the same look: Dutch RD projection (EPSG:28992), rectangular
lon/lat window, land + high-res coastline + dashed borders, country labels,
graticule, a right-hand anomaly colorbar (RdBu_r, symmetric ±4 °C) and the
same title/subtitle/source-note placement.
"""

from __future__ import annotations

import cartopy.crs as ccrs
import cartopy.feature as cfeature
import matplotlib.path as mpath
import matplotlib.pyplot as plt
import numpy as np
import pyproj

EXT = [2.8, 7.6, 51.2, 54.0]
FIGSIZE = (11, 9.35)
AX_RECT = [0.10, 0.015, 0.80, 0.90]
ANOM_CMAP = "RdBu_r"
ANOM_VLIM = 4.0


def make_fig():
    return plt.figure(figsize=FIGSIZE)


def rd_axes(fig, rect=None, ext=None):
    """GeoAxes in RD metres, clipped to a rectangular lon/lat window."""
    rd = ccrs.Projection(pyproj.CRS.from_epsg(28992))
    data_crs = ccrs.PlateCarree()
    ax = fig.add_axes(rect or AX_RECT, projection=rd)
    m, (lo0, lo1, la0, la1) = 60, (ext or EXT)
    elon = np.concatenate([np.linspace(lo0, lo1, m), np.full(m, lo1),
                           np.linspace(lo1, lo0, m), np.full(m, lo0)])
    elat = np.concatenate([np.full(m, la0), np.linspace(la0, la1, m),
                           np.full(m, la1), np.linspace(la1, la0, m)])
    rect_rd = rd.transform_points(data_crs, elon, elat)[:, :2]
    ax.set_boundary(mpath.Path(rect_rd))
    ax.set_xlim(rect_rd[:, 0].min(), rect_rd[:, 0].max())
    ax.set_ylim(rect_rd[:, 1].min(), rect_rd[:, 1].max())
    ax.set_anchor("W")  # hug the left edge of the rect
    return ax, data_crs


def draw_basemap(ax, data_crs):
    """Land fill, high-res coastline, borders, country labels, graticule."""
    ax.add_feature(cfeature.NaturalEarthFeature("physical", "land", "10m",
                   edgecolor="none", facecolor="#e9e4d8"), zorder=1)
    # Inland waters (IJsselmeer, Markermeer, ...) in a third colour -- neither
    # land beige nor the sea-anomaly colours -- so they don't read as land.
    # These cells are excluded from the coastal mean (OISST land-sea mask), so
    # no pcolormesh (zorder 3) covers them.
    ax.add_feature(cfeature.NaturalEarthFeature("physical", "lakes", "10m",
                   edgecolor="#8aa0ab", facecolor="#c3d2da", linewidth=0.5),
                   zorder=2)
    ax.add_feature(cfeature.NaturalEarthFeature("physical", "coastline", "10m",
                   edgecolor="#333333", facecolor="none", linewidth=1.0), zorder=5)
    ax.add_feature(cfeature.NaturalEarthFeature(
        "cultural", "admin_0_boundary_lines_land", "10m", edgecolor="#666666",
        facecolor="none", linewidth=0.7, linestyle="--"), zorder=5)
    for name, x, y in [("NETHERLANDS", 5.7, 52.3), ("GERMANY", 7.4, 53.05),
                       ("BELGIUM", 4.0, 51.3)]:
        ax.text(x, y, name, fontsize=8.5, color="#7a7366", weight="bold",
                ha="center", transform=data_crs, zorder=6)
    gl = ax.gridlines(crs=data_crs, draw_labels=True, color="0.6", alpha=0.35,
                      linewidth=0.4)
    gl.top_labels = gl.right_labels = False


def add_anomaly_colorbar(fig, mappable, clim_label: str):
    cax = fig.add_axes([0.905, 0.12, 0.022, 0.72])
    cbar = fig.colorbar(mappable, cax=cax, extend="both")
    cbar.set_label(f"SST anomaly (°C) vs {clim_label}", fontsize=11)
    return cbar


def titles(fig, title: str, subtitle: str, source_note: str):
    """Same layout on every map. (ax.set_title breaks on axes with a custom
    boundary path -- matplotlib positions it at NaN -- hence fig.text.)"""
    fig.suptitle(title, fontsize=15, y=0.965)
    fig.text(0.45, 0.928, subtitle, ha="center", fontsize=9.5, color="0.4")
    fig.text(0.14, 0.885, source_note, ha="left", fontsize=8, color="0.5",
             zorder=10)
