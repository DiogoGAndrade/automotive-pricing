"""Relative catalogue price and registration share (Netherlands). See the protocol, part C."""

from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy.stats import spearmanr

LENGTH_BANDS = (0, 400, 440, 470, np.inf)
LENGTH_BAND_LABELS = ("<400cm", "400-439cm", "440-469cm", ">=470cm")
MIN_CELL = 50
MIN_MODELS = 5
VARIANT_KEY = ["type_approval", "variant", "version"]
CELL = ["year", "powertrain", "make", "model"]
ENTITY = ["powertrain", "make", "model"]


def size_band(length_cm: pd.Series) -> pd.Series:
    """Constructed size proxy from vehicle length. Implausible lengths stay missing."""
    valid = length_cm.where((length_cm >= 200) & (length_cm <= 700))
    return pd.cut(valid, LENGTH_BANDS, labels=LENGTH_BAND_LABELS, right=False)


def model_cells(vehicles: pd.DataFrame) -> pd.DataFrame:
    """One row per year x powertrain x make x model.

    The price is the median over distinct variant keys (one vote per variant), so it is not
    weighted by how often each variant was registered.
    """
    data = vehicles.copy()
    for column in ("powertrain", "make", "model"):
        data[column] = data[column].astype(str)
    data["power_kw"] = data["engine_power_kw"].fillna(data["electric_power_kw"])
    data["size_band"] = size_band(data["length_cm"]).astype(str).replace("nan", np.nan)

    keyed = data.dropna(subset=["catalogue_price_eur", *VARIANT_KEY])
    keyed = keyed[keyed["catalogue_price_eur"] > 0]
    variant_price = keyed.groupby([*CELL, *VARIANT_KEY], observed=True)[
        "catalogue_price_eur"
    ].median()
    prices = variant_price.groupby(level=CELL).agg(["median", "size"])
    prices.columns = ["model_price_eur", "variants"]

    cells = data.groupby(CELL, observed=True).agg(
        registrations=("year", "size"),
        mass_kg=("kerb_mass_kg", "median"),
        power_kw=("power_kw", "median"),
        length_cm=("length_cm", "median"),
    )
    cells = cells.join(prices)
    # The model's band is the one most of its registrations fall in.
    bands = (
        data.dropna(subset=["size_band"])
        .groupby([*CELL, "size_band"], observed=True)
        .size()
        .rename("n")
        .reset_index()
        .sort_values("n", ascending=False)
        .drop_duplicates(CELL)
        .set_index(CELL)["size_band"]
    )
    return cells.join(bands).reset_index()


def add_segment_measures(cells: pd.DataFrame) -> pd.DataFrame:
    """Share within segment and price relative to the other analysable models."""
    out = cells.dropna(subset=["size_band"]).copy()
    segment = ["year", "powertrain", "size_band"]
    out["segment_total"] = out.groupby(segment)["registrations"].transform("sum")
    out["share"] = out["registrations"] / out["segment_total"]
    out["eligible"] = (out["registrations"] >= MIN_CELL) & out["model_price_eur"].notna()
    eligible = out[out["eligible"]].copy()
    eligible["log_price"] = np.log(eligible["model_price_eur"])
    grouped = eligible.groupby(segment)["log_price"]
    eligible["relative_price"] = eligible["log_price"] - grouped.transform("median")
    eligible["segment_models"] = grouped.transform("size")
    eligible = eligible[eligible["segment_models"] >= MIN_MODELS]
    return out.merge(
        eligible[[*CELL, "size_band", "relative_price", "segment_models"]],
        on=[*CELL, "size_band"],
        how="left",
        validate="one_to_one",
    )


def lagged_panel(measured: pd.DataFrame) -> pd.DataFrame:
    """Share in year t next to relative price (and controls) from year t-1.

    ``lag_is_launch`` marks rows whose t-1 is the first year the model-powertrain appears.
    Models already present in the first year of data cannot be told apart and are not marked.
    """
    data_start = measured["year"].min()
    first_seen = measured.groupby(ENTITY)["year"].min().rename("first_year").reset_index()
    analysable = measured.dropna(subset=["relative_price"])
    previous = analysable[
        [*ENTITY, "year", "relative_price", "mass_kg", "power_kw", "share", "variants"]
    ]
    previous = previous.assign(year=previous["year"] + 1).rename(
        columns={
            "relative_price": "relative_price_lag",
            "mass_kg": "mass_lag",
            "power_kw": "power_lag",
            "share": "share_lag",
            "variants": "variants_lag",
        }
    )
    current = analysable[[*ENTITY, "year", "size_band", "share", "registrations", "relative_price"]]
    panel = current.merge(previous, on=[*ENTITY, "year"], how="inner", validate="one_to_one")
    panel = panel.merge(first_seen, on=ENTITY, how="left", validate="many_to_one")
    panel["lag_is_launch"] = (panel["first_year"] == panel["year"] - 1) & (
        panel["first_year"] > data_start
    )
    panel["segment"] = (
        panel["year"].astype(str) + " | " + panel["powertrain"] + " | " + panel["size_band"]
    )
    return panel


def within_segment_spearman(frame: pd.DataFrame, price: str, min_models: int = MIN_MODELS) -> dict:
    """Median and spread of the rank correlation between price and share inside segments."""
    values, weights = [], []
    for _, part in frame.groupby(["year", "powertrain", "size_band"]):
        if len(part) >= min_models and part[price].nunique() > 1 and part["share"].nunique() > 1:
            values.append(spearmanr(part[price], part["share"]).statistic)
            weights.append(len(part))
    if not values:
        return {"segments": 0}
    values_arr = np.array(values)
    return {
        "segments": len(values_arr),
        "median_rho": float(np.median(values_arr)),
        "weighted_mean_rho": float(np.average(values_arr, weights=weights)),
        "share_negative": float(np.mean(values_arr < 0)),
    }


def _tidy(result, term: str, label: str, n: int, clusters: int) -> dict:
    low, high = result.conf_int().loc[term]
    return {
        "specification": label,
        "coefficient": float(result.params[term]),
        "std_error": float(result.bse[term]),
        "ci_low": float(low),
        "ci_high": float(high),
        "p_value": float(result.pvalues[term]),
        "observations": n,
        "make_clusters": clusters,
        "r_squared": float(result.rsquared),
    }


def _clustered(formula: str, data: pd.DataFrame):
    codes = pd.factorize(data["make"])[0]
    fit = smf.ols(formula, data=data).fit(cov_type="cluster", cov_kwds={"groups": codes})
    return fit, len(np.unique(codes))


def _levels(panel: pd.DataFrame, label: str, extra: str = "") -> dict:
    data = panel.dropna(subset=["relative_price_lag", "mass_lag", "power_lag"]).copy()
    data["log_share"] = np.log(data["share"])
    data["log_mass"] = np.log(data["mass_lag"])
    data["log_power"] = np.log(data["power_lag"])
    data = data[np.isfinite(data[["log_mass", "log_power"]]).all(axis=1)]
    formula = f"log_share ~ relative_price_lag + log_mass + log_power{extra} + C(segment)"
    fit, clusters = _clustered(formula, data)
    return _tidy(fit, "relative_price_lag", label, len(data), clusters)


def _difference(panel: pd.DataFrame, label: str) -> dict:
    diff = panel.copy()
    diff["d_log_share"] = np.log(diff["share"]) - np.log(diff["share_lag"])
    diff["d_relative_price"] = diff["relative_price"] - diff["relative_price_lag"]
    diff = diff.dropna(subset=["d_log_share", "d_relative_price"])
    fit, clusters = _clustered("d_log_share ~ d_relative_price + C(segment)", diff)
    return _tidy(fit, "d_relative_price", label, len(diff), clusters)


def estimate(panel: pd.DataFrame) -> pd.DataFrame:
    """The two part C estimates. Coefficients are not elasticities of demand."""
    return pd.DataFrame(
        [_levels(panel, "levels: price t-1, share t"), _difference(panel, "first difference")]
    )


def robustness(panel: pd.DataFrame, designation_makes: tuple[str, ...]) -> pd.DataFrame:
    """The specifications declared in protocol part D, in order."""
    without_first_year = panel[panel["year"] >= panel["year"].min() + 1]
    rows = {
        "main": _levels(panel, "levels: price t-1, share t"),
        "diff": _difference(panel, "first difference"),
        "S1": _levels(
            panel, "levels + log number of variants t-1", extra=" + np.log(variants_lag)"
        ),
        "S2 levels": _levels(without_first_year, "levels, without 2019"),
        "S2 diff": _difference(without_first_year, "first difference, without 2019"),
        "S3": _levels(panel[~panel["lag_is_launch"]], "levels, without launch years"),
        "S4": _levels(
            panel[~panel["make"].isin(designation_makes)],
            "levels, without BMW, Mercedes-Benz, Lexus",
        ),
    }
    return pd.DataFrame([{"id": key, **value} for key, value in rows.items()])


def verdict(table: pd.DataFrame) -> dict:
    """The reading rule fixed in the protocol."""
    holds = (table["coefficient"] < 0) & (table["ci_high"] < 0)
    return {
        "verdict": "robust within this data" if holds.all() else "sensitive to specification",
        "failing": table.loc[~holds, "id"].tolist(),
    }


def segment_proxy_check(measured: pd.DataFrame) -> dict:
    """How informative and how stable is the length-band proxy?"""
    priced = measured.dropna(subset=["model_price_eur"]).copy()
    priced["log_price"] = np.log(priced["model_price_eur"])
    weights = priced["registrations"]

    def residual_variance(keys: list[str]) -> float:
        weighted = priced.assign(w=weights, wx=priced["log_price"] * weights)
        sums = weighted.groupby(keys)[["wx", "w"]].transform("sum")
        mean = sums["wx"] / sums["w"]
        return float(np.average((priced["log_price"] - mean) ** 2, weights=weights))

    base = residual_variance(["year", "powertrain"])
    with_band = residual_variance(["year", "powertrain", "size_band"])
    stability = measured.groupby(ENTITY)["size_band"].agg(["nunique", "size"])
    repeated = stability[stability["size"] > 1]
    return {
        "price_variance_explained_beyond_year_powertrain": 1 - with_band / base,
        "models_with_one_band_across_years": float((repeated["nunique"] == 1).mean()),
        "models_seen_in_2plus_years": len(repeated),
    }
