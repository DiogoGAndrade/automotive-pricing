# Data-quality report

Retrieved 2026-12-02. Numbers come from `reports/tables/`; rebuild with `scripts/02` to `09`.

## ADEME Car Labelling (France, list prices)

| Check | Result |
|---|---|
| Rows / columns | 3,604 / 52; snapshot 2026-11-15 |
| Price field | `Prix véhicule`, present on every row; €10,990 to €1,586,530 |
| Median price | €41,467 over rows; €38,831 over distinct variants |
| Repeats | About 1,300 exact repeats; 830 distinct feature-and-price rows |
| Coverage | 37 makes, 187 model families |
| Brand balance | BMW 37% of rows, MINI 10% (together 48% of rows, 22% of distinct variants). Volkswagen, Mercedes-Benz and Audi are thin. |
| Missing | Engine power 3.7% (battery-electric cars have none), CO2 5.5% minimum / 3.7% maximum, electric range 91% |
| Odd fields | Electric-range `Min` and `Max` are not consistently ordered; the midpoint is used |
| Price basis | **Undocumented** (VAT, options, discounts, registration tax, date) |
| Hybrids | `HNR` mixes mild and full hybrids, so "HEV" here includes mild hybrids |

Spearman correlation with price: engine power 0.90, kerb mass 0.87, displacement 0.65,
CO2 0.55 (`ademe_spearman.csv`).

**Consequence.** Suitable for a cross-sectional model of list prices *within this file*.
Not a representative or sales-weighted picture of the French market, and not a time series.

![Price distribution](figures/price_distribution_fr.png)
![Price and power](figures/price_vs_power_fr.png)

## RDW (Netherlands, vehicle level)

2,457,893 new passenger cars, 2019 to 2025; no duplicate plates; 11 without a fuel record.

| Check | Result |
|---|---|
| Catalogue price | Missing on 0.02%. 65 values are below €5,000 or above €1 million (for example €40); they are kept |
| Type approval | Present on about 99% |
| Powertrain | At most 3 unclassified vehicles in any year |
| Body | Includes about 17,600 motorhomes (`kampeerwagen`), 0.7% |
| Makes | 196 spellings; makes outside the top 40 hold 0.9% (many are motorhome converters) |
| Model names | **Free text.** Several makes encode battery, power or trim (`ELROQ 60`, `ELROQ 85`, `ID 4 PRO 210KW`, BMW engine designations), so shares by raw name are fragmented. Model families (`configs/nl_model_families.toml`) group them |
| Model families | Written rules cover 97.5% of registrations (nameplate 92.9%, pattern 2.6%, alias 2.0%); 2.5% keep their own name. 3,562 make and name pairs become 2,622 families. Coverage is not accuracy. The assistant audited the rules ([family audit](../docs/family_audit.md)); **no independent person has** |
| Price within one key | Among type-approval/variant/version/year groups with 5 or more cars, the median (max − min)/median price is 12%. The catalogue price evidently varies with something beyond the key, probably options or price revisions (not documented) |

### Reconciliation with Eurostat (new passenger cars)

| Year | RDW / Eurostat, total | RDW / Eurostat, battery electric |
|---|---|---|
| 2019 | 87.0% | 78.1% |
| 2020 | 93.1% | 93.6% |
| 2021 | 95.2% | 95.6% |
| 2022 | 97.1% | 97.4% |
| 2023 | 98.3% | 99.0% |
| 2024 | 99.0% | 99.8% |
| 2025 | 100.3% | 102.1% |

The gap grows with age. Removal of vehicles from a stock register, for example through
export or scrapping, could produce this, but the missing cars were **not traced and the cause
is not verified**. **2019 shares may be biased**, most visibly for battery-electric cars.
Read changes from 2019 with that caveat. The RDW figures describe cohorts still on the
register, not the registration flow of each year, and the recorded catalogue price is not
shown by the metadata to be the price list in force that year.

## SDES (France)

Aggregated counts, no make or model. Compared with Eurostat: identical totals 2019 to 2022,
−1.3% in 2023, −1.5% in 2024, −4.9% in 2025. Eurostat flags a **break in series** for
France in 2025. The cause of the gap has not been established.

## Eurostat

* Break flags in 2025 for France and Portugal; all flags are in `europe_registration_flags.csv`.
* Energy detail is incomplete for some countries and years, including the EU aggregate, so
  category shares carry an "Other or not reported" residual. Missing is never set to zero.
* Flags in this retrieval are break in series, estimated and imputed; none is provisional.
* The Netherlands reports zero petrol plug-ins while RDW shows 18% plug-in hybrids in 2025:
  its Eurostat "HEV" figure appears to contain plug-ins. Do not compare HEV/PHEV across
  countries without checking this.
* A few countries have energy parts that slightly exceed the total (small negative
  residuals, for example Luxembourg 2025: −233).

## Linkage and alignment

The name linkage is exploratory, its candidate matches have no human review, and **no
conclusion in this project depends on it**. French and Dutch prices are not compared.

| Pairing | Country | Period | Verdict |
|---|---|---|---|
| ADEME price ↔ SDES registrations | FR / FR | 2026 snapshot / up to 2025 | Not possible: SDES has no make or model, and periods differ |
| ADEME price ↔ RDW registrations | FR / NL | differ | Not defensible: different market and tax system |
| RDW price ↔ RDW registrations | NL / NL | same record | Used |
| ADEME or RDW ↔ EEA registrations | n/a | n/a | Not assessed: EEA unavailable |

Name linkage was tested between RDW 2025 models and ADEME models, only to measure how well
names join (`linkage_summary.csv`): exact normalised matches cover 99 of 1,505 RDW models
and 31.6% of registrations; 6.6% sit in candidates needing review; the rest are unmatched.
134 of 178 ADEME models have an exact counterpart. Unmatched RDW models are heavier,
dearer and more often electric (`linkage_matched_vs_unmatched.csv`), so a name-joined
sample would be selective.

Structured keys look far better for a future EEA join: only 0.7% of
type-approval/variant/version keys carry more than one commercial name, against 43% for
type approval alone.
