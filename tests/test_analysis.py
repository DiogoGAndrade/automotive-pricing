"""Analysis logic on synthetic data."""

import numpy as np
import pandas as pd
import pytest

from automotive_pricing import linkage, market, positioning, powertrain, pricing


def _variants(n_families=20, per_family=6, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for family in range(n_families):
        base = rng.uniform(60, 250)
        for _ in range(per_family):
            power = base + rng.uniform(-10, 10)
            rows.append(
                {
                    "make": f"M{family % 4}",
                    "model_family": f"F{family}",
                    "src_description": f"F{family} trim {rng.integers(0, 3)}",
                    "powertrain": powertrain.PETROL,
                    "body": "BERLINE",
                    "gearbox": "AUTOMATIQUE",
                    "gears": 7,
                    "displacement_cc": power * 12,
                    "engine_power_kw": power,
                    "electric_nominal_power_kw": 10.0 if family % 3 == 0 else np.nan,
                    "kerb_mass_kg": 1000 + power * 4,
                    "co2_g_km": 100 + power / 3,
                    "fuel_l_100km": 5 + power / 80,
                    "electric_range_km": 50.0 if family % 3 == 0 else np.nan,
                    "price_eur": 150 * power + rng.normal(0, 400),
                }
            )
    return pd.DataFrame(rows)


def test_prepare_collapses_exact_repeats():
    frame = _variants(2, 2)
    doubled = pd.concat([frame, frame])
    assert len(pricing.prepare(doubled)) == len(pricing.prepare(frame)) == 4


def test_price_is_not_a_feature_and_neither_are_excluded_fields():
    assert pricing.TARGET not in pricing.FEATURES
    for column in ("gamme", "bonus_malus_eur", "fiscal_power_cv", "model_family"):
        assert column not in pricing.FEATURES


def test_grouped_evaluation_beats_median_and_never_leaks():
    data = pricing.prepare(_variants())
    result = pricing.evaluate(data, "group_family", repeats=1, with_intervals=True)
    # evaluate() raises if a family appears on both sides of a split.
    assert result.summary.loc["ridge", "mae_eur"] < result.summary.loc["median", "mae_eur"]
    assert result.intervals["coverage"].between(0.5, 1.0).all()
    assert len(result.predictions) == len(data) * 3


def test_metrics_and_conformal_quantile():
    out = pricing.metrics(np.array([100.0, 200.0]), np.array([110.0, 180.0]), np.array(["a", "b"]))
    assert out["mae_eur"] == 15
    assert out["mae_eur_per_family"] == 15
    assert out["mape"] == pytest.approx(0.1)
    assert pricing.conformal_quantile(np.arange(1, 101) / 100) == pytest.approx(0.91)


def test_shares_keep_unclassified_in_denominator_and_hhi():
    counts = pd.DataFrame(
        {
            "year": [2024, 2024, 2024, 2025, 2025],
            "make": ["A", "B", None, "A", "C"],
            "registrations": [50, 30, 20, 50, 50],
        }
    )
    table = market.shares(counts, ["make"], ["year"])
    assert table.groupby("year")["share"].sum().tolist() == pytest.approx([1.0, 1.0])
    assert table.query("year == 2024 and make == 'A'")["share"].item() == 0.5
    concentration = market.hhi(table).set_index("year")
    assert concentration.loc[2025, "hhi"] == pytest.approx(5000)
    change = market.point_change(table.dropna(subset=["make"]), "make", 2024, 2025)
    assert change.set_index("make").loc["B", "change_pp"] == pytest.approx(-30)


def test_eurostat_missing_component_is_not_zero():
    rows = [
        ("PT", 2024, code, value)
        for code, value in {
            "TOTAL": 100,
            "PET_X_HYB": 40,
            "DIE_X_HYB": 10,
            "ELC_PET_HYB": 20,
            "ELC_DIE_HYB": 5,
            "ELC_PET_PI": 8,
            "ELC": 15,
        }.items()
    ]
    frame = pd.DataFrame(rows, columns=["geo", "year", "mot_nrg", "registrations"])
    out = market.eurostat_powertrain(frame).set_index("powertrain")["registrations"]
    assert out[powertrain.PHEV] == 8  # diesel plug-ins absent: petrol part only
    assert out[market.RESIDUAL] == 2
    without = market.eurostat_powertrain(frame[frame.mot_nrg != "ELC"])
    without = without.set_index("powertrain")["registrations"]
    assert np.isnan(without[powertrain.BEV])
    assert without[market.RESIDUAL] == 17


def test_reconcile_reports_coverage():
    own = pd.DataFrame({"year": [2024], "registrations": [95]})
    official = pd.DataFrame({"year": [2024], "registrations": [100]})
    out = market.reconcile(own, official, label="rdw")
    assert out.loc[0, "coverage_ratio"] == 0.95


def test_linkage_never_auto_accepts_candidates_or_duplicates_rows():
    left = pd.DataFrame(
        {
            "make": ["VW", "VW", "VW", "VW", "ZZ"],
            "model": ["GOLF", "GOLF VARIANT", "ID 4 PRO", "PASSAT", "X"],
            "registrations": [10, 5, 3, 2, 1],
        }
    )
    reference = pd.DataFrame(
        {"make": ["VW", "VW", "VW", "VW"], "model": ["GOLF", "ID 4", "ID 4 GTX", "ID 5"]}
    )
    out = linkage.link_models(left, reference)
    status = dict(zip(out["model"], out["status"], strict=True))
    assert status["GOLF"] == linkage.EXACT
    assert status["GOLF VARIANT"] == linkage.CANDIDATE
    assert pd.isna(out.set_index("model").loc["GOLF VARIANT", "matched_model"])
    assert status["PASSAT"] == linkage.UNMATCHED
    assert status["X"] == linkage.MAKE_ABSENT
    assert len(out) == len(left)
    assert out["registrations"].sum() == 21
    aliases = pd.DataFrame({"make": ["VW"], "model": ["ID 4 PRO"], "reference_model": ["ID 4"]})
    out = linkage.link_models(left, reference, aliases)
    assert out.set_index("model").loc["ID 4 PRO", "status"] == linkage.ALIAS


def test_linkage_rejects_duplicate_left_keys():
    left = pd.DataFrame({"make": ["A", "A"], "model": ["B", "B"]})
    with pytest.raises(ValueError):
        linkage.link_models(left, left)


def _vehicles():
    rows = []
    for year in (2023, 2024):
        for index in range(6):
            count = 60 + 10 * index
            for i in range(count):
                rows.append(
                    {
                        "year": year,
                        "powertrain": powertrain.BEV,
                        "make": f"M{index}",
                        "model": "X",
                        # variant 2 is rare but gets the same weight in the model price
                        "catalogue_price_eur": 30_000 + 1000 * index + (10_000 if i == 0 else 0),
                        "type_approval": "e1",
                        "variant": "v2" if i == 0 else "v1",
                        "version": "a",
                        "engine_power_kw": np.nan,
                        "electric_power_kw": 100 + index,
                        "kerb_mass_kg": 1500 + index,
                        "length_cm": 420,
                    }
                )
    return pd.DataFrame(rows)


def test_model_price_is_not_registration_weighted_and_lag_uses_previous_year():
    cells = positioning.model_cells(_vehicles())
    first = cells.query("year == 2023 and make == 'M0'").iloc[0]
    assert first["model_price_eur"] == 35_000  # median of two variants, one vote each
    assert first["registrations"] == 60
    measured = positioning.add_segment_measures(cells)
    assert measured.groupby(["year", "powertrain", "size_band"])["share"].sum().round(9).eq(1).all()
    panel = positioning.lagged_panel(measured)
    assert set(panel["year"]) == {2024}
    previous = measured.query("year == 2023 and make == 'M1'")["relative_price"].item()
    assert panel.query("make == 'M1'")["relative_price_lag"].item() == previous


def test_size_band_rejects_implausible_lengths():
    bands = positioning.size_band(pd.Series([0, 399, 400, 470, 9999, np.nan]))
    assert bands.isna().tolist() == [True, False, False, False, True, True]


def test_robustness_launch_flag_and_reading_rule():
    cells = positioning.model_cells(_vehicles())
    measured = positioning.add_segment_measures(cells)
    panel = positioning.lagged_panel(measured)
    # every model already exists in the first data year, so none can be called a launch
    assert not panel["lag_is_launch"].any()
    assert (panel["variants_lag"] == 2).all()
    table = pd.DataFrame(
        {"id": ["main", "S1"], "coefficient": [-1.0, -0.2], "ci_high": [-0.5, 0.1]}
    )
    assert positioning.verdict(table) == {
        "verdict": "sensitive to specification",
        "failing": ["S1"],
    }
    assert positioning.verdict(table.head(1))["failing"] == []
