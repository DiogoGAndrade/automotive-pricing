"""Write the site's data files (site/data/*.json) from local aggregates.

Run after scripts 02 to 06.
"""

import json

import pandas as pd

from automotive_pricing import config, families, site_export
from automotive_pricing.ingest import rdw
from automotive_pricing.site_export import table, write_json

OUT = config.ROOT / "site" / "data"


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(config.TABLES / f"{name}.csv")


def retrieved(manifest: dict, prefix: str) -> str:
    """Latest retrieval date of the files under data/raw/<prefix>."""
    dates = [
        entry["retrieved_at"][:10]
        for path, entry in manifest["files"].items()
        if path.startswith(f"data/raw/{prefix}")
    ]
    if not dates:
        raise ValueError(f"No manifest entry for {prefix}")
    return max(dates)


def pricing_payload() -> dict:
    variants = read("pricing_variant_estimates")
    columns = [
        "make",
        "model_family",
        "src_description",
        "powertrain",
        "body",
        "engine_power_kw",
        "electric_nominal_power_kw",
        "kerb_mass_kg",
        "price_eur",
        "centre_eur",
        "lower_eur",
        "upper_eur",
    ]
    metric_columns = ["model", "mae_eur", "median_ae_eur", "mape", "r2_log"]
    hedonic = read("pricing_hedonic_ols")
    terms = {"np.log(engine_power_kw)": "power", "np.log(kerb_mass_kg)": "mass"}
    effects = hedonic[hedonic["term"].isin(terms)].assign(term=lambda f: f["term"].map(terms))
    inside = (variants["price_eur"] >= variants["lower_eur"]) & (
        variants["price_eur"] <= variants["upper_eur"]
    )
    subgroups = read("pricing_subgroup_errors")
    bands = subgroups[(subgroups["dimension"] == "price_band") & (subgroups["model"] == "boosting")]
    return {
        "variants": table(variants, columns, digits=6),
        "families": int(variants.groupby(["make", "model_family"]).ngroups),
        "shown_interval_coverage": round(float(inside.mean()), 3),
        "unseen_families": table(read("pricing_unseen_families"), metric_columns),
        "unseen_variants": table(read("pricing_unseen_variants"), metric_columns),
        "intervals": table(read("pricing_intervals"), ["model", "coverage", "median_width_eur"]),
        "price_bands": table(bands, ["value", "unique_rows", "median_ae_eur", "mape"]),
        "hedonic": table(
            effects, ["term", "coefficient", "ci_low", "ci_high", "observations", "r_squared"]
        ),
    }


def market_payload() -> dict:
    vehicles = pd.read_parquet(rdw.OUTPUT, columns=["year", "make", "model", "powertrain"])
    vehicles = families.assign(vehicles.astype({"make": str, "model": str, "powertrain": str}))
    counts = vehicles.groupby(site_export.CUBE).size().rename("registrations").reset_index()
    cube = site_export.fold_small(counts)
    if cube["registrations"].sum() != len(vehicles):
        raise AssertionError("Folding changed the number of registrations")

    flags = read("europe_registration_flags")
    flags = flags[["geo", "year", "flag"]].drop_duplicates()
    hicp = read("hicp_new_cars")
    return {
        "threshold": site_export.THRESHOLD,
        "nl": table(cube, [*site_export.CUBE, "registrations"]),
        "nl_concentration": table(
            read("nl_concentration"), ["year", "level", "hhi", "top5_share", "entities"]
        ),
        "europe": table(
            read("europe_powertrain_shares"),
            ["geo", "year", "powertrain", "registrations", "total", "share"],
        ),
        "europe_flags": table(flags, ["geo", "year", "flag"]),
        "fr_sdes": table(
            read("fr_powertrain_shares"),
            ["year", "powertrain", "registrations", "total", "share"],
        ),
        "hicp": table(hicp[hicp["unit"] == "INX_A_AVG"], ["geo", "year", "value"]),
        "reconciliation": table(
            read("reconciliation"), ["source", "geo", "year", "measure", "coverage_ratio"]
        ),
    }


def positioning_payload() -> dict:
    summary = json.loads((config.TABLES / "positioning_summary.json").read_text(encoding="utf-8"))
    panel = read("positioning_panel")
    return {
        "panel": table(
            panel,
            [
                "year",
                "powertrain",
                "size_band",
                "make",
                "model",
                "registrations",
                "share",
                "relative_price_lag",
            ],
        ),
        "estimates": table(
            read("positioning_estimates"),
            [
                "unit",
                "id",
                "specification",
                "coefficient",
                "ci_low",
                "ci_high",
                "observations",
                "r_squared",
            ],
        ),
        "summary": summary,
    }


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(config.MANIFEST.read_text(encoding="utf-8"))
    variants = pd.read_parquet(config.INTERIM / "ademe_variants.parquet", columns=["snapshot_date"])
    meta = {
        "ademe_data_updated": str(variants["snapshot_date"].iloc[0]),
        "rdw_retrieved": retrieved(manifest, "rdw"),
        "eurostat_retrieved": retrieved(manifest, "eurostat"),
        "sdes_retrieved": retrieved(manifest, "sdes"),
    }
    payloads = {
        "meta": meta,
        "pricing": pricing_payload(),
        "market": market_payload(),
        "positioning": positioning_payload(),
    }
    for name, payload in payloads.items():
        path = OUT / f"{name}.json"
        write_json(path, payload)
        print(f"{path.relative_to(config.ROOT)}  {path.stat().st_size / 1024:,.0f} KB")
