"""SDES (France): new road-vehicle registrations by commune, fuel and user status.

The file is wide, with one count column per year. Rows are aggregates, not vehicles,
and there is no make or model field. Only passenger cars (GROUPE = VP) are requested.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .. import config, download, powertrain

RAW_PATH = config.RAW / "sdes" / "new_vp_by_commune.csv"
OUTPUT = config.INTERIM / "fr_registrations_powertrain.parquet"


def download_raw(*, overwrite: bool = False) -> None:
    cfg = config.sources()["sdes"]
    download.fetch(
        f"{cfg['base_url']}/{cfg['datafile_rid']}/csv",
        RAW_PATH,
        {
            "millesime": cfg["millesime"],
            "withColumnName": "true",
            "withColumnDescription": "false",
            "withColumnUnit": "false",
            "GROUPE": "eq:VP",
        },
        overwrite=overwrite,
        extra={"dataset_id": cfg["datafile_rid"], "millesime": cfg["millesime"]},
    )


def aggregate(path: Path, years: range, chunksize: int = 200_000) -> pd.DataFrame:
    """Sum counts by fuel and year, reading the file in chunks."""
    year_columns = [f"IMMAT_{y}" for y in years]
    totals = []
    reader = pd.read_csv(
        path,
        sep=";",
        usecols=["CARBURANT", "GROUPE", *year_columns],
        dtype={"CARBURANT": "string", "GROUPE": "string"},
        chunksize=chunksize,
    )
    for chunk in reader:
        if not chunk["GROUPE"].eq("VP").all():
            raise ValueError("Unexpected vehicle group in the VP extract")
        counts = chunk[year_columns].apply(pd.to_numeric, errors="raise")
        totals.append(counts.groupby(chunk["CARBURANT"].fillna("missing")).sum(min_count=1))
    summed = pd.concat(totals).groupby(level=0).sum(min_count=1)
    long = summed.reset_index().melt(
        id_vars="CARBURANT", var_name="year", value_name="registrations"
    )
    long["year"] = long["year"].str.removeprefix("IMMAT_").astype(int)
    long = long.rename(columns={"CARBURANT": "src_fuel"})
    long["powertrain"] = long["src_fuel"].map(powertrain.from_sdes)
    long["country"] = "FR"
    return long


def build() -> pd.DataFrame:
    config.ensure_dirs()
    study = config.sources()["study"]
    out = aggregate(RAW_PATH, range(study["first_year"], study["last_full_year"] + 1))
    out.to_parquet(OUTPUT, index=False)
    return out
