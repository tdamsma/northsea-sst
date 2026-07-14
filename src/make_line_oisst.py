"""Render the linear (non-polar) seasonal chart from the NOAA OISST series.

Reads data/northsea_coastal_oisst_daily.csv and writes
figures/northsea_line_oisst.png -- the same data as make_plot_oisst.py, on a
linear Jan->Dec x-axis instead of a polar angle.
"""

from __future__ import annotations

import pathlib

import pandas as pd

from line_plot import plot_line_sst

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

    plot_line_sst(
        daily,
        FIG / "northsea_line_oisst.png",
        title=f"Dutch North Sea coastal SST (OISST) — {y0}–{y1}",
        source_note=SOURCE,
        clim_df=daily,
    )
    print(f"Wrote OISST line figure for {y0}-{y1} ({len(df)} daily rows)")


if __name__ == "__main__":
    main()
