"""Render the linear (non-polar) seasonal chart from the RWS station average.

Reads data/northsea_coastal_rws_daily.csv and writes
figures/northsea_line_rws.png -- the same data as make_plot_rws.py, on a linear
Jan->Dec x-axis instead of a polar angle.
"""

from __future__ import annotations

import pathlib

import pandas as pd

from line_plot import plot_line_sst

ROOT = pathlib.Path(__file__).resolve().parent.parent
CSV = ROOT / "data" / "northsea_coastal_rws_daily.csv"
FIG = ROOT / "figures"

SOURCE = ("Data: Rijkswaterstaat (waterinfo.rws.nl), daily-mean water "
          "temperature averaged over Dutch coastal stations")


def main() -> None:
    df = pd.read_csv(CSV, parse_dates=["date"])
    y0, y1 = df["date"].dt.year.min(), df["date"].dt.year.max()
    FIG.mkdir(exist_ok=True)

    daily = df[["date", "sst"]]

    plot_line_sst(
        daily,
        FIG / "northsea_line_rws.png",
        title=f"Dutch coastal water temperature (RWS stations) — {y0}–{y1}",
        source_note=SOURCE,
        clim_df=daily,
    )
    print(f"Wrote RWS line figure for {y0}-{y1} ({len(df)} daily rows)")


if __name__ == "__main__":
    main()
