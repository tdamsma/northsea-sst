"""Render the polar seasonal chart from the RWS in-situ station average.

Reads data/northsea_coastal_rws_daily.csv (from download_rws.py) and writes
figures/northsea_polar_rws.png -- the same chart as the OISST one, but from
measured water temperatures averaged over the coastal stations.
"""

from __future__ import annotations

import pathlib

import pandas as pd

from polar_plot import plot_polar_sst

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

    plot_polar_sst(
        daily,
        FIG / "northsea_polar_rws.png",
        title=f"Dutch coastal water temperature (RWS stations) — {y0}–{y1}",
        source_note=SOURCE,
        clim_df=daily,
    )
    print(f"Wrote RWS polar figure for {y0}-{y1} ({len(df)} daily rows)")


if __name__ == "__main__":
    main()
