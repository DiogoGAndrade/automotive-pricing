# Evaluation protocol

Written and committed before any model was fitted. Later changes go in the
"Deviations" section at the end, with the reason, rather than rewriting the text.

What had been looked at when this was written: ADEME column coverage, brand counts,
duplicate counts and the price range; RDW yearly row counts and field coverage.
No model had been fitted and no price had been compared with a feature or a share.

## A. Pricing (ADEME, France, one snapshot)

**Task.** Predict the list price of vehicles belonging to a **model family not seen in
training** (unseen models). This is not a forecast of future prices.

**Target.** `log(price_eur)`. Predictions are `exp(prediction)`, read as a median-type
estimate; no smearing correction.

**Unit.** One unique combination of model features and price. Exact repeats are
collapsed before splitting.

**Group.** Make + model family (ADEME "Libellé modèle"). All rows of a family are on the
same side of every split.

**Split.** 5-fold grouped cross-validation, repeated 5 times with different group
shuffles. Preprocessing and any tuning are fitted on the training folds only.

**Secondary split (a different objective, reported separately).** Grouped by commercial
description: unseen variants of families that may be known.

**Features.** Make, powertrain, body, gearbox, gears, displacement, engine power,
electric nominal power, kerb mass, CO2 (midpoint), fuel consumption (midpoint),
electric range (midpoint).

**Excluded.** `gamme` (a market-range label that may be assigned with price in mind),
bonus-malus label and amount (tax schedule), fiscal power (administrative derivation),
model, family and description text (identifiers of the group).

**Models.**
1. Median of the training prices.
2. Ridge regression on log price; penalty chosen from {0.1, 0.3, 1, 3, 10, 30} by inner
   grouped cross-validation on the training folds.
3. Histogram gradient boosting on log price with fixed settings: 300 iterations,
   learning rate 0.05, 31 leaves, minimum 20 samples per leaf. No search.

**Metrics.** MAE in EUR (primary), median absolute error, MAPE, MAE and RMSE of log
price, R² on log price and on EUR. Also MAE averaged per family, so that families with
many variants do not dominate. Subgroups: powertrain, body, price band, and makes with
at least 50 unique rows. No outlier is removed.

**Intervals.** Nominal 90% split-conformal intervals on the log scale, using a grouped
calibration set (25% of training families) separate from the model's training rows.
Report empirical coverage and median width. Exchangeability across families is only
approximate.

**Reading the result.** A model is useful only if it beats the median baseline on MAE.
Coefficients and importances describe associations, not causes.

## B. Market share (registrations)

* Counts are registrations, never sales, revenue or profit.
* Netherlands (RDW): new passenger cars, 2019–2025, one row per vehicle. The register is
  a current stock snapshot, so each year is reconciled against Eurostat.
* France (SDES) and European countries (Eurostat): powertrain only.
* The current year (2026) is incomplete and excluded.
* Missing or unclassified records form their own category and stay in the denominator.
* HHI is computed over makes and over models, on a 0–10,000 scale.

## C. Price positioning and share (RDW, Netherlands)

**Why only here.** Price and registration sit in the same record, so no cross-source
name join is needed and period and country align by construction.

**Cell.** Year × powertrain × make × model. **Segment** = year × powertrain × size band,
where the size band is built from vehicle length (<400, 400–439, 440–469, ≥470 cm).
This is a constructed proxy, not an official segment; its stability and the share of
price variance it explains are reported.

**Model price.** Median over the distinct (type approval, variant, version) combinations
of that model, one vote per combination. Not weighted by registrations.

**Relative price.** log(model price) − median log(model price) of models in the segment.

**Share.** Model registrations / all registrations in the segment, including cells that
are too small to analyse.

**Timing.** The main analysis uses relative price from year *t−1* and share in year *t*.
Same-year association is shown only as a secondary description.

**Inclusion.** Cells with at least 50 registrations in the year the price is taken and in
the year the share is taken; segments with at least 5 such models.

**Estimates.** Spearman correlation within segments, then OLS of log share on lagged
relative price with segment fixed effects and controls for median mass and engine or
motor power, standard errors clustered by make. A first-difference version (change in
log share on change in relative price, within model) is reported next to it.

**Not claimed.** No elasticity and no causal effect. Supply limits, incentives, fleet
and lease channels, launches, trim mix and marketing are unobserved. A null or mixed
result is a valid result.

## D. Second round for part C (declared before it was run)

**What was already known.** The part C results on raw commercial names had been seen
(coefficient about −1.0, negative in most segments). This round was prompted by the name
fragmentation found afterwards. It is therefore not an independent confirmation.

**Unit.** Model family from `configs/nl_model_families.toml` replaces the commercial name
in cells, prices and shares. The rules were written from name strings only and committed
with this section, and are not changed in response to results. Family results become the
headline; the raw-name results stay reported.

**Specifications** (same cells, segments, thresholds, lag and clustering as part C):

| Id | Specification |
|---|---|
| main | levels: relative price *t−1*, share *t* |
| diff | first difference |
| S1 | main plus log(number of priced variants) in *t−1* |
| S2 | main and diff without any price or share from 2019 (register attrition) |
| S3 | main without rows where *t−1* was the first year of that make-family-powertrain (launch year; 2019 starts cannot be identified and are kept) |
| S4 | main without BMW, Mercedes-Benz and Lexus |

**Reading rule, fixed now.** The association is called *robust within this data* only if
every specification gives a negative coefficient with a 95% interval that excludes zero.
Otherwise it is reported as *sensitive to specification*, naming the ones that fail.

**Caveat on S1.** The number of variants is observed from registrations, so it is partly
an outcome of popularity. S1 is a stress test, not a better estimate.

Even a robust association is not an elasticity or a causal effect.

## Deviations

Added after the protocol was committed; none changes a primary metric or split.

1. A descriptive OLS hedonic regression (`pricing_hedonic_ols.csv`) on vehicles with a
   combustion engine, with family-clustered errors. Not used for evaluation.
2. Part C was also estimated without BMW, Mercedes-Benz and Lexus, whose commercial names
   are engine designations. Both versions are reported.
3. Cars without a plausible length have no size band and are left out of segment totals
   (5,593 of 2,457,893).
4. The family grouping does not catch twins sold under different families: 14 of the 830
   rows share every feature with a row in another family, so unseen-family errors are
   slightly optimistic for them.
5. Part C by model family leaves 5,495 cars without a size band out of segment totals
   (5,593 by commercial name, as in deviation 3).
6. Part D result, under its own reading rule: **sensitive to specification** for model
   families (S3 and S4 intervals include zero). Raw commercial names pass all seven.
7. Release audit, 2026-12-03, after the part D results were known. The part D text says
   the rules are not changed in response to results. They were changed once, to correct
   grouping errors found by reading names and vehicle length
   ([family audit](family_audit.md)). The correction list and its 50-car threshold were
   written before the checks were rerun, and no rule was revised afterwards. Main
   coefficient: -0.571 (-1.093, -0.049) before, -0.600 (-1.150, -0.050) after. Same
   verdict, same two failing checks. Earlier outputs are kept in
   `reports/tables/pre_audit/`.
