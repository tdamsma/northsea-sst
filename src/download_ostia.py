"""Download CMEMS OSTIA SST (0.05 deg daily L4) for the Dutch coastal strip and
reduce it to a daily coastal-mean series -- the higher-resolution counterpart
of download_oisst.py (OISST).

Products (Copernicus Marine, free account required):
  * Reprocessed archive: METOFFICE-GLO-SST-L4-REP-OBS-SST   (1981-10 -> ~4 months ago)
  * Near-real-time tail: METOFFICE-GLO-SST-L4-NRT-OBS-SST-V2 (rolling -> yesterday)

One-time setup:
  1. Register (free): https://data.marine.copernicus.eu
  2. Log in once:  .venv/bin/copernicusmarine login
     (stores credentials in ~/.copernicusmarine)

The coastal cell selection is the same distance-to-coast rule as for OISST
(region.coastal_cell_mask, 30 km) -- on the 0.05 deg grid that is ~25x more sea
cells. The spatial mean is cos(lat)-weighted. Data are streamed lazily from the
CMEMS zarr store; nothing but the resulting CSV is stored locally.

Run:  python src/download_ostia.py
Output: data/northsea_coastal_ostia_daily.csv  (columns: date, sst, n_cells)
"""

from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd
import xarray as xr

from download_oisst import LAT_MIN, LAT_MAX, LON_MIN, LON_MAX
from region import coastal_cell_mask

REP_ID = "METOFFICE-GLO-SST-L4-REP-OBS-SST"
NRT_ID = "METOFFICE-GLO-SST-L4-NRT-OBS-SST-V2"

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_CSV = ROOT / "data" / "northsea_coastal_ostia_daily.csv"


def _open_box(dataset_id: str) -> xr.Dataset:
    import copernicusmarine

    return copernicusmarine.open_dataset(
        dataset_id=dataset_id,
        variables=["analysed_sst"],
        minimum_longitude=LON_MIN, maximum_longitude=LON_MAX,
        minimum_latitude=LAT_MIN, maximum_latitude=LAT_MAX,
    )


def _daily_mean(ds: xr.Dataset, start: pd.Timestamp | None) -> pd.DataFrame:
    """Coastal cos(lat)-weighted daily mean of analysed_sst (K -> degC)."""
    da = ds["analysed_sst"]
    if start is not None:
        da = da.sel(time=slice(start, None))
    if da.sizes.get("time", 0) == 0:
        return pd.DataFrame(columns=["date", "sst", "n_cells"])
    lat = da["latitude"].values
    lon = da["longitude"].values
    mask = coastal_cell_mask(lat, lon)  # 30 km strip on the 0.05 deg grid
    wlat = np.cos(np.deg2rad(lat))
    w = xr.DataArray((wlat[:, None] * np.ones_like(lon)[None, :]) * mask,
                     dims=("latitude", "longitude"),
                     coords={"latitude": lat, "longitude": lon})

    print(f"  streaming {da.sizes['time']} days x {int(mask.sum())} coastal cells...")
    da = da.load()  # box subset only; ~18 KB/day, so years stream in seconds
    valid = np.isfinite(da) & (w > 0)
    n_cells = valid.sum(dim=("latitude", "longitude"))
    daily = da.weighted(w.fillna(0)).mean(dim=("latitude", "longitude"), skipna=True)
    df = pd.DataFrame({
        "date": pd.to_datetime(daily["time"].values).normalize(),
        "sst": daily.values.astype(float) - 273.15,  # foundation SST, K -> degC
        "n_cells": n_cells.values.astype(int),
    })
    return df.dropna(subset=["sst"]).sort_values("date").reset_index(drop=True)


def main() -> int:
    try:
        import copernicusmarine  # noqa: F401
    except ImportError:
        print("copernicusmarine is not installed in this venv", file=sys.stderr)
        return 1

    cached = pd.read_csv(OUT_CSV, parse_dates=["date"]) if OUT_CSV.exists() else None
    start = None if cached is None else \
        cached["date"].max().normalize() + pd.Timedelta(days=1)

    frames = [] if cached is None else [cached]
    try:
        rep = _open_box(REP_ID)
        rep_end = pd.Timestamp(rep["analysed_sst"]["time"].max().values).normalize()
        if start is None or start <= rep_end:
            print(f"OSTIA reprocessed archive (-> {rep_end.date()}):")
            frames.append(_daily_mean(rep, start))
        nrt_start = max(filter(None, [start, rep_end + pd.Timedelta(days=1)]))
        nrt = _open_box(NRT_ID)
        print(f"OSTIA NRT tail (from {nrt_start.date()}):")
        frames.append(_daily_mean(nrt, nrt_start))
    except Exception as e:  # noqa: BLE001 - auth/network guidance for first run
        msg = str(e)
        if "credential" in msg.lower() or "login" in msg.lower() or "401" in msg:
            print("\nNot logged in to Copernicus Marine yet. One-time setup:\n"
                  "  1. Register (free): https://data.marine.copernicus.eu\n"
                  "  2. Run: .venv/bin/copernicusmarine login\n", file=sys.stderr)
            return 1
        raise

    df = (pd.concat(frames).drop_duplicates("date", keep="last")
          .sort_values("date").reset_index(drop=True))
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_CSV, index=False)
    print(f"Wrote {OUT_CSV}  ({len(df)} days, "
          f"{df['date'].min().date()} -> {df['date'].max().date()}, "
          f"{df['n_cells'].median():.0f} median coastal cells)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
