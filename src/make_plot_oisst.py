"""Render the polar seasonal SST chart from the real OISST coastal time series.

Reads data/northsea_coastal_oisst_daily.csv (from download_oisst.py) and writes
figures/northsea_polar_oisst.png -- one line per year, daily values.
"""

from __future__ import annotations

import pathlib

import pandas as pd

from polar_plot import plot_polar_sst

ROOT = pathlib.Path(__file__).resolve().parent.parent
CSV = ROOT / "data" / "northsea_coastal_oisst_daily.csv"
FIG = ROOT / "figures"

SOURCE = ("Data: NOAA OISST v2.1 (0.25° daily), Dutch North Sea coastal "
          "spatial mean")


def main() -> None:
    df = pd.read_csv(CSV, parse_dates=["date"])
    y0, y1 = df["date"].dt.year.min(), df["date"].dt.year.max()
    FIG.mkdir(exist_ok=True)

    daily = df[["date", "sst"]]

    plot_polar_sst(
        daily,
        FIG / "northsea_polar_oisst.png",
        title=f"Dutch North Sea coastal SST (OISST) — {y0}–{y1}",
        source_note=SOURCE,
        clim_df=daily,
    )
    print(f"Wrote daily polar figure for {y0}-{y1} ({len(df)} daily rows)")


if __name__ == "__main__":
    main()
