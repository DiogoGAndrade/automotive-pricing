# Automotive Pricing & Market Share

[![CI](https://github.com/DiogoGAndrade/automotive-pricing/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/DiogoGAndrade/automotive-pricing/actions/workflows/ci.yml)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-5c5a54)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11+-5c5a54)

**[Live demo](https://automotive-pricing.pages.dev)** · [Case study](https://diogo-andrade-portfolio.dcsgandrade.workers.dev/projects/automotive-pricing/) · [Evaluation protocol](docs/evaluation_protocol.md)

What goes with a new car's list price, and with how often it is registered?

| | |
|---|---|
| **Problem** | List prices and registration shares are public, but spread over sources that do not line up. |
| **Solution** | A reproducible pipeline over four open sources, a price model tested on unseen model families, and a static web application. |
| **Result** | Median error of €3,140 on model families never seen in training, against €11,838 for guessing the typical price. |
| **Data** | Real open data from ADEME, RDW, SDES and Eurostat. The tests use small synthetic inputs. |
| **Limits** | **Associations, not causes.** One French price snapshot, so this is not a forecast. |

An independent portfolio project by Diogo Andrade, built only on free public data.

![The price view of the web application](docs/screenshots/prices-desktop.png)

## Findings

1. **French list prices can be estimated from specifications.** For model families not seen
   in training, the median absolute error is €3,140 (guessing the typical price: €11,838),
   within one catalogue snapshot.
2. **New registrations shifted to electrified powertrains.** Official 2025 battery-electric
   shares were 40% in the Netherlands, 23% in Portugal, 19% in France and 17% in the EU-27.
3. **Dearer model families had smaller segment shares, but not robustly.** The Dutch
   association fails two of seven checks. Grouping names into model families weakened a
   result that looked firm on raw names. That is a finding about method, reported as it is.

## Data

| Source | Country | Used for |
|---|---|---|
| ADEME Car Labelling | France | List-price model (one snapshot) |
| RDW open data | Netherlands | 2,457,893 new-car records from 2019 to 2025 still on the register |
| SDES | France | Powertrain shares |
| Eurostat | EU countries | Powertrain shares, price index for new cars |

The planned EEA registration data could not be retrieved (HTTP 503 at the time), so the
Dutch register was used. Raw data is not in this repository. Details:
[source register](docs/data_source_register.md), [licences](docs/data_licences.md),
[attribution](THIRD_PARTY.md), [data quality](reports/data_quality_report.md).

## French list prices

830 distinct variants in 187 model families, evaluated with 5 × 5-fold cross-validation that
holds out whole families.

| Model | Mean absolute error | Median absolute error | Mean % error | R² (log price) |
|---|---|---|---|---|
| Median baseline | €28,456 | €11,838 | 44.6% | −0.03 |
| Ridge on log price | €10,947 | €3,578 | 12.7% | 0.92 |
| Gradient boosting | €10,106 | €3,140 | 11.8% | 0.92 |

* The mean error is far above the median because of very expensive cars: about €61,500 for
  cars of €100,000 or more.
* Nominal 90% split-conformal intervals covered 90% (boosting) with a median width of about
  €23,000.
* This is **not a forecast**: there is one snapshot and the split is by family, not by time.
* The file does not fully document VAT, options or the date a price refers to. BMW and MINI
  are 48% of its rows (22% of distinct variants). It is not a sample of French sales.
* 14 of the 830 rows have a specification twin in another family, so these errors are
  slightly optimistic for them.

![Pricing errors](reports/figures/pricing_model_errors.png)

## Registrations and powertrains

Dutch **register cohorts**: cars still registered, grouped by the year first registered new.

| Share of the cohort | 2019 | 2025 |
|---|---|---|
| Battery electric | 12.4% | 41.0% |
| Hybrid (non-plug-in) | 7.5% | 26.3% |
| Plug-in hybrid | 1.2% | 18.1% |
| Petrol | 74.1% | 13.2% |

These are not the official market flows. Against Eurostat the register holds 87% of the 2019
total (78% for battery-electric cars) and about 100% for 2025; why cars are missing was not
verified. Official Dutch battery-electric shares were 13.8% in 2019 and 40.2% in 2025.

France and Portugal have an official break in series in 2025. France's national source is
4.9% below Eurostat that year, for a reason not established.

![Electric share](reports/figures/bev_share_countries.png)

## Price position and share (Netherlands only)

Model families are compared within year × powertrain × vehicle-length band (a segment built
for this project). Price is the median catalogue price over a family's variants, **taken the
year before** the share.

In the main estimate, a relative price 0.1 log points higher goes with a segment share about
6% lower the next year (coefficient −0.60, 95% interval −1.15 to −0.05). The median
within-segment rank correlation is −0.12, negative in 69% of 86 segments.

| Check (declared before it was run) | Model families | Raw commercial names |
|---|---|---|
| Price one year, share the next | −0.60 (−1.15, −0.05) | −1.03 (−1.64, −0.43) |
| First differences | −1.12 (−1.82, −0.41) | −1.09 (−1.77, −0.41) |
| Holding number of variants fixed | −1.11 (−1.66, −0.56) | −1.20 (−1.78, −0.62) |
| Without 2019 | −0.68 (−1.23, −0.12) | −1.09 (−1.69, −0.49) |
| Without 2019, differences | −1.35 (−2.12, −0.59) | −1.21 (−2.00, −0.41) |
| Without launch years | −0.57 (−1.15, **0.005**) | −1.01 (−1.66, −0.37) |
| Without BMW, Mercedes-Benz, Lexus | −0.55 (−1.22, **0.13**) | −0.79 (−1.49, −0.10) |

Verdict under the rule fixed in advance: **sensitive to specification**. The checks were
designed after a first result on raw names had been seen, so they are not independent
confirmation. A later [family audit](docs/family_audit.md) corrected some groupings; the main
coefficient moved from −0.57 to −0.60 and the verdict did not change.

**This is not a price elasticity.** Incentives, supply, launches, fleet and lease demand,
marketing and dealer coverage are unobserved, and price and demand can move each other.

![Price position](reports/figures/nl_price_position_vs_share.png)

## What this project does not do

* It does not establish what causes prices or market shares.
* It does not link French prices to registrations: no source allows it.
* It does not report sales, revenue or profit. Registrations are none of those.
* The model-family rules were written and audited by an AI assistant; no independent person
  has reviewed them.

## Web application

Three views drawn from aggregated JSON in `site/data/`: French list prices, market share, and
price and share. No build step, trackers or external requests.

```powershell
py -3.11 -m http.server 8765 --bind 127.0.0.1 --directory site
```

Then open http://127.0.0.1:8765.

## Tests

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m ruff check .
```

The tests use small synthetic inputs and the committed aggregates. They need no download and
run in CI.

## Reproduce the numbers

Rebuilding from the real sources needs about 200 MB of downloads and 20 minutes, mostly the
Dutch register.

```powershell
.venv\Scripts\python.exe scripts\01_download.py
.venv\Scripts\python.exe scripts\02_build.py
.venv\Scripts\python.exe scripts\03_quality.py
.venv\Scripts\python.exe scripts\04_pricing.py
.venv\Scripts\python.exe scripts\05_market.py
.venv\Scripts\python.exe scripts\06_positioning.py
.venv\Scripts\python.exe scripts\07_linkage.py
.venv\Scripts\python.exe scripts\08_export_site.py
.venv\Scripts\python.exe scripts\09_family_audit.py
```

The sources are live, so a later download can give different numbers.
`data/manifest.json` records what was retrieved, with SHA-256 hashes. Scripts 02 to 09 and
any check against real data need those downloads; CI does not run them.

## Documentation

* [Evaluation protocol](docs/evaluation_protocol.md) and its recorded deviations
* [Family audit](docs/family_audit.md)
* [Data-quality report](reports/data_quality_report.md)

This repository is a clean snapshot of a research project whose working history is kept
privately. Its commit dates therefore do not by themselves show the order in which the
protocol and the results were written.

## Licence

Code and documentation: [MIT](LICENSE). Source data and the figures derived from them keep
their sources' conditions: see [attribution](THIRD_PARTY.md).
