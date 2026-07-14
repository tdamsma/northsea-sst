"""Download NOAA OISST v2.1 daily SST for the Dutch North Sea coastal region
and reduce it to a single daily regional-mean time series.

Source: NOAA CoastWatch ERDDAP griddap, dataset ``ncdcOisst21Agg_LonPM180``
(OISST v2.1, 0.25 deg, daily, units degree_C, land masked as NaN, 1981-09 -> present).

Strategy (per data-source research):
  * The full 44-year bbox series in ONE request times out on ERDDAP, so we fetch
    per-year .nc chunks over the bounding box (~0.3 MB / ~20 s each, restartable).
  * We then AND a coast-hugging coastal polygon mask with the ocean mask
    (finite SST) so the mean reflects the Dutch coastal strip, not the open
    central North Sea wedge that a plain rectangle would include.
  * The daily spatial mean (area-weighted by cos(lat)) is written to CSV.

Run:  python src/download_oisst.py
Output: data/northsea_coastal_oisst_daily.csv  (columns: date, sst, n_cells)
"""

from __future__ import annotations

import pathlib
import sys
import time
import urllib.request

import numpy as np
import pandas as pd
import xarray as xr

from region import coastal_cell_mask

# --- Region: Dutch North Sea coastal -------------------------------------
# Bounding box for the gridded subset. The coastal cell selection itself is the
# distance-to-coast rule in region.coastal_cell_mask (includes all nearshore
# cells), AND-ed with finite SST (ocean).
LAT_MIN, LAT_MAX = 51.30, 53.85
LON_MIN, LON_MAX = 3.00, 7.30

BASE = "https://coastwatch.pfeg.noaa.gov/erddap/griddap/ncdcOisst21Agg_LonPM180.nc"
# NCEI serves the near-real-time PRELIMINARY daily files (~1-2 day lag) that fill
# the ~2-week gap left by the ERDDAP "final" aggregate. Global 0.25° .nc files.
NCEI = ("https://www.ncei.noaa.gov/data/"
        "sea-surface-temperature-optimum-interpolation/v2.1/access/avhrr")
YEAR_START = 1981
YEAR_END = 2026  # inclusive; current year is partial (final aggregate)

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
OUT_CSV = ROOT / "data" / "northsea_coastal_oisst_daily.csv"


def _erddap_url(year: int) -> str:
    """Build a per-year bbox griddap .nc request URL.

    Axis order is sst[time][zlev][lat][lon]; %5B=[ %5D=] ; [start:stride:stop].
    """
    # OISST v2.1 starts 1981-09-01; a full-year request for 1981 404s.
    start = f"{year}-09-01" if year == 1981 else f"{year}-01-01"
    # The current/partial year has no Dec 31 yet; asking past the last available
    # timestep 404s, so cap the stop at ERDDAP's (last) for the final year.
    stop = "last" if year >= YEAR_END else f"{year}-12-31"
    q = (
        f"?sst%5B({start}):1:({stop})%5D"
        f"%5B(0.0)%5D"
        f"%5B({LAT_MIN}):1:({LAT_MAX})%5D"
        f"%5B({LON_MIN}):1:({LON_MAX})%5D"
    )
    return BASE + q


def download_years(year_start: int = YEAR_START, year_end: int = YEAR_END) -> list[pathlib.Path]:
    """Fetch each year's bbox .nc (skip files already on disk). Returns the paths."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    paths: list[pathlib.Path] = []
    for yr in range(year_start, year_end + 1):
        f = RAW_DIR / f"oisst_{yr}.nc"
        if f.exists() and f.stat().st_size > 0:
            paths.append(f)
            continue
        url = _erddap_url(yr)
        for attempt in range(1, 4):
            try:
                t0 = time.time()
                tmp = f.with_suffix(".nc.part")
                urllib.request.urlretrieve(url, tmp)
                tmp.rename(f)
                print(f"  {yr}: {f.stat().st_size/1024:.0f} KB in {time.time()-t0:.0f}s",
                      flush=True)
                paths.append(f)
                break
            except Exception as e:  # noqa: BLE001 - network flakiness, retry
                print(f"  {yr}: attempt {attempt} failed ({e}); retrying...", flush=True)
                time.sleep(5 * attempt)
        else:
            print(f"  {yr}: FAILED after 3 attempts, skipping", flush=True)
    return paths


def download_nrt_days(start: str, end: str) -> list[pathlib.Path]:
    """Download NCEI daily OISST files (final if present, else preliminary).

    Fills the recent gap the ERDDAP final aggregate leaves. Dates past what NCEI
    has simply 404 on both variants and are skipped, so this self-limits to the
    latest available day.
    """
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    paths: list[pathlib.Path] = []
    for d in pd.date_range(start, end, freq="D"):
        ymd, ym = d.strftime("%Y%m%d"), d.strftime("%Y%m")
        f = RAW_DIR / f"oisst_day_{ymd}.nc"
        if f.exists() and f.stat().st_size > 0:
            paths.append(f)
            continue
        for suffix in ("", "_preliminary"):  # prefer final over preliminary
            url = f"{NCEI}/{ym}/oisst-avhrr-v02r01.{ymd}{suffix}.nc"
            try:
                tmp = f.with_suffix(".nc.part")
                urllib.request.urlretrieve(url, tmp)
                tmp.rename(f)
                kind = "final" if suffix == "" else "prelim"
                print(f"  {ymd}: {kind} {f.stat().st_size/1024:.0f} KB", flush=True)
                paths.append(f)
                break
            except Exception:  # noqa: BLE001 - try the other variant / skip
                continue
    return paths


def build_daily_mean(year_paths: list[pathlib.Path],
                     day_paths: list[pathlib.Path] | None = None) -> pd.DataFrame:
    """Open year files (+ optional NRT day files), apply the coastal+ocean mask,
    and take the cos(lat)-weighted daily spatial mean."""
    # Open each year eagerly and concat (avoids the dask dependency of
    # open_mfdataset; the full bbox series is only ~14 MB so it fits in memory).
    das = []
    for p in year_paths:
        with xr.open_dataset(p) as yds:
            das.append(yds["sst"].squeeze(drop=True).load())
    sst = xr.concat(das, dim="time").sortby("time")  # drop length-1 zlev

    lat = sst["latitude"].values
    lon = sst["longitude"].values

    # Append near-real-time daily files, reindexed onto the year grid (their edge
    # cells differ slightly from ERDDAP's), skipping any already-covered dates.
    if day_paths:
        last = pd.Timestamp(sst["time"].max().values).normalize()
        dd = []
        for p in day_paths:
            d0 = pd.Timestamp(p.stem.split("_")[-1])  # oisst_day_YYYYMMDD
            if d0.normalize() <= last:
                continue  # already covered by the ERDDAP final series
            with xr.open_dataset(p) as nds:
                da = (nds["sst"]
                      .isel(time=0, zlev=0, drop=True)
                      .sel(lat=slice(lat.min() - 0.01, lat.max() + 0.01),
                           lon=slice(lon.min() - 0.01, lon.max() + 0.01))
                      .rename({"lat": "latitude", "lon": "longitude"})
                      .reindex(latitude=lat, longitude=lon))
                dd.append(da.load().expand_dims(time=[d0]))
        if dd:
            sst_day = xr.concat(dd, dim="time").sortby("time")
            sst = xr.concat([sst, sst_day], dim="time").sortby("time")

    coastal = coastal_cell_mask(lat, lon)  # (lat, lon) bool, distance-to-coast

    # Area weights ~ cos(lat), broadcast over lon, zeroed outside the polygon.
    wlat = np.cos(np.deg2rad(lat))
    weights2d = (wlat[:, None] * np.ones_like(lon)[None, :]) * coastal
    w = xr.DataArray(weights2d, dims=("latitude", "longitude"),
                     coords={"latitude": lat, "longitude": lon})

    # Ocean cells only (finite SST). weighted().mean(skipna) handles the NaN land
    # mask, but we also want n_cells (finite & inside) per timestep for QA.
    valid = np.isfinite(sst) & (w > 0)
    n_cells = valid.sum(dim=("latitude", "longitude"))

    daily = sst.weighted(w.fillna(0)).mean(dim=("latitude", "longitude"), skipna=True)

    df = pd.DataFrame({
        "date": pd.to_datetime(daily["time"].values).normalize(),
        "sst": daily.values.astype(float),
        "n_cells": n_cells.values.astype(int),
    })
    df = df.dropna(subset=["sst"]).sort_values("date").reset_index(drop=True)
    return df


def main() -> int:
    print(f"Downloading OISST {YEAR_START}-{YEAR_END} bbox "
          f"[{LAT_MIN},{LAT_MAX}]x[{LON_MIN},{LON_MAX}] -> {RAW_DIR}")
    year_paths = download_years()
    if not year_paths:
        print("No data files available; aborting.", file=sys.stderr)
        return 1
    today = pd.Timestamp.today().normalize()
    print(f"Fetching near-real-time daily files {YEAR_END}-06-20 .. {today.date()}...")
    day_paths = download_nrt_days(f"{YEAR_END}-06-20", today.strftime("%Y-%m-%d"))
    print(f"Reducing {len(year_paths)} year + {len(day_paths)} NRT files "
          f"to daily coastal mean...")
    df = build_daily_mean(year_paths, day_paths)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_CSV, index=False)
    print(f"Wrote {OUT_CSV}  ({len(df)} days, "
          f"{df['date'].min().date()} -> {df['date'].max().date()}, "
          f"{df['n_cells'].median():.0f} median coastal cells, "
          f"SST {df['sst'].min():.1f}-{df['sst'].max():.1f} degC)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
