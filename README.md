# North Sea SST — Dutch coastal seasonal charts

A heavily AI (Claude) assisted effort to plot sea surface temperature anomalies
for the Dutch coast. I recently heard someone on the internet making a case for
using polar plots for seasonal data, so I wanted to give that a try.

Multi-decade seasonal visualization of sea-surface temperature in the Dutch
North Sea coastal zone. The primary source is **CMEMS OSTIA** (0.05° satellite
analysis); **NOAA OISST** (0.25°) and **Rijkswaterstaat** in-situ stations are
included as independent cross-checks. Each source gets a **polar seasonal
chart** and a **latest-day anomaly map**.

## Polar seasonal charts

One line per year — angle = date within the year (Jan at the bottom, running
clockwise, so summer sits at the top), radius = temperature. Years are coloured by decade (oldest blue → newest
yellow-green); the black ring is the day-of-year mean with dashed ±2σ; the last
365 days are magenta; record warm/cold days and the latest observation are
annotated.

<table>
<tr>
<td width="33%"><a href="figures/northsea_polar_ostia.png"><img src="figures/northsea_polar_ostia.png" alt="OSTIA polar seasonal chart" width="100%"></a></td>
<td width="33%"><a href="figures/northsea_polar_oisst.png"><img src="figures/northsea_polar_oisst.png" alt="OISST polar seasonal chart" width="100%"></a></td>
<td width="33%"><a href="figures/northsea_polar_rws.png"><img src="figures/northsea_polar_rws.png" alt="RWS polar seasonal chart" width="100%"></a></td>
</tr>
<tr>
<td align="center"><b>CMEMS OSTIA</b> — 0.05° satellite <em>(primary)</em></td>
<td align="center"><b>NOAA OISST</b> — 0.25° satellite</td>
<td align="center"><b>Rijkswaterstaat</b> — in-situ stations</td>
</tr>
</table>

## Seasonal charts, unrolled (linear)

The same data as the polar charts on a conventional linear day-of-year axis
(Jan → Dec) — one line per year coloured by decade, the day-of-year mean and
±2σ band, and the last 365 days in magenta.

<table>
<tr>
<td width="33%"><a href="figures/northsea_line_ostia.png"><img src="figures/northsea_line_ostia.png" alt="OSTIA linear seasonal chart" width="100%"></a></td>
<td width="33%"><a href="figures/northsea_line_oisst.png"><img src="figures/northsea_line_oisst.png" alt="OISST linear seasonal chart" width="100%"></a></td>
<td width="33%"><a href="figures/northsea_line_rws.png"><img src="figures/northsea_line_rws.png" alt="RWS linear seasonal chart" width="100%"></a></td>
</tr>
</table>

## Latest-day anomaly maps

The spatial footprint that feeds each mean (grid cells or stations), coloured
by the latest day's deviation from the 1981–2026 day-of-year normal
(RdBu, ±4 °C). Inland waters (IJsselmeer/Markermeer) are shown in grey-blue and
excluded from the coastal mean.

<table>
<tr>
<td width="33%"><a href="figures/northsea_map_ostia.png"><img src="figures/northsea_map_ostia.png" alt="OSTIA anomaly map" width="100%"></a></td>
<td width="33%"><a href="figures/northsea_map_oisst.png"><img src="figures/northsea_map_oisst.png" alt="OISST anomaly map" width="100%"></a></td>
<td width="33%"><a href="figures/northsea_map_rws.png"><img src="figures/northsea_map_rws.png" alt="RWS anomaly map" width="100%"></a></td>
</tr>
</table>

## Sources

| Source | Resolution | Span | Latency | Auth |
|---|---|---|---|---|
| **CMEMS OSTIA L4 (REP + NRT)** | 0.05° (~1084 cells) | 1981-10 → yesterday | ~1 d | free account¹ |
| NOAA OISST v2.1 (ERDDAP + NCEI preliminary) | 0.25° (37 cells) | 1981-09 → today−2d | ~2 d | none |
| Rijkswaterstaat stations (ddlpy) | 9 stations² | 1989 → today | hours | none |

¹ register at data.marine.copernicus.eu, then `copernicusmarine login` once.
² validated daily means to ~2023, extended with raw measurements to today;
some stations are dormant (Meetpost Noordwijk since 2006).

See `docs/sst-dataset-alternatives.md` for the full dataset comparison.

## Region (`region.py`)

Coastal = every ocean cell whose centre lies within **`BUFFER_KM` (30 km) of
the coast**, **minus a 5 km buffer around inland waters** — a distance-to-
coastline rule computed in RD (EPSG:28992) metres against a 10 m coastline,
AND-ed with finite SST. The inland-water exclusion keeps IJsselmeer / Markermeer
/ IJmeer / Randmeren *lake* temperatures out of the sea mean (OSTIA is a
gap-free L4 analysis and fills even the dammed-off basins with lake SST). The
mask is static, so the same cell set is averaged for every date — no recency
bias. Daily value = cos(lat)-weighted spatial mean (RWS: plain station average).

## Setup

Uses [uv](https://docs.astral.sh/uv/) with a committed lockfile:

```bash
uv sync            # create .venv from uv.lock
copernicusmarine login   # once, for OSTIA (free CMEMS account)
```

## Pipeline

```
src/region.py             # coastal_cell_mask(lat, lon)
src/polar_plot.py         # plot_polar_sst(): shared polar chart (all sources)
src/line_plot.py          # plot_line_sst(): shared linear chart (all sources)
src/map_base.py           # shared RD basemap / colorbar / titles (all maps)

src/download_ostia.py     # OSTIA -> data/northsea_coastal_ostia_daily.csv
src/download_oisst.py     # OISST -> data/northsea_coastal_oisst_daily.csv
src/download_rws.py       # RWS   -> data/northsea_coastal_rws_daily.csv (+ data/rws/ cache)

src/make_plot_{ostia,oisst,rws}.py  # -> figures/northsea_polar_{source}.png
src/make_line_{ostia,oisst,rws}.py  # -> figures/northsea_line_{source}.png
src/make_map_{ostia,oisst,rws}.py   # -> figures/northsea_map_{source}.png
```

Run (all downloads are incremental/cached):

```bash
for s in ostia oisst rws; do
  uv run python src/download_$s.py
  uv run python src/make_plot_$s.py    # polar
  uv run python src/make_line_$s.py    # linear
  uv run python src/make_map_$s.py     # anomaly map
done
```

The three daily-mean CSVs are committed under `data/`; the raw download caches
(`data/raw/`, `data/rws/`) are regenerable and git-ignored.

## Notes

- OSTIA is *foundation* SST (no diurnal cycle); absolute values differ slightly
  from OISST; anomalies are comparable. Keep climatology and recent tail within
  one product family.
- The most recent OISST days are preliminary; the recent RWS tail is
  unvalidated raw data.
