"""Definition of the Dutch North Sea coastal region as a set of grid cells.

Instead of a hand-drawn polygon (which clipped some nearshore cells), the
coastal is defined as *every ocean cell whose centre lies within BUFFER_KM of
the coast, minus the inland waters*. This keeps all cells closest to shore by
construction (following the coast at the grid's own resolution) and still
excludes the open central North Sea. Distances are computed in the Dutch RD
projection (EPSG:28992, metres) against a high-resolution coastline.

Inland waters (IJsselmeer/Markermeer/IJmeer/Randmeren) sit within BUFFER_KM of
their own shores, so the distance rule alone would pull them in. At OSTIA's
0.05 deg they carry lake temperatures (OSTIA is a gap-free L4 analysis and fills
even the dammed-off basins), so they are excluded explicitly: every cell within
INLAND_BUFFER_KM of a known inland water body is dropped. The exclusion geometry
is static, so the averaged cell set is identical for every date -- no recency
bias.
"""

from __future__ import annotations

import functools

import cartopy.io.shapereader as shpreader
import numpy as np
import pyproj
from shapely.geometry import LineString, MultiLineString, Point, box
from shapely.ops import transform as shp_transform
from shapely.ops import unary_union

BUFFER_KM = 30.0  # coastal strip width; keeps the shore-hugging cells and
# drops the outermost open-sea ones
INLAND_BUFFER_KM = 5.0  # drop cells within this distance of an inland water body

# Clip global land to a generous window around the southern North Sea so the
# distance-to-coast is against the relevant coastlines only (NL/BE/DE/UK/DK).
_CLIP = box(-3.0, 48.0, 11.0, 57.0)

# Inland waters Natural Earth's 10 m lakes layer misses or under-covers, as
# centre-lines buffered by INLAND_BUFFER_KM below (the surrounding land is
# dropped anyway, so a generous buffer is safe):
#  * the Randmeren chain (Gooimeer -> Eemmeer -> Wolderwijd -> Veluwemeer ->
#    Drontermeer -> Ketelmeer -> Zwarte Meer), thin lakes east of Flevoland;
#  * the IJsselmeer's eastern/Friesland rim, where the NE polygon stops ~4 km short;
#  * the Amstelmeer, a small enclosed lake SE of Den Helder.
_EXTRA_WATERS = MultiLineString([
    [(5.08, 52.30), (5.25, 52.29), (5.42, 52.32), (5.55, 52.40), (5.63, 52.47),
     (5.70, 52.53), (5.80, 52.59), (5.90, 52.62), (6.00, 52.64)],
    [(5.50, 52.68), (5.65, 52.78), (5.78, 52.86), (5.88, 52.92)],
    [(4.94, 52.89), (4.99, 52.91)],
])

_TO_RD = pyproj.Transformer.from_crs(4326, 28992, always_xy=True)


@functools.lru_cache(maxsize=1)
def _land_rd():
    """Southern-North-Sea land as one geometry, projected to RD metres."""
    geoms = shpreader.Reader(
        shpreader.natural_earth("10m", "physical", "land")).geometries()
    land = unary_union([g.intersection(_CLIP) for g in geoms if g.intersects(_CLIP)])
    return shp_transform(_TO_RD.transform, land)


@functools.lru_cache(maxsize=1)
def _inland_water_rd():
    """Inland waters to exclude, buffered by INLAND_BUFFER_KM, in RD metres.

    Natural Earth's 10 m lakes give the IJsselmeer/Markermeer/Eemmeer basin; the
    Randmeren centre-line fills the thin lakes NE base lakes omit. The union is
    buffered so lake-edge cells whose centre falls just outside the polygons are
    still dropped.
    """
    lakes = [g for g in shpreader.Reader(
        shpreader.natural_earth("10m", "physical", "lakes")).geometries()
        if g.intersects(_CLIP)]
    water = unary_union([shp_transform(_TO_RD.transform, g) for g in lakes]
                        + [shp_transform(_TO_RD.transform, _EXTRA_WATERS)])
    return water.buffer(INLAND_BUFFER_KM * 1000.0)


def coastal_cell_mask(lat, lon, buffer_km: float = BUFFER_KM) -> np.ndarray:
    """Boolean (lat, lon) grid of the coastal-sea cells to average.

    A cell qualifies when its centre lies within ``buffer_km`` of the coast and
    more than ``INLAND_BUFFER_KM`` from any inland water body. The distance rule
    follows the coast at the grid's own resolution; the inland-water exclusion
    keeps lake temperatures (IJsselmeer/Markermeer/Randmeren) out of the mean.
    The result is static across dates -- no recency bias.
    """
    land = _land_rd()
    inland = _inland_water_rd()
    d_max = buffer_km * 1000.0
    mask = np.zeros((len(lat), len(lon)), dtype=bool)
    for j, la in enumerate(lat):
        for i, lo in enumerate(lon):
            x, y = _TO_RD.transform(lo, la)
            p = Point(x, y)
            if land.distance(p) <= d_max and not inland.contains(p):
                mask[j, i] = True
    return mask
