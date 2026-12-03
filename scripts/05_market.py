"""Registration shares, composition, concentration and reconciliation."""

import pandas as pd

from automotive_pricing import config, families, figures, market, powertrain
from automotive_pricing.ingest import eurostat, rdw, sdes

NL_SOURCE = "Source: RDW open data (CC0), register snapshot; new passenger cars."
FR_SOURCE = "Source: SDES, Licence Ouverte; new passenger cars (VP)."
EU_SOURCE = "Source: Eurostat road_eqr_carpda."


def write(frame: pd.DataFrame, name: str) -> None:
    frame.to_csv(
        config.TABLES / f"{name}.csv", index=False, lineterminator="\n", float_format="%.6g"
    )


if __name__ == "__main__":
    config.ensure_dirs()
    study = config.sources()["study"]
    first, last = study["first_year"], study["last_full_year"]

    dutch = pd.read_parquet(rdw.OUTPUT, columns=["year", "make", "model", "powertrain"])
    dutch = families.assign(dutch.astype({"make": str, "model": str, "powertrain": str}))
    counts = (
        dutch.groupby(["year", "make", "family", "model", "powertrain"])
        .size()
        .rename("registrations")
    ).reset_index()

    mapping = dutch.groupby(["make", "model", "family", "family_rule"]).size()
    mapping = mapping.rename("registrations").reset_index()
    write(
        mapping[mapping["registrations"] >= 10].sort_values(
            ["make", "family", "registrations"], ascending=[True, True, False]
        ),
        "nl_family_mapping",
    )

    totals = counts.groupby("year", as_index=False)["registrations"].sum()
    totals["growth"] = totals["registrations"].pct_change()
    write(totals, "nl_totals")
    by_make = market.shares(counts, ["make"], ["year"])
    by_power = market.shares(counts, ["powertrain"], ["year"])
    labelled = counts.assign(
        make_family=counts["make"] + " " + counts["family"],
        make_model=counts["make"] + " " + counts["model"],
    )
    by_family = market.shares(labelled, ["make_family"], ["year"])
    by_name = market.shares(labelled, ["make_model"], ["year"])
    write(by_make[by_make["share"] >= 0.001], "nl_make_shares")
    write(by_power, "nl_powertrain_shares")
    top_families = by_family.sort_values(["year", "share"], ascending=[True, False])
    write(top_families.groupby("year").head(25), "nl_family_shares_top25")
    make_change = market.point_change(by_make, "make", first, last)
    write(make_change, "nl_make_share_change")
    write(market.point_change(by_power, "powertrain", first, last), "nl_powertrain_share_change")
    concentration = pd.concat(
        [
            market.hhi(by_make).assign(level="Makes"),
            market.hhi(by_family).assign(level="Model families"),
            market.hhi(by_name).assign(level="Commercial names"),
        ]
    )
    write(concentration, "nl_concentration")

    estat = pd.read_parquet(eurostat.REGISTRATIONS_OUTPUT)
    europe = market.eurostat_powertrain(estat)
    write(europe, "europe_powertrain_shares")
    flags = estat[estat["flag"] != ""][["geo", "year", "mot_nrg", "flag", "registrations"]]
    write(flags, "europe_registration_flags")

    official = estat[estat["mot_nrg"] == "TOTAL"][["geo", "year", "registrations"]]
    own_nl = totals[["year", "registrations"]].assign(geo="NL")[["geo", "year", "registrations"]]
    french = pd.read_parquet(sdes.OUTPUT)
    own_fr = french.groupby("year", as_index=False)["registrations"].sum().assign(geo="FR")
    reconciliation = pd.concat(
        [
            market.reconcile(own_nl, official, label="source").assign(source="RDW"),
            market.reconcile(
                own_fr[["geo", "year", "registrations"]], official, label="source"
            ).assign(source="SDES"),
        ]
    )
    bev_official = estat[estat["mot_nrg"] == "ELC"][["geo", "year", "registrations"]]
    bev_nl = by_power[by_power["powertrain"] == powertrain.BEV][["year", "registrations"]]
    bev_fr = french[french["powertrain"] == powertrain.BEV]
    bev_fr = bev_fr.groupby("year", as_index=False)["registrations"].sum()
    bev = pd.concat(
        [
            market.reconcile(
                bev_nl.assign(geo="NL")[["geo", "year", "registrations"]],
                bev_official,
                label="source",
            ).assign(source="RDW"),
            market.reconcile(
                bev_fr.assign(geo="FR")[["geo", "year", "registrations"]],
                bev_official,
                label="source",
            ).assign(source="SDES"),
        ]
    )
    write(
        pd.concat([reconciliation.assign(measure="total"), bev.assign(measure="BEV")]),
        "reconciliation",
    )

    fr_power = market.shares(french, ["powertrain"], ["year"])
    write(fr_power, "fr_powertrain_shares")

    hicp = pd.read_parquet(eurostat.HICP_OUTPUT)
    write(hicp[hicp["geo"].isin(["NL", "FR", "PT", "EU27_2020"])], "hicp_new_cars")

    figures.stacked_powertrain(
        by_power, "nl_powertrain_mix", "Netherlands: powertrain mix of new cars", NL_SOURCE
    )
    figures.stacked_powertrain(
        fr_power, "fr_powertrain_mix", "France: powertrain mix of new cars", FR_SOURCE
    )
    figures.country_lines(europe, EU_SOURCE)
    figures.make_change(make_change, first, last, NL_SOURCE)
    figures.concentration(concentration, NL_SOURCE)
    figures.hicp(hicp, "Source: Eurostat prc_hicp_ainr, CP07111.")

    print(totals.to_string(index=False))
    print(
        pd.concat([reconciliation, bev.assign(source=bev.source + " BEV")])[
            ["source", "geo", "year", "coverage_ratio"]
        ]
        .pivot(index="year", columns="source", values="coverage_ratio")
        .round(3)
        .to_string()
    )
    print(market.point_change(by_power, "powertrain", first, last).round(3).to_string(index=False))
    print(make_change.head(12).round(3).to_string(index=False))
    print(concentration.round(3).to_string(index=False))
