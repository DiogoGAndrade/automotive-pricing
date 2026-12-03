"""Join feasibility: name linkage between price lists, and an audit of structured keys.

The ADEME (France) and RDW (Netherlands) lists are linked only to measure how well names
would join. Their prices belong to different markets and tax systems and are never mixed
into an analysis.
"""

import json

import pandas as pd

from automotive_pricing import config, linkage
from automotive_pricing.ingest import ademe, rdw


def write(frame: pd.DataFrame, name: str, index: bool = False) -> None:
    frame.to_csv(
        config.TABLES / f"{name}.csv", index=index, lineterminator="\n", float_format="%.6g"
    )


if __name__ == "__main__":
    config.ensure_dirs()
    last = config.sources()["study"]["last_full_year"]
    french = pd.read_parquet(ademe.OUTPUT)
    dutch = pd.read_parquet(rdw.OUTPUT)
    dutch = dutch.astype({"make": str, "model": str, "powertrain": str})
    recent = dutch[dutch["year"] == last]

    left = (
        recent.groupby(["make", "model"])
        .agg(
            registrations=("year", "size"),
            nl_median_price_eur=("catalogue_price_eur", "median"),
            median_mass_kg=("kerb_mass_kg", "median"),
            bev_share=("powertrain", lambda s: float((s == "BEV").mean())),
        )
        .reset_index()
    )
    aliases = pd.read_csv(config.ROOT / "configs" / "model_aliases.csv")
    linked = linkage.link_models(left, french, aliases)
    write(linkage.summarise(linked), "linkage_summary", index=True)
    write(linkage.review_sample(linked), "linkage_review_sample")

    linked["accepted"] = linked["status"].isin(linkage.ACCEPTED)
    balance = linked.groupby("accepted").apply(
        lambda g: pd.Series(
            {
                "models": len(g),
                "registrations": g["registrations"].sum(),
                "median_price_eur_nl": g["nl_median_price_eur"].median(),
                "median_mass_kg": g["median_mass_kg"].median(),
                "bev_registration_share": (g["bev_share"] * g["registrations"]).sum()
                / g["registrations"].sum(),
            }
        ),
        include_groups=False,
    )
    write(balance.reset_index(), "linkage_matched_vs_unmatched")

    french_price = french.groupby(["make", "model"])["price_eur"].median().rename("fr_price")
    both = linked[linked["accepted"]].join(french_price, on=["make", "matched_model"])
    ratio = (both["nl_median_price_eur"] / both["fr_price"]).dropna()

    ademe_keys = french[["make", "model"]].drop_duplicates().reset_index(drop=True)
    reverse = linkage.link_models(ademe_keys, dutch[["make", "model"]])

    keys = dutch.dropna(subset=["type_approval", "variant", "version"]).copy()
    keys["make_model"] = keys["make"] + " " + keys["model"]
    audits = [
        linkage.key_collisions(dutch, ["type_approval"], "model"),
        linkage.key_collisions(dutch, ["type_approval", "variant", "version"], "model"),
        linkage.key_collisions(
            keys, ["year", "type_approval", "variant", "version"], "catalogue_price_eur"
        ),
    ]
    audits[0]["attribute"] = audits[1]["attribute"] = "commercial model name"
    audits[2]["attribute"] = "catalogue price"
    write(pd.DataFrame(audits), "linkage_key_audit")

    # How fixed is the catalogue price under one structured key and year?
    grouped = keys.dropna(subset=["catalogue_price_eur"]).groupby(
        ["year", "type_approval", "variant", "version"]
    )["catalogue_price_eur"]
    spread = grouped.agg(["size", "median", "min", "max"])
    spread = spread[spread["size"] >= 5]
    relative_range = (spread["max"] - spread["min"]) / spread["median"]

    summary = {
        "nl_year": last,
        "keys_with_5plus_vehicles": len(spread),
        "price_range_over_median_within_key_quantiles": {
            str(q): round(float(relative_range.quantile(q)), 3) for q in (0.5, 0.9)
        },
        "nl_models": len(linked),
        "accepted_model_share": round(float(linked["accepted"].mean()), 4),
        "accepted_registration_share": round(
            float(linked.loc[linked["accepted"], "registrations"].sum())
            / float(linked["registrations"].sum()),
            4,
        ),
        "ademe_models": len(reverse),
        "ademe_models_found_exactly_in_nl": int((reverse["status"] == linkage.EXACT).sum()),
        "nl_to_fr_price_ratio_quantiles": {
            str(q): round(float(ratio.quantile(q)), 3) for q in (0.1, 0.5, 0.9)
        },
        "nl_to_fr_price_ratio_models": len(ratio),
        "human_review_done": False,
    }
    (config.TABLES / "linkage_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(summary, indent=2))
    print(linkage.summarise(linked).round(3).to_string())
    print(balance.round(3).to_string())
    print(pd.DataFrame(audits).to_string(index=False))
