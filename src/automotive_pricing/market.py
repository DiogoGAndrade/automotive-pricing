"""Registration shares, composition change, concentration and reconciliation."""

from __future__ import annotations

import pandas as pd

from . import powertrain

# Eurostat motor-energy codes -> project categories. PET and DIE totals include hybrids,
# so only the leaf codes are summed.
EUROSTAT_COMPONENTS = {
    powertrain.PETROL: ("PET_X_HYB",),
    powertrain.DIESEL: ("DIE_X_HYB",),
    powertrain.HEV: ("ELC_PET_HYB", "ELC_DIE_HYB"),
    powertrain.PHEV: ("ELC_PET_PI", "ELC_DIE_PI"),
    powertrain.BEV: ("ELC",),
}
RESIDUAL = "Other or not reported"


def shares(counts: pd.DataFrame, by: list[str], within: list[str]) -> pd.DataFrame:
    """Share of each ``by`` value in the total of its ``within`` cell.

    Missing categories are kept as their own value, so denominators are complete.
    """
    keys = [*within, *by]
    grouped = (
        counts.groupby(keys, dropna=False, observed=True)["registrations"]
        .sum(min_count=1)
        .reset_index()
    )
    total = grouped.groupby(within, observed=True)["registrations"].transform("sum")
    grouped["total"] = total
    grouped["share"] = grouped["registrations"] / total
    return grouped


def point_change(share_table: pd.DataFrame, key: str, first: int, last: int) -> pd.DataFrame:
    """Change in share between two years in percentage points.

    A category absent from one year had no registrations then, so its share is zero there.
    """
    wide = share_table.pivot_table(
        index=key, columns="year", values="share", aggfunc="sum", observed=True
    )
    out = wide.reindex(columns=[first, last]).fillna(0.0)
    out.columns = [f"share_{first}", f"share_{last}"]
    out["change_pp"] = (out[f"share_{last}"] - out[f"share_{first}"]) * 100
    return out.sort_values(f"share_{last}", ascending=False).reset_index()


def hhi(share_table: pd.DataFrame) -> pd.DataFrame:
    """Herfindahl-Hirschman index (0-10,000) and top-5 share per year."""
    return (
        share_table.groupby("year")["share"]
        .agg(
            hhi=lambda s: float((s**2).sum() * 10_000),
            top5_share=lambda s: float(s.nlargest(5).sum()),
            entities="size",
        )
        .reset_index()
    )


def eurostat_powertrain(registrations: pd.DataFrame) -> pd.DataFrame:
    """Country-year counts by project powertrain.

    A category is missing when any of its source codes is missing. Whatever is not covered
    by the categories is reported as a residual, never assumed to be zero.
    """
    wide = registrations.pivot_table(
        index=["geo", "year"], columns="mot_nrg", values="registrations", aggfunc="first"
    )
    wide = wide[wide["TOTAL"].notna()]
    out = pd.DataFrame(index=wide.index)
    for category, codes in EUROSTAT_COMPONENTS.items():
        present = wide.reindex(columns=list(codes))
        out[category] = present.sum(axis=1, min_count=len(codes))
    # Diesel plug-ins are not reported by every country; keep petrol plug-ins visible and
    # let the small unreported part fall into the residual.
    petrol_only = wide.reindex(columns=["ELC_PET_PI"])["ELC_PET_PI"]
    out[powertrain.PHEV] = out[powertrain.PHEV].fillna(petrol_only)
    out[RESIDUAL] = wide["TOTAL"] - out.sum(axis=1, min_count=1)
    long = out.reset_index().melt(
        id_vars=["geo", "year"], var_name="powertrain", value_name="registrations"
    )
    totals = wide["TOTAL"].rename("total").reset_index()
    long = long.merge(totals, on=["geo", "year"], validate="many_to_one")
    long["share"] = long["registrations"] / long["total"]
    return long


def reconcile(
    own: pd.DataFrame, official: pd.DataFrame, *, label: str, official_label: str = "eurostat"
) -> pd.DataFrame:
    """Compare two sets of counts keyed by year (and optionally more columns)."""
    keys = [c for c in own.columns if c != "registrations"]
    merged = own.merge(official, on=keys, suffixes=(f"_{label}", f"_{official_label}"), how="left")
    merged["difference"] = (
        merged[f"registrations_{label}"] - merged[f"registrations_{official_label}"]
    )
    merged["coverage_ratio"] = (
        merged[f"registrations_{label}"] / merged[f"registrations_{official_label}"]
    )
    return merged
