"""Pricing baselines on the ADEME cross-section. Follows docs/evaluation_protocol.md."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

CATEGORICAL = ["make", "powertrain", "body", "gearbox"]
NUMERIC = [
    "gears",
    "displacement_cc",
    "engine_power_kw",
    "electric_nominal_power_kw",
    "kerb_mass_kg",
    "co2_g_km",
    "fuel_l_100km",
    "electric_range_km",
]
FEATURES = CATEGORICAL + NUMERIC
TARGET = "price_eur"
ALPHAS = (0.1, 0.3, 1.0, 3.0, 10.0, 30.0)
PRICE_BANDS = (0, 25_000, 40_000, 60_000, 100_000, np.inf)
PRICE_BAND_LABELS = ("<25k", "25-40k", "40-60k", "60-100k", ">=100k")


def prepare(variants: pd.DataFrame) -> pd.DataFrame:
    """Collapse exact repeats of features and price, and attach the split groups."""
    data = variants.dropna(subset=[TARGET]).copy()
    for column in CATEGORICAL:
        data[column] = data[column].fillna("missing").astype(str)
    data["group_family"] = data["make"] + " | " + data["model_family"].astype(str)
    data["group_description"] = data["make"] + " | " + data["src_description"].astype(str)
    columns = [*FEATURES, TARGET, "group_family", "group_description"]
    # Display labels travel with the rows; they are not in FEATURES.
    columns += [c for c in ("model_family", "src_description") if c in data.columns]
    unique = data.drop_duplicates(subset=[*FEATURES, TARGET, "group_family"])
    return unique[columns].reset_index(drop=True)


class MedianModel:
    def fit(self, x, y, groups=None):
        self.value_ = float(np.median(y))
        return self

    def predict(self, x):
        return np.full(len(x), self.value_)


def _ridge_pipeline(alpha: float) -> Pipeline:
    preprocess = ColumnTransformer(
        [
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
            (
                "num",
                Pipeline(
                    [
                        ("impute", SimpleImputer(strategy="median", add_indicator=True)),
                        ("scale", StandardScaler()),
                    ]
                ),
                NUMERIC,
            ),
        ]
    )
    return Pipeline([("preprocess", preprocess), ("model", Ridge(alpha=alpha))])


class RidgeLogModel:
    """Ridge on log price with the penalty chosen inside the training data only."""

    def fit(self, x, y, groups):
        n_splits = min(5, len(np.unique(groups)))
        inner = list(GroupKFold(n_splits=n_splits).split(x, y, groups))
        errors = {}
        for alpha in ALPHAS:
            residuals = []
            for train, valid in inner:
                model = _ridge_pipeline(alpha).fit(x.iloc[train], y[train])
                residuals.append(model.predict(x.iloc[valid]) - y[valid])
            errors[alpha] = float(np.mean(np.concatenate(residuals) ** 2))
        self.alpha_ = min(errors, key=errors.get)
        self.model_ = _ridge_pipeline(self.alpha_).fit(x, y)
        return self

    def predict(self, x):
        return self.model_.predict(x)


class BoostingLogModel:
    def fit(self, x, y, groups=None):
        preprocess = ColumnTransformer(
            [
                (
                    "cat",
                    OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=np.nan),
                    CATEGORICAL,
                ),
                ("num", "passthrough", NUMERIC),
            ]
        )
        model = HistGradientBoostingRegressor(
            max_iter=300,
            learning_rate=0.05,
            max_leaf_nodes=31,
            min_samples_leaf=20,
            early_stopping=False,
            categorical_features=list(range(len(CATEGORICAL))),
            random_state=0,
        )
        self.model_ = Pipeline([("preprocess", preprocess), ("model", model)]).fit(x, y)
        return self

    def predict(self, x):
        return self.model_.predict(x)


MODELS = {"median": MedianModel, "ridge": RidgeLogModel, "boosting": BoostingLogModel}


def metrics(actual: np.ndarray, predicted: np.ndarray, groups: np.ndarray | None = None) -> dict:
    """Errors for prices given on the euro scale."""
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    error = np.abs(predicted - actual)
    log_actual, log_predicted = np.log(actual), np.log(predicted)

    def r2(a, p):
        total = float(np.sum((a - a.mean()) ** 2))
        return float(1 - np.sum((a - p) ** 2) / total) if total > 0 else float("nan")

    out = {
        "n": len(actual),
        "mae_eur": float(error.mean()),
        "median_ae_eur": float(np.median(error)),
        "mape": float(np.mean(error / actual)),
        "mae_log": float(np.mean(np.abs(log_predicted - log_actual))),
        "rmse_log": float(np.sqrt(np.mean((log_predicted - log_actual) ** 2))),
        "r2_log": r2(log_actual, log_predicted),
        "r2_eur": r2(actual, predicted),
    }
    if groups is not None:
        out["mae_eur_per_family"] = float(
            pd.Series(error).groupby(np.asarray(groups)).mean().mean()
        )
    return out


def conformal_quantile(residuals: np.ndarray, level: float = 0.9) -> float:
    """Finite-sample corrected quantile of absolute residuals."""
    n = len(residuals)
    rank = min(int(np.ceil((n + 1) * level)), n)
    return float(np.sort(np.abs(residuals))[rank - 1])


@dataclass
class Evaluation:
    summary: pd.DataFrame
    per_repeat: pd.DataFrame
    predictions: pd.DataFrame
    intervals: pd.DataFrame
    interval_rows: pd.DataFrame


def evaluate(
    data: pd.DataFrame,
    group_column: str,
    *,
    n_splits: int = 5,
    repeats: int = 5,
    with_intervals: bool = True,
    models: dict | None = None,
) -> Evaluation:
    """Repeated grouped cross-validation. No group is ever split across train and test."""
    models = models or MODELS
    x = data[FEATURES]
    y = np.log(data[TARGET].to_numpy(dtype=float))
    groups = data[group_column].to_numpy()
    families = data["group_family"].to_numpy()
    predictions, scores, intervals = [], [], []
    for repeat in range(repeats):
        splitter = GroupKFold(n_splits=n_splits, shuffle=True, random_state=repeat)
        oof = {name: np.full(len(data), np.nan) for name in models}
        for fold, (train, test) in enumerate(splitter.split(x, y, groups)):
            if set(groups[train]) & set(groups[test]):
                raise AssertionError("Group leakage between training and test rows")
            for name, factory in models.items():
                model = factory().fit(x.iloc[train], y[train], groups[train])
                oof[name][test] = np.exp(model.predict(x.iloc[test]))
                if with_intervals and name != "median":
                    shuffle = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=repeat)
                    proper, calib = next(shuffle.split(train, groups=groups[train]))
                    proper, calib = train[proper], train[calib]
                    fitted = factory().fit(x.iloc[proper], y[proper], groups[proper])
                    q = conformal_quantile(y[calib] - fitted.predict(x.iloc[calib]))
                    centre = fitted.predict(x.iloc[test])
                    intervals.append(
                        pd.DataFrame(
                            {
                                "row": test,
                                "centre_eur": np.exp(centre),
                                "lower_eur": np.exp(centre - q),
                                "upper_eur": np.exp(centre + q),
                                "model": name,
                                "repeat": repeat,
                                "fold": fold,
                                "covered": np.abs(y[test] - centre) <= q,
                                "width_eur": np.exp(centre + q) - np.exp(centre - q),
                            }
                        )
                    )
        for name, predicted in oof.items():
            scores.append(
                {"model": name, "repeat": repeat, **metrics(data[TARGET], predicted, families)}
            )
            predictions.append(
                pd.DataFrame(
                    {
                        "row": np.arange(len(data)),
                        "model": name,
                        "repeat": repeat,
                        "pred": predicted,
                    }
                )
            )
    per_repeat = pd.DataFrame(scores)
    grouped = per_repeat.drop(columns="repeat").groupby("model", sort=False)
    summary = grouped.mean().join(grouped.std().add_suffix("_sd"))
    interval_summary, stacked = pd.DataFrame(), pd.DataFrame()
    if intervals:
        stacked = pd.concat(intervals)
        interval_summary = stacked.groupby("model").agg(
            coverage=("covered", "mean"), median_width_eur=("width_eur", "median")
        )
        interval_summary["nominal"] = 0.9
    return Evaluation(summary, per_repeat, pd.concat(predictions), interval_summary, stacked)


def subgroup_errors(
    data: pd.DataFrame, predictions: pd.DataFrame, *, min_make_rows: int = 50
) -> pd.DataFrame:
    """Errors by subgroup, pooled over repeats."""
    merged = predictions.merge(data.reset_index(names="row"), on="row")
    merged["price_band"] = pd.cut(
        merged[TARGET], PRICE_BANDS, labels=PRICE_BAND_LABELS, right=False
    ).astype(str)
    counts = data["make"].value_counts()
    large = set(counts[counts >= min_make_rows].index)
    merged["make_group"] = merged["make"].where(merged["make"].isin(large), "other makes")
    rows = []
    for dimension in ("powertrain", "body", "price_band", "make_group"):
        for (model, value), part in merged.groupby(["model", dimension]):
            error = (part["pred"] - part[TARGET]).abs()
            rows.append(
                {
                    "dimension": dimension,
                    "value": value,
                    "model": model,
                    "unique_rows": part["row"].nunique(),
                    "mae_eur": error.mean(),
                    "median_ae_eur": error.median(),
                    "mape": (error / part[TARGET]).mean(),
                }
            )
    return pd.DataFrame(rows)


def hedonic_association(data: pd.DataFrame):
    """Interpretable OLS on vehicles with a combustion engine, family-clustered errors.

    Battery-electric vehicles are left out because the source gives them only a rated
    motor power, which is not comparable with engine peak power.
    """
    subset = data.dropna(subset=["engine_power_kw", "kerb_mass_kg"])
    subset = subset[subset["powertrain"] != "BEV"].copy()
    counts = subset["make"].value_counts()
    subset["make"] = subset["make"].where(subset["make"].map(counts) >= 20, "other")
    model = smf.ols(
        "np.log(price_eur) ~ np.log(engine_power_kw) + np.log(kerb_mass_kg)"
        " + C(powertrain, Treatment('Petrol ICE')) + C(body) + C(gearbox) + C(make)",
        data=subset,
    )
    codes = pd.factorize(subset["group_family"])[0]
    return model.fit(cov_type="cluster", cov_kwds={"groups": codes}), subset
