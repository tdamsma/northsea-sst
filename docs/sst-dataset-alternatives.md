# Alternative SST datasets for the Dutch coastal North Sea (51.3–53.9°N, 3.0–7.3°E)

Researched 2026-07-14; dataset IDs, spans and latencies verified live against the
CMEMS catalog (`copernicusmarine describe`). Current baseline: NOAA OISST v2.1.

## Comparison table

| Dataset | Resolution (cells in box) | Span | Latency | Access | Effort |
|---|---|---|---|---|---|
| **NOAA OISST v2.1** (current) | 0.25° (~170 cells, ~40 at sea) | Sep 1981 → today | final ~2 wks; prelim ~1–2 d | ERDDAP | baseline |
| **CMEMS OSTIA Reprocessed** `SST_GLO_SST_L4_REP_OBSERVATIONS_010_011` | 0.05° (~4,500 cells) | **1981-10-01 → 2026-03-31** (rolls forward, ~3–4 mo behind) | n/a (archive) | `copernicusmarine` toolbox, free account | low |
| **CMEMS OSTIA NRT** `SST_GLO_SST_L4_NRT_OBSERVATIONS_010_001` | 0.05° | rolling window, currently 2024-01-17 → **yesterday** | ~12–24 h | same | low |
| **CMEMS ODYSSEA Atlantic NRT** `SST_ATL_SST_L4_NRT_OBSERVATIONS_010_025` (Ifremer, NW-shelf regional) | **0.02°** (~28,000 cells) | 2018 → now | ~1–5 d | same | low |
| **CMEMS Ifremer ATL Reprocessed** `SST_ATL_SST_L4_REP_OBSERVATIONS_010_026` | 0.05° | 1982-01-01 → 2025-11 (~8 mo behind) | n/a | same | low |
| **ESA CCI SST v3 / C3S CDR** | 0.05° | CCI 1980–2021 + C3S ICDR 1982 → ~1 mo behind (CMEMS mirror `010_024` ends 2024-12) | ICDR ~1 mo | CEDA HTTPS, CDS `cdsapi`, or CMEMS mirror | medium |
| **NASA MUR** (GHRSST L4) | **0.01°** (~112,000 cells) | Jun 2002 → present | NRT 1 d / final 4 d | AWS Zarr (no signup) or PO.DAAC/OPeNDAP | low-medium |
| **Sentinel-3 SLSTR L2P/L3** | ~1 km native / 0.05° L3 | 2016/17 → present | hours | Copernicus Data Space / EUMETSAT | high |
| **Rijkswaterstaat in-situ** (waterinfo.rws.nl / DDL) | point stations (Hoek v. Holland, IJmuiden, K13, Europlatform…) | decades, varies per station | ~real-time | `ddlpy` (Deltares), free, no key | low |

Notes:

- **Sentinel-3 directly is not practical** for a daily coastal mean: North Sea cloud
  gaps are severe, so you would rebuild a gap-filling analysis yourself — which is
  what the L4 products (OSTIA, ODYSSEA, MUR, CCI) already do *using* SLSTR as input.
  Use it only for cloud-free-day snapshots at 1 km.
- **Coastal accuracy**: all L4 analyses have effective feature resolution coarser
  than their grid, but 0.05°/0.02° resolve a 30 km strip far better than 0.25°
  OISST. Caveats: OSTIA/CMEMS give *foundation* SST (no diurnal cycle) vs OISST's
  daily bulk SST — anomalies comparable, absolute climatology shifts slightly; the
  Wadden Sea intertidal cells are unreliable in every satellite product; MUR has
  known nearshore artifacts. Keep climatology and NRT tail from the *same product
  family* to avoid steps.
- Old DMI/BSH regional North Sea products were folded into the CMEMS SST TAC (the
  ATL products above are their successors).

## Recommendation

**(a) Drop-in higher-resolution upgrade: CMEMS OSTIA REP + NRT.** Same concept as
OISST (daily, gap-free L4), 5× finer grid (~1,000 sea cells in the strip vs ~40),
full 1981→yesterday coverage with one free account and one Python package. The REP
archive is continuously extended (now through March 2026), so the NRT-sourced tail
is only ever ~4 months long before being replaced by reprocessed values — mirroring
the current OISST final+preliminary pattern.

**(b) Best long-term archive + NRT combo:** OSTIA REP (homogeneous 44-year
climatology) + OSTIA NRT (daily tail), optionally with **ODYSSEA ATL 0.02°** for
sharper coastal anomaly *maps* (2018+, anomalies vs the OSTIA climatology
regridded) and **Rijkswaterstaat station data via `ddlpy`** as in-situ ground truth.
If climate-grade homogeneity matters more than freshness, swap the climatology base
to ESA CCI v3/C3S (same CMEMS toolbox, product `010_024`, dataset
`C3S-GLO-SST-L4-REP-OBS-SST`).

## Access recipes

### 1. CMEMS / copernicusmarine (OSTIA, ODYSSEA, C3S mirror)

Free registration at data.marine.copernicus.eu; no volume quotas.
`pip install copernicusmarine`, then `copernicusmarine login` once (or env vars
`COPERNICUSMARINE_SERVICE_USERNAME/PASSWORD`).

```python
import copernicusmarine

# Full 1981-2026 archive for the box, one call (~300-400 MB netCDF)
copernicusmarine.subset(
    dataset_id="METOFFICE-GLO-SST-L4-REP-OBS-SST",   # OSTIA reprocessed, 0.05°
    variables=["analysed_sst"],
    minimum_longitude=3.0, maximum_longitude=7.3,
    minimum_latitude=51.3, maximum_latitude=53.9,
    start_datetime="1981-10-01", end_datetime="2026-03-31",
    output_filename="ostia_rep_nlcoast.nc",
)

# Or lazy/streaming — an xarray.Dataset backed by cloud Zarr; compute the
# spatial mean without downloading the grids:
ds = copernicusmarine.open_dataset(
    dataset_id="METOFFICE-GLO-SST-L4-NRT-OBS-SST-V2",  # NRT tail, ~1-day latency
    minimum_longitude=3.0, maximum_longitude=7.3,
    minimum_latitude=51.3, maximum_latitude=53.9,
)
daily_mean = (ds.analysed_sst - 273.15).mean(["latitude", "longitude"])
```

Other verified dataset_ids: ODYSSEA 0.02° NRT
`IFREMER-ATL-SST-L4-NRT-OBS_FULL_TIME_SERIE` (2018→now), Ifremer ATL REP
`cmems-IFREMER-ATL-SST-L4-REP-OBS_FULL_TIME_SERIE` (1982→2025-11), C3S/CCI
`C3S-GLO-SST-L4-REP-OBS-SST` (1982→2024-12) and `ESACCI-GLO-SST-L4-REP-OBS-SST`
(1980→2021). Sizes are trivial for the box: ~18 KB/day at 0.05° (≈6–7 MB/yr).
License: free with attribution (Copernicus).

### 2. NASA MUR 0.01° — zero-registration Zarr on AWS

```python
import xarray as xr
ds = xr.open_zarr("https://mur-sst.s3.us-west-2.amazonaws.com/zarr-v1",
                  consolidated=True)
box = ds.analysed_sst.sel(lat=slice(51.3, 53.9), lon=slice(3.0, 7.3))
```

2002→present; the AWS Zarr mirror lags some days — for the freshest days use
PO.DAAC OPeNDAP/Earthdata (free account), dataset `MUR-JPL-L4-GLOB-v4.1`. Great for
eye-candy maps; too short for a 40-year climatology, and treat cells within ~5 km
of the coast with suspicion.

### 3. Rijkswaterstaat in-situ (validation / true nearshore temps)

```python
# pip install ddlpy   (Deltares wrapper around RWS Waterwebservices/DDL, no key)
import ddlpy
locs = ddlpy.locations()
temp = locs[locs["Grootheid.Code"] == "T"]           # water temperature stations
hvh = temp[temp.index.str.contains("HOEKVHLD")]
df = ddlpy.measurements(hvh.iloc[0], "1990-01-01", "2026-07-14")
```

Station records vary; several coastal stations span multiple decades. This is
measured water temperature (bulk, at sensor depth) — the honest reference for how
well any satellite product does in the 30 km strip.

## Sources

[CMEMS OSTIA NRT](https://data.marine.copernicus.eu/product/SST_GLO_SST_L4_NRT_OBSERVATIONS_010_001/description) ·
[CMEMS OSTIA REP](https://data.marine.copernicus.eu/product/SST_GLO_SST_L4_REP_OBSERVATIONS_010_011/description) ·
[CMEMS ODYSSEA ATL NRT](https://data.marine.copernicus.eu/product/SST_ATL_SST_L4_NRT_OBSERVATIONS_010_025/description) ·
[CMEMS ATL REP](https://data.marine.copernicus.eu/product/SST_ATL_SST_L4_REP_OBSERVATIONS_010_026/description) ·
[CMEMS CCI/C3S mirror](https://data.marine.copernicus.eu/product/SST_GLO_SST_L4_REP_OBSERVATIONS_010_024/description) ·
[copernicusmarine subset docs](https://help.marine.copernicus.eu/en/articles/8283072-copernicus-marine-toolbox-api-subset) ·
[ESA SST CCI v3 at CEDA](https://catalogue.ceda.ac.uk/uuid/4a9654136a7148e39b7feb56f8bb02d2/) ·
[CCI v3 paper (Sci. Data)](https://www.nature.com/articles/s41597-024-03147-w) ·
[MUR on AWS Open Data](https://registry.opendata.aws/mur/) ·
[MUR at PO.DAAC](https://podaac.jpl.nasa.gov/dataset/MUR-JPL-L4-GLOB-v4.1) ·
[ddlpy (Deltares)](https://github.com/Deltares/ddlpy) ·
[Rijkswaterstaat waterdata](https://rijkswaterstaatdata.nl/waterdata/)
