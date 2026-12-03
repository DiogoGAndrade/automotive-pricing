"""Static figures. One axis per chart, fixed colour per category, direct labels."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter, NullFormatter

from . import config, powertrain

INK = "#191919"
MUTED = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
SERIES = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2")
NEUTRAL = "#b5b5b5"

POWERTRAIN_COLOURS = {
    powertrain.PETROL: SERIES[0],
    powertrain.DIESEL: SERIES[1],
    powertrain.HEV: SERIES[2],
    powertrain.PHEV: SERIES[3],
    powertrain.BEV: SERIES[4],
    powertrain.OTHER: NEUTRAL,
    powertrain.UNKNOWN: "#d9d9d9",
}

plt.rcParams.update(
    {
        "font.family": ["Segoe UI", "DejaVu Sans"],
        "font.size": 10,
        "text.color": INK,
        "axes.labelcolor": MUTED,
        "axes.edgecolor": AXIS,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.axisbelow": True,
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "legend.frameon": False,
        "figure.dpi": 110,
        "savefig.dpi": 160,
    }
)

THOUSANDS = FuncFormatter(lambda v, _: f"{v / 1000:,.0f}k")
PERCENT = FuncFormatter(lambda v, _: f"{v:.0%}")


def save(fig, name: str, source: str) -> None:
    config.FIGURES.mkdir(parents=True, exist_ok=True)
    fig.text(0.01, -0.012, source, fontsize=7.5, color=MUTED, ha="left", va="top")
    fig.savefig(config.FIGURES / f"{name}.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def _title(ax, title: str) -> None:
    ax.set_title(title, loc="left", fontsize=11.5, color=INK, pad=10)


def price_distribution(variants: pd.DataFrame, source: str) -> None:
    """Small multiples of unique-variant list price by powertrain, shared log axis."""
    order = [p for p in powertrain.CATEGORIES if p in set(variants["powertrain"])]
    fig, axes = plt.subplots(len(order), 1, figsize=(8, 1.35 * len(order) + 0.6), sharex=True)
    bins = np.logspace(np.log10(10_000), np.log10(1_700_000), 55)
    for ax, name in zip(np.atleast_1d(axes), order, strict=True):
        part = variants.loc[variants["powertrain"] == name, "price_eur"]
        ax.hist(part, bins=bins, color=SERIES[0])
        ax.axvline(part.median(), color=INK, linewidth=1)
        ax.text(
            0.99,
            0.88,
            f"{name}: n={len(part):,}, median €{part.median():,.0f}",
            transform=ax.transAxes,
            ha="right",
            va="top",
            fontsize=9,
        )
        ax.set_xscale("log")
    axes = np.atleast_1d(axes)
    _title(axes[0], "List price of distinct variants by powertrain (France)")
    axes[-1].set_xlabel("List price, EUR (log scale); vertical line = median")
    axes[-1].xaxis.set_major_formatter(THOUSANDS)
    fig.tight_layout()
    save(fig, "price_distribution_fr", source)


def price_vs_power(variants: pd.DataFrame, source: str) -> None:
    groups = {
        "Petrol / diesel": [powertrain.PETROL, powertrain.DIESEL],
        "HEV / PHEV": [powertrain.HEV, powertrain.PHEV],
        "Other fuels": [powertrain.OTHER],
    }
    fig, ax = plt.subplots(figsize=(8, 5))
    for colour, (label, members) in zip(SERIES, groups.items(), strict=False):
        part = variants[variants["powertrain"].isin(members)].dropna(subset=["engine_power_kw"])
        ax.scatter(
            part["engine_power_kw"],
            part["price_eur"],
            s=18,
            color=colour,
            alpha=0.7,
            linewidths=0,
            label=f"{label} (n={len(part)})",
        )
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks([50, 100, 200, 400, 600])
    ax.set_xticklabels(["50", "100", "200", "400", "600"])
    ax.set_yticks([15_000, 30_000, 60_000, 120_000, 300_000, 1_000_000])
    ax.yaxis.set_major_formatter(THOUSANDS)
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.set_xlabel("Combustion engine power, kW (log scale). BEVs have no comparable field.")
    ax.set_ylabel("List price, EUR (log scale)")
    ax.legend(loc="upper left")
    _title(ax, "Price rises with engine power (association, France)")
    save(fig, "price_vs_power_fr", source)


def predicted_vs_actual(actual: pd.Series, predicted: pd.Series, source: str) -> None:
    fig, ax = plt.subplots(figsize=(6, 5.6))
    ax.scatter(actual, predicted, s=14, color=SERIES[0], alpha=0.55, linewidths=0)
    low, high = 9_000, 1_800_000
    ax.plot([low, high], [low, high], color=INK, linewidth=1)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(low, high)
    ax.set_ylim(low, high)
    for axis in (ax.xaxis, ax.yaxis):
        axis.set_major_formatter(THOUSANDS)
    ax.set_xlabel("Actual list price, EUR")
    ax.set_ylabel("Out-of-family prediction, EUR")
    _title(ax, "Boosting model on model families it has not seen")
    save(fig, "pricing_predicted_vs_actual", source)


def model_errors(summary: pd.DataFrame, source: str) -> None:
    labels = {"median": "Median baseline", "ridge": "Ridge (log price)", "boosting": "Boosting"}
    order = [m for m in labels if m in summary.index]
    fig, ax = plt.subplots(figsize=(7.5, 2.8))
    values = summary.loc[order, "median_ae_eur"]
    bars = ax.barh([labels[m] for m in order], values, color=SERIES[0], height=0.55)
    ax.bar_label(bars, labels=[f"€{v:,.0f}" for v in values], padding=4, fontsize=9)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_formatter(THOUSANDS)
    ax.set_xlim(0, values.max() * 1.18)
    ax.set_xlabel("Median absolute error, EUR (lower is better)")
    _title(ax, "Pricing error on unseen model families")
    save(fig, "pricing_model_errors", source)


def stacked_powertrain(table: pd.DataFrame, name: str, title: str, source: str) -> None:
    """100% stacked bars of powertrain share by year."""
    wide = table.pivot_table(
        index="year", columns="powertrain", values="share", aggfunc="sum", observed=True
    ).fillna(0)
    order = [p for p in POWERTRAIN_COLOURS if p in wide.columns]
    order += [c for c in wide.columns if c not in order]
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    bottom = np.zeros(len(wide))
    years = wide.index.astype(str)
    for column in order:
        values = wide[column].to_numpy()
        colour = POWERTRAIN_COLOURS.get(column, NEUTRAL)
        ax.bar(
            years,
            values,
            bottom=bottom,
            color=colour,
            edgecolor="white",
            linewidth=1.2,
            width=0.72,
            label=column,
        )
        for x, (value, base) in enumerate(zip(values, bottom, strict=True)):
            if value >= 0.07:
                ax.text(x, base + value / 2, f"{value:.0%}", ha="center", va="center", fontsize=8.5)
        bottom += values
    ax.set_ylim(0, 1)
    ax.yaxis.set_major_formatter(PERCENT)
    ax.grid(axis="x", visible=False)
    ax.legend(loc="center left", bbox_to_anchor=(1.0, 0.5), reverse=True)
    _title(ax, title)
    save(fig, name, source)


def country_lines(table: pd.DataFrame, source: str) -> None:
    """BEV share for the three markets of interest and the EU aggregate."""
    names = {"NL": "Netherlands", "FR": "France", "PT": "Portugal", "EU27_2020": "EU-27"}
    colours = {"NL": SERIES[0], "FR": SERIES[1], "PT": SERIES[2], "EU27_2020": INK}
    fig, ax = plt.subplots(figsize=(8, 4.6))
    for geo, label in names.items():
        part = table[(table["geo"] == geo) & (table["powertrain"] == powertrain.BEV)]
        part = part.sort_values("year").dropna(subset=["share"])
        if part.empty:
            continue
        ax.plot(part["year"], part["share"], color=colours[geo], linewidth=2, label=label)
        last = part.iloc[-1]
        ax.annotate(
            f"{label} {last['share']:.0%}",
            (last["year"], last["share"]),
            xytext=(6, 0),
            textcoords="offset points",
            va="center",
            fontsize=9,
        )
    ax.yaxis.set_major_formatter(PERCENT)
    ax.set_ylim(0, None)
    ax.set_xticks(sorted(table["year"].unique()))
    ax.margins(x=0.02)
    ax.set_xlim(table["year"].min() - 0.2, table["year"].max() + 1.2)
    ax.legend(loc="upper left")
    _title(ax, "Battery-electric share of new passenger-car registrations")
    save(fig, "bev_share_countries", source)


def make_change(change: pd.DataFrame, first: int, last: int, source: str) -> None:
    """Percentage-point change for the largest makes (diverging around zero)."""
    top = change.assign(size=change[[f"share_{first}", f"share_{last}"]].max(axis=1))
    top = top.nlargest(15, "size").sort_values("change_pp")
    fig, ax = plt.subplots(figsize=(8, 5.2))
    colours = np.where(top["change_pp"] >= 0, SERIES[0], "#ec4647")
    bars = ax.barh(top["make"].astype(str), top["change_pp"], color=colours, height=0.65)
    ax.bar_label(
        bars,
        labels=[
            f"{c:+.1f} pp (to {s:.1%})"
            for c, s in zip(top["change_pp"], top[f"share_{last}"], strict=True)
        ],
        padding=4,
        fontsize=8.5,
    )
    ax.axvline(0, color=AXIS, linewidth=1)
    ax.grid(axis="y", visible=False)
    span = top["change_pp"].abs().max()
    ax.set_xlim(-span * 2.0, span * 2.0)
    ax.set_xlabel(f"Change in registration share, {first} to {last}, percentage points")
    _title(ax, "Netherlands: which makes gained or lost registration share")
    save(fig, "nl_make_share_change", source)


def concentration(table: pd.DataFrame, source: str) -> None:
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    ends = []
    for colour, (level, part) in zip(SERIES, table.groupby("level", sort=False), strict=False):
        part = part.sort_values("year")
        ax.plot(part["year"], part["hhi"], color=colour, linewidth=2, marker="o", label=level)
        ends.append((part["hhi"].iloc[-1], part["year"].iloc[-1]))
    # Spread end labels that would otherwise sit on top of each other.
    gap, placed = table["hhi"].max() * 0.05, -float("inf")
    for value, year in sorted(ends):
        placed = max(value, placed + gap)
        ax.annotate(
            f"{value:,.0f}",
            (year, placed),
            xytext=(8, 0),
            textcoords="offset points",
            va="center",
            fontsize=9,
        )
    ax.set_ylim(0, table["hhi"].max() * 1.1)
    ax.set_xticks(sorted(table["year"].unique()))
    ax.set_ylabel("HHI (0 to 10,000)")
    ax.legend(loc="center left")
    _title(ax, "Netherlands: concentration of new registrations")
    save(fig, "nl_concentration", source)


def hicp(table: pd.DataFrame, source: str) -> None:
    names = {"NL": "Netherlands", "FR": "France", "PT": "Portugal", "EU27_2020": "EU-27"}
    colours = {"NL": SERIES[0], "FR": SERIES[1], "PT": SERIES[2], "EU27_2020": INK}
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for geo, label in names.items():
        part = table[(table["geo"] == geo) & (table["unit"] == "INX_A_AVG")].sort_values("year")
        if part.empty:
            continue
        index = part["value"] / part["value"].iloc[0] * 100
        ax.plot(part["year"], index, color=colours[geo], linewidth=2, label=label)
    ax.set_xticks(sorted(table["year"].unique()))
    ax.set_ylabel("Index, first year = 100")
    ax.legend(loc="upper left")
    _title(ax, "HICP price index for new motor cars (not a euro price)")
    save(fig, "hicp_new_cars", source)


def positioning_scatter(panel: pd.DataFrame, source: str) -> None:
    """Lagged relative price against share, binned medians over the raw cloud."""
    fig, ax = plt.subplots(figsize=(8, 4.8))
    data = panel.dropna(subset=["relative_price_lag", "share"])
    ax.scatter(
        data["relative_price_lag"], data["share"], s=10, color=NEUTRAL, alpha=0.5, linewidths=0
    )
    bins = pd.qcut(data["relative_price_lag"], 10, duplicates="drop")
    medians = data.groupby(bins, observed=True)[["relative_price_lag", "share"]].median()
    ax.plot(
        medians["relative_price_lag"],
        medians["share"],
        color=SERIES[0],
        linewidth=2,
        marker="o",
        label="median of each price decile",
    )
    ax.set_yscale("log")
    ax.set_yticks([0.001, 0.01, 0.1, 1])
    ax.set_yticklabels(["0.1%", "1%", "10%", "100%"])
    ax.set_xlabel("Relative list price in previous year (log difference from segment median)")
    ax.set_ylabel("Share of segment registrations (log scale)")
    ax.legend(loc="upper right")
    _title(ax, "Netherlands: relative price and next-year registration share")
    save(fig, "nl_price_position_vs_share", source)
