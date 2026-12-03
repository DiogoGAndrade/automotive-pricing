"""Relative price and registration share (Netherlands). Protocol parts C and D.

The headline unit is the model family; the raw commercial name is reported next to it.
"""

import json

import pandas as pd

from automotive_pricing import config, families, figures, positioning
from automotive_pricing.ingest import rdw

SOURCE = "Source: RDW open data (CC0). Association only; size bands are a constructed proxy."
# Makes whose commercial names are engine designations.
DESIGNATION_MAKES = ("BMW", "MERCEDES-BENZ", "LEXUS")
FAMILY = "model family"
RAW = "commercial name"


def write(frame: pd.DataFrame, name: str) -> None:
    frame.to_csv(
        config.TABLES / f"{name}.csv", index=False, lineterminator="\n", float_format="%.6g"
    )


def analyse(vehicles: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    cells = positioning.model_cells(vehicles)
    measured = positioning.add_segment_measures(cells)
    panel = positioning.lagged_panel(measured)
    estimates = positioning.robustness(panel, DESIGNATION_MAKES)

    analysed = measured["relative_price"].notna()
    same_year = measured[analysed]
    after_first = measured[measured["year"] > measured["year"].min()]
    summary = {
        "model_cells": len(measured),
        "analysable_cells": int(analysed.sum()),
        "registrations_in_cells": int(measured["registrations"].sum()),
        "registrations_analysable_share": round(
            float(measured.loc[analysed, "registrations"].sum() / measured["registrations"].sum()),
            4,
        ),
        "registrations_without_size_band_or_dropped": int(
            len(vehicles) - measured["registrations"].sum()
        ),
        "lagged_panel_rows": len(panel),
        "lagged_panel_models": int(panel.groupby(positioning.ENTITY).ngroups),
        "lagged_panel_registration_share": round(
            float(panel["registrations"].sum() / after_first["registrations"].sum()), 4
        ),
        "launch_year_rows": int(panel["lag_is_launch"].sum()),
        "segment_proxy": positioning.segment_proxy_check(measured),
        "spearman_within_segment": {
            "lagged_price": positioning.within_segment_spearman(panel, "relative_price_lag"),
            "same_year_price_descriptive_only": positioning.within_segment_spearman(
                same_year, "relative_price"
            ),
        },
        **positioning.verdict(estimates),
    }
    return measured, panel, estimates, summary


if __name__ == "__main__":
    config.ensure_dirs()
    vehicles = families.assign(pd.read_parquet(rdw.OUTPUT))

    measured, panel, estimates, summary = analyse(vehicles.assign(model=vehicles["family"]))
    _, _, raw_estimates, raw_summary = analyse(vehicles)

    write(
        pd.concat([estimates.assign(unit=FAMILY), raw_estimates.assign(unit=RAW)]),
        "positioning_estimates",
    )
    (config.TABLES / "positioning_summary.json").write_text(
        json.dumps({FAMILY: summary, RAW: raw_summary}, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    # Who is left out of the analysis?
    analysed = measured["relative_price"].notna()
    comparison = measured.assign(group=analysed.map({True: "analysed", False: "excluded"}))
    comparison = comparison.groupby("group").apply(
        lambda g: pd.Series(
            {
                "cells": len(g),
                "registrations": g["registrations"].sum(),
                "median_model_price_eur": g["model_price_eur"].median(),
                "median_mass_kg": g["mass_kg"].median(),
                "bev_registration_share": g.loc[g["powertrain"] == "BEV", "registrations"].sum()
                / g["registrations"].sum(),
            }
        ),
        include_groups=False,
    )
    write(comparison.reset_index(), "positioning_analysed_vs_excluded")
    write(measured[analysed].drop(columns=["eligible"]), "positioning_model_cells")
    write(
        panel[
            [
                "year",
                "powertrain",
                "size_band",
                "make",
                "model",
                "registrations",
                "share",
                "relative_price_lag",
            ]
        ],
        "positioning_panel",
    )

    figures.positioning_scatter(panel, SOURCE)
    print(json.dumps(summary, indent=2))
    columns = ["id", "coefficient", "ci_low", "ci_high", "observations", "r_squared"]
    print("MODEL FAMILY\n", estimates[columns].round(3).to_string(index=False))
    print("COMMERCIAL NAME\n", raw_estimates[columns].round(3).to_string(index=False))
    print(raw_summary["verdict"], raw_summary["failing"])
