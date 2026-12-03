# Data licences and reuse

Checked 2026-12-02 and again before publication on 2026-12-03. This is a project record,
not legal advice.

| Source | Licence | Commercial reuse, adaptation, redistribution | Attribution used by this project |
|---|---|---|---|
| ADEME Car Labelling | Licence Ouverte (Etalab) | Allowed | "Source: ADEME, Car Labelling, data updated 2026-11-15" |
| SDES registrations | Licence Ouverte (Etalab) | Allowed | "Source: SDES, Immatriculations de véhicules routiers, millésime 2026-02" |
| RDW open data | CC0 / public domain | Allowed | Not required; given anyway: "Source: RDW open data, retrieved 2026-12-03" |
| Eurostat | Commission reuse decision 2011/833/EU for data (CC BY 4.0 for editorial content) | Allowed with acknowledgement; third-party material and some non-EU country data excepted | "Source: Eurostat, [10.2908/road_eqr_carpda](https://doi.org/10.2908/road_eqr_carpda) and [10.2908/prc_hicp_ainr](https://doi.org/10.2908/prc_hicp_ainr), accessed 2026-12-02" |
| EEA (not retrieved) | CC BY 4.0 for EEA-owned material | Allowed, third-party content excepted | n/a |
| ECB CAR (not used) | ECB reuse policy; third-party data needs the originator's permission | Not assumed for ACEA-sourced series | n/a |

References:

* Licence Ouverte 2.0: https://www.data.gouv.fr/pages/legal/licences/etalab-2.0/
* RDW open data: https://www.rdw.nl/over-rdw/dienstverlening/open-data/algemene-informatie
* Eurostat copyright notice: https://ec.europa.eu/eurostat/web/main/help/copyright-notice
* EEA legal notice: https://www.eea.europa.eu/en/legal-notice
* ECB usage policy: https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html

What this repository redistributes:

* ADEME: 830 distinct vehicle specifications with their list price
  (`pricing_variant_estimates.csv`, `site/data/pricing.json`). Licence Ouverte 2.0 allows
  redistribution with the source and its update date. They describe car versions, not
  people.
* RDW: aggregates only. SDES: national totals computed from commune-level aggregates.
* Eurostat: EU and member-state statistics, transformed here into shares and indices.
* No EEA or ECB data.

Conditions that apply to anything published from this repository:

1. Name the source and its update date; never suggest the source endorses the results.
2. Say that figures were transformed by this project.
3. Do not publish row-level RDW data. Only aggregates leave the machine: raw files hold
   licence plates and are ignored by Git.
4. The licences cover reuse of the data. They say nothing about whether it is fit for a
   given conclusion; see the data-quality report.

Code licence: MIT ([LICENSE](../LICENSE)), chosen 2026-12-03. It covers this project's
code and documentation only. It does not relicense the source data, or the tables, figures
and `site/data` files derived from it: the source conditions above still apply to those.
