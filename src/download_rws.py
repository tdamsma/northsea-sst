"""Download Rijkswaterstaat in-situ daily-mean water temperature for the Dutch
North Sea coastal stations and reduce it to one daily station-average series.

Source: RWS Waterwebservices (waterinfo.rws.nl) via the ddlpy package, product
"Etmaalgemiddelde Temperatuur in Oppervlaktewater" (daily mean, °C), so one
value per station per day -- no resampling needed on our side.

Per-station records are cached in data/rws/<code>.csv and only extended (from
the last cached date to today) on re-runs.

Run:  python src/download_rws.py
Output: data/northsea_coastal_rws_daily.csv  (columns: date, sst, n_stations)
"""

from __future__ import annotations

import pathlib

import ddlpy
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "data" / "rws"
OUT_CSV = ROOT / "data" / "northsea_coastal_rws_daily.csv"

# Maritime stations along the Dutch North Sea coast with the daily-mean water
# temperature product. Rivers, lakes and estuary stations are excluded.
STATIONS = [
    "hoekvanholland",
    "noordwijk.meetpost",
    "ijmuiden.buitenhaven",
    "denhelder.veersteiger",
    "eierlandsegat",
    "schiermonnikoog.noord",
    "goeree.lichteiland",
    "europlatform",
    "k13a",
]
PRODUCT = "Etmaalgemiddelde Temperatuur in Oppervlaktewater"
START = "1975-01-01"  # before any station record; empty early chunks are cheap


def _station_rows() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(daily-mean product rows, raw continuous product rows) per station.

    The validated daily-mean product ("Etmaalgemiddelde") lags 1-2 years
    behind; the raw product runs to today, so it supplies the recent tail,
    averaged to daily values on our side.
    """
    locs = ddlpy.locations()
    t = locs[(locs["Grootheid.Code"] == "T") & (locs["Compartiment.Code"] == "OW")]
    daily = t[t["Parameter_Wat_Omschrijving"].str.startswith(PRODUCT)]
    raw = t[t["Parameter_Wat_Omschrijving"].str.fullmatch(
        r"Temperatuur in Oppervlaktewater in oC")]
    return daily, raw


def _fetch(row: pd.Series, start: str, end: str) -> pd.DataFrame:
    """One station's daily means as a (date, temp) frame, QC-filtered."""
    df = ddlpy.measurements(row, start, end)
    if df is None or len(df) == 0:
        return pd.DataFrame(columns=["date", "temp"])
    out = pd.DataFrame({
        "date": pd.to_datetime(df.index).tz_localize(None).normalize(),
        "temp": pd.to_numeric(df["Meetwaarde.Waarde_Numeriek"], errors="coerce"),
    })
    out = out[(out["temp"] > -2.5) & (out["temp"] < 35.0)]  # drops 999999 etc.
    return out.groupby("date", as_index=False)["temp"].mean()


def update_station(code: str, daily_rows: pd.DataFrame, raw_rows: pd.DataFrame,
                   today: pd.Timestamp) -> pd.DataFrame:
    """Load the station cache and extend it to today; returns the full record.

    Extension is two-stage: the validated daily-mean product first, then the
    raw continuous product (daily-averaged here) for dates it does not cover.
    """
    f = CACHE_DIR / f"{code}.csv"
    cached = pd.read_csv(f, parse_dates=["date"]) if f.exists() else None
    start = pd.Timestamp(START) if cached is None or cached.empty else \
        cached["date"].max() + pd.Timedelta(days=1)
    parts = [cached] if cached is not None else []
    fresh_days = 0
    for rows in (daily_rows, raw_rows):
        if start > today:
            break
        sel = rows[rows.index == code]
        if sel.empty:
            continue
        got = _fetch(sel.iloc[0], start.strftime("%Y-%m-%d"),
                     today.strftime("%Y-%m-%d"))
        if len(got):
            parts.append(got)
            fresh_days += len(got)
            start = got["date"].max() + pd.Timedelta(days=1)
    if not parts:
        print(f"  {code}: no data, skipped")
        return pd.DataFrame(columns=["date", "temp"])
    full = (pd.concat(parts).dropna().drop_duplicates("date")
            .sort_values("date").reset_index(drop=True))
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    full.to_csv(f, index=False)
    span = f"{full['date'].min().date()} -> {full['date'].max().date()}" \
        if len(full) else "empty"
    print(f"  {code}: +{fresh_days} new, {len(full)} days total ({span})")
    return full


def main() -> int:
    print(f"Updating {len(STATIONS)} RWS coastal stations -> {CACHE_DIR}")
    daily_rows, raw_rows = _station_rows()
    today = pd.Timestamp.today().normalize()
    per_station = []
    for code in STATIONS:
        df = update_station(code, daily_rows, raw_rows, today)
        if len(df):
            per_station.append(df.set_index("date")["temp"].rename(code))
    wide = pd.concat(per_station, axis=1).sort_index()
    out = pd.DataFrame({
        "date": wide.index,
        "sst": wide.mean(axis=1, skipna=True).to_numpy(),
        "n_stations": wide.notna().sum(axis=1).to_numpy(),
    }).dropna(subset=["sst"])
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT_CSV, index=False)
    print(f"Wrote {OUT_CSV}  ({len(out)} days, "
          f"{out['date'].min().date()} -> {out['date'].max().date()}, "
          f"median {out['n_stations'].median():.0f} stations/day)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
