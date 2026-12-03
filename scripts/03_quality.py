"""Data-quality tables for the pricing and registration datasets."""

import json

import pandas as pd

from automotive_pricing import config, figures, pricing
from automotive_pricing.ingest import ademe, rdw

ADEME_SOURCE = (
    "Source: ADEME Car Labelling, Licence Ouverte; snapshot {date}. List-price basis undocumented."
)


def coverage(frame: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "non_missing": frame.notna().sum(),
            "missing_share": frame.isna().mean().round(4),
            "distinct": frame.nunique(),
        }
    ).rename_axis("column")


def write(frame: pd.DataFrame, name: str, index: bool = True) -> None:
    frame.to_csv(config.TABLES / f"{name}.csv", index=index, lineterminator="\n")


if __name__ == "__main__":
    config.ensure_dirs()

    variants = pd.read_parquet(ademe.OUTPUT)
    unique = pricing.prepare(variants)
    write(coverage(variants), "ademe_coverage")
    makes = variants.groupby("make").agg(
        rows=("price_eur", "size"),
        model_families=("model_family", "nunique"),
        median_price_eur=("price_eur", "median"),
    )
    write(makes.sort_values("rows", ascending=False), "ademe_makes")
    by_power = unique.groupby("powertrain")["price_eur"].describe().round(0)
    write(by_power, "ademe_price_by_powertrain")
    by_body = unique.groupby("body")["price_eur"].describe().round(0)
    write(by_body, "ademe_price_by_body")
    numeric = ["price_eur", "engine_power_kw", "kerb_mass_kg", "displacement_cc", "co2_g_km"]
    write(unique[numeric].corr(method="spearman").round(3), "ademe_spearman")
    profile = {
        "rows": len(variants),
        "exact_duplicate_rows": int(variants.drop(columns=["snapshot_date"]).duplicated().sum()),
        "unique_feature_price_rows": len(unique),
        "makes": int(variants["make"].nunique()),
        "model_families": int(unique["group_family"].nunique()),
        "largest_make_row_share": round(float(makes["rows"].max() / len(variants)), 4),
        "price_min": float(variants["price_eur"].min()),
        "price_median_rows": float(variants["price_eur"].median()),
        "price_median_unique": float(unique["price_eur"].median()),
        "price_max": float(variants["price_eur"].max()),
        "snapshot_date": variants["snapshot_date"].iloc[0],
    }
    source = ADEME_SOURCE.format(date=profile["snapshot_date"])
    figures.price_distribution(unique, source)
    figures.price_vs_power(unique, source)

    dutch = pd.read_parquet(rdw.OUTPUT)
    yearly = dutch.groupby("year").agg(
        vehicles=("month", "size"),
        with_price=("catalogue_price_eur", "count"),
        with_type_approval=("type_approval", "count"),
        with_length=("length_cm", "count"),
        exported=("export_indicator", lambda s: int((s == "Ja").sum())),
    )
    yearly["unknown_powertrain"] = dutch[dutch["powertrain"] == "Unknown"].groupby("year").size()
    write(yearly.fillna(0).astype(int), "nl_yearly_coverage")
    # Minimum and maximum are single vehicles, so they are not written out.
    price = dutch.groupby("year")["catalogue_price_eur"].describe()
    price = price.drop(columns=["min", "max"]).round(0)
    write(price, "nl_price_by_year")
    write(dutch["body"].astype(str).value_counts().head(12).to_frame(), "nl_body_types")
    profile["nl_vehicles"] = len(dutch)
    profile["nl_price_missing_share"] = round(float(dutch["catalogue_price_eur"].isna().mean()), 5)
    profile["nl_price_below_5000_or_above_1m"] = int(
        ((dutch["catalogue_price_eur"] < 5000) | (dutch["catalogue_price_eur"] > 1_000_000)).sum()
    )
    (config.TABLES / "quality_profile.json").write_text(
        json.dumps(profile, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(profile, indent=2))
    print(yearly.to_string())
    print(price.to_string())
