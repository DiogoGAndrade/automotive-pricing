"""Pricing baselines (ADEME). Protocol: docs/evaluation_protocol.md, part A."""

import warnings

import pandas as pd

from automotive_pricing import config, figures, pricing
from automotive_pricing.ingest import ademe


def write(frame: pd.DataFrame, name: str, index: bool = True) -> None:
    frame.to_csv(
        config.TABLES / f"{name}.csv", index=index, lineterminator="\n", float_format="%.6g"
    )


if __name__ == "__main__":
    config.ensure_dirs()
    # Folds where a sparse electric-only column has no value are expected.
    warnings.filterwarnings("ignore", message="Skipping features without any observed values")
    variants = pd.read_parquet(ademe.OUTPUT)
    data = pricing.prepare(variants)
    source = (
        "Source: ADEME Car Labelling, Licence Ouverte; snapshot "
        f"{variants['snapshot_date'].iloc[0]}. {len(data)} distinct variant-price rows."
    )

    primary = pricing.evaluate(data, "group_family")
    write(primary.summary, "pricing_unseen_families")
    write(primary.per_repeat, "pricing_unseen_families_by_repeat", index=False)
    write(primary.intervals, "pricing_intervals")
    # One out-of-family estimate per variant (first repeat), for the application.
    first = primary.interval_rows.query("model == 'boosting' and repeat == 0").set_index("row")
    labelled = data[["make", "model_family", "src_description", "powertrain", "body"]].join(
        data[["engine_power_kw", "electric_nominal_power_kw", "kerb_mass_kg", "price_eur"]]
    )
    labelled = labelled.join(first[["centre_eur", "lower_eur", "upper_eur"]])
    write(labelled, "pricing_variant_estimates", index=False)
    write(
        pricing.subgroup_errors(data, primary.predictions),
        "pricing_subgroup_errors",
        index=False,
    )

    secondary = pricing.evaluate(data, "group_description", with_intervals=False)
    write(secondary.summary, "pricing_unseen_variants")

    fit, subset = pricing.hedonic_association(data)
    table = pd.DataFrame(
        {
            "coefficient": fit.params,
            "std_error": fit.bse,
            "ci_low": fit.conf_int()[0],
            "ci_high": fit.conf_int()[1],
        }
    )
    table = table[~table.index.str.startswith("C(make)")]
    table["observations"] = int(fit.nobs)
    table["r_squared"] = fit.rsquared
    table["families"] = subset["group_family"].nunique()
    write(table.rename_axis("term"), "pricing_hedonic_ols")

    boosting = primary.predictions.query("model == 'boosting' and repeat == 0").set_index("row")
    figures.predicted_vs_actual(data["price_eur"], boosting["pred"].reindex(data.index), source)
    figures.model_errors(primary.summary, source)

    columns = ["mae_eur", "median_ae_eur", "mape", "rmse_log", "r2_log", "r2_eur"]
    print("Unseen model families\n", primary.summary[columns].round(3).to_string())
    print("Unseen variants\n", secondary.summary[columns].round(3).to_string())
    print(primary.intervals.round(3).to_string())
    print(table.head(8).round(3).to_string())
