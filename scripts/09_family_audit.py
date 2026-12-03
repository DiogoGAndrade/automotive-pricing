"""Audit of the Dutch model-family rules: reproducible selection plus recorded verdicts.

Names are selected with the rules as they stood before the audit. Verdicts were recorded by
the AI assistant in ``configs/family_audit_verdicts.csv``; a selected name that is not listed
there was inspected and accepted. This is not an independent human review.
"""

import pandas as pd

from automotive_pricing import config, families
from automotive_pricing.ingest import rdw

SEED = 20261203
PUBLIC_MINIMUM = 10
BEFORE = config.ROOT / "configs" / "nl_model_families_pre_audit.toml"
VERDICTS = config.ROOT / "configs" / "family_audit_verdicts.csv"
BRAND_WORDS = r"\b(?:CUPRA|ABARTH|TESLA|AUDI|SKODA|VOLKSWAGEN|DACIA|LEXUS|SMART|MINI|DS)\b"
OTHER_RULE = "unmapped"


def pair_table(vehicles: pd.DataFrame, rules: dict) -> pd.DataFrame:
    assigned = families.assign(vehicles[["make", "model"]], rules)
    keys = ["make", "model", "family", "family_rule"]
    return assigned.groupby(keys).size().rename("registrations").reset_index()


def select(vehicles: pd.DataFrame, pairs: pd.DataFrame) -> dict[str, pd.MultiIndex]:
    """Return the audit strata as sets of (make, model), using pre-audit families."""
    public = pairs[pairs["registrations"] >= PUBLIC_MINIMUM].sort_values(["make", "model"])
    mapped = public[public["family_rule"] != OTHER_RULE]
    unmapped = public[public["family_rule"] == OTHER_RULE]
    largest = pairs.groupby(["make", "family"])["registrations"].sum().nlargest(40).index
    merged = mapped[mapped["model"] != mapped["family"]]

    assigned = families.assign(vehicles, families.load_rules(BEFORE))
    electric = assigned.groupby(["make", "family"])["powertrain"].agg(lambda s: (s == "BEV").sum())
    total = assigned.groupby(["make", "family"]).size()
    both = total[(electric >= 100) & (total - electric >= 100)].index
    family_length = assigned.groupby(["make", "family"])["length_cm"].median()
    name_length = assigned.groupby(["make", "model"])["length_cm"].median()
    lengths = mapped.join(family_length.rename("family_length"), on=["make", "family"])
    lengths = lengths.join(name_length.rename("name_length"), on=["make", "model"])

    def keys(frame: pd.DataFrame) -> pd.MultiIndex:
        return pd.MultiIndex.from_frame(frame[["make", "model"]])

    def in_families(index: pd.Index, minimum: int) -> pd.MultiIndex:
        member = pd.MultiIndex.from_frame(mapped[["make", "family"]]).isin(index)
        return keys(mapped[member & (mapped["registrations"] >= minimum)])

    return {
        "largest 40 families": in_families(largest, 100),
        "largest 100 merged names": keys(merged.nlargest(100, "registrations")),
        "alias rules": keys(mapped[mapped["family_rule"] == "alias"]),
        "pattern rules 100+": keys(
            mapped[(mapped["family_rule"] == "pattern") & (mapped["registrations"] >= 100)]
        ),
        "electric and combustion": in_families(both, 100),
        "random mapped 10-99": keys(
            mapped[mapped["registrations"] < 100].sample(100, random_state=SEED)
        ),
        "unmatched 200+": keys(unmapped[unmapped["registrations"] >= 200]),
        "random unmatched 10-199": keys(
            unmapped[unmapped["registrations"] < 200].sample(60, random_state=SEED)
        ),
        "other brand in name": keys(public[public["model"].str.contains(BRAND_WORDS)]),
        "length conflict": keys(
            lengths[(lengths["name_length"] - lengths["family_length"]).abs() >= 18]
        ),
    }


def review_table(vehicles: pd.DataFrame, verdicts: pd.DataFrame) -> pd.DataFrame:
    before = pair_table(vehicles, families.load_rules(BEFORE))
    after = pair_table(vehicles, families.load_rules())
    strata = select(vehicles, before)
    table = before.merge(
        after, on=["make", "model", "registrations"], suffixes=("_before", "_after")
    )
    table = table[table["registrations"] >= PUBLIC_MINIMUM]
    index = pd.MultiIndex.from_frame(table[["make", "model"]])
    labels = pd.Series("", index=index)
    for name, members in strata.items():
        hit = index.isin(members)
        labels[hit] = labels[hit] + name + "; "
    table["selected_by"] = labels.str.rstrip("; ").to_numpy()
    table = table.merge(verdicts, on=["make", "model"], how="left", validate="one_to_one")
    listed = table["verdict"].notna()
    table.loc[listed & (table["selected_by"] == ""), "selected_by"] = "reading the full list"
    table["inspected"] = table["selected_by"] != ""
    table.loc[table["inspected"] & ~listed, "verdict"] = "accepted"
    table["note"] = table["note"].fillna("")
    return table


def status(row: pd.Series) -> str:
    if row["verdict"] == "unresolved":
        return "unresolved"
    if row["inspected"]:
        return "inspected by assistant"
    if row["family_rule_after"] == OTHER_RULE:
        return "unmatched, keeps own name"
    return "rule-based, not inspected"


if __name__ == "__main__":
    config.ensure_dirs()
    vehicles = pd.read_parquet(rdw.OUTPUT, columns=["make", "model", "powertrain", "length_cm"])
    vehicles = vehicles.astype({"make": str, "model": str, "powertrain": str})
    table = review_table(vehicles, pd.read_csv(VERDICTS))
    table["status"] = table.apply(status, axis=1)

    changed = table["family_before"] != table["family_after"]
    expected = table["verdict"] == "error corrected"
    if not changed.equals(expected):
        raise SystemExit(
            "Rule changes and verdicts disagree:\n"
            + table[changed != expected][
                ["make", "model", "family_before", "family_after"]
            ].to_string(index=False)
        )

    columns = [
        "make",
        "model",
        "registrations",
        "family_before",
        "family_after",
        "family_rule_after",
        "status",
        "verdict",
        "selected_by",
        "note",
    ]
    reviewed = table[table["inspected"]].sort_values(
        ["make", "registrations"], ascending=[True, False]
    )
    reviewed[columns].to_csv(
        config.TABLES / "nl_family_audit.csv", index=False, lineterminator="\n"
    )

    total = len(vehicles)
    summary = table.groupby("status")["registrations"].agg(names="size", registrations="sum")
    small = total - int(table["registrations"].sum())
    summary.loc[f"names under {PUBLIC_MINIMUM} cars, not listed"] = [
        len(pair_table(vehicles, families.load_rules())) - len(table),
        small,
    ]
    summary["share_of_registrations"] = summary["registrations"] / total
    summary.to_csv(
        config.TABLES / "nl_family_audit_summary.csv",
        lineterminator="\n",
        float_format="%.4f",
    )
    covered = families.assign(vehicles)["family_rule"].ne(OTHER_RULE).mean()
    print(summary.to_string())
    print(reviewed["verdict"].value_counts().to_string())
    print(table[table["verdict"] != "accepted"].groupby("verdict")["registrations"].sum())
    print(f"rule coverage after audit: {covered:.4f}")
    random_mapped = reviewed[reviewed["selected_by"].str.contains("random mapped")]
    print("random mapped sample verdicts:", random_mapped["verdict"].value_counts().to_dict())
