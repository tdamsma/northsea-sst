"""Render the polar seasonal chart from the CMEMS OSTIA coastal series.

Reads data/northsea_coastal_ostia_daily.csv (from download_ostia.py) and
writes figures/northsea_polar_ostia.png -- the same chart as the OISST one,
but from the 0.05 deg OSTIA analysis (~1,250 coastal cells instead of ~37).
"""

from __future__ import annotations

import pathlib

import pandas as pd

from polar_plot import plot_polar_sst

ROOT = pathlib.Path(__file__).resolve().parent.parent
CSV = ROOT / "data" / "northsea_coastal_ostia_daily.csv"
FIG = ROOT / "figures"

SOURCE = ("Data: Copernicus Marine OSTIA L4 (0.05° daily, REP + NRT), "
          "Dutch North Sea coastal spatial mean")


def main() -> None:
    df = pd.read_csv(CSV, parse_dates=["date"])
    y0, y1 = df["date"].dt.year.min(), df["date"].dt.year.max()
    FIG.mkdir(exist_ok=True)

    daily = df[["date", "sst"]]

    plot_polar_sst(
        daily,
        FIG / "northsea_polar_ostia.png",
        title=f"Dutch North Sea coastal SST (OSTIA) — {y0}–{y1}",
        source_note=SOURCE,
        clim_df=daily,
    )
    print(f"Wrote OSTIA polar figure for {y0}-{y1} ({len(df)} daily rows)")


if __name__ == "__main__":
    main()
