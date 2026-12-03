# Data source register

Audit and retrieval date: **2026-12-02**. All sources are free and need no account, key or
payment. Exact request parameters, byte sizes and SHA-256 hashes are in
[`data/manifest.json`](../data/manifest.json). Licences: [data_licences.md](data_licences.md).

## Used

### 1. ADEME Car Labelling (France): list prices

| Field | Value |
|---|---|
| Organisation | ADEME, from UTAC type-approval data completed by ADEME |
| Page | https://data.ademe.fr/datasets/ademe-car-labelling |
| Endpoint | `https://data.ademe.fr/data-fair/api/v1/datasets/ademe-car-labelling/raw` |
| Dataset id / version | `ademe-car-labelling`; data updated 2026-11-15 (file MD5 `6f7902273fec24728f2c58d3d69a5394`) |
| Licence | Licence Ouverte / Open Licence (Etalab) |
| Geography / period | France; one current snapshot, no history |
| Granularity | One row per marketed version: 3,604 rows, 52 columns, 1.1 MB |
| Variables used | make, model, family, description, energy, body, displacement, power, mass, gearbox, consumption, electric range, CO2, `Prix véhicule` |
| Price definition | The lexicon says only "en euros (si disponible)". The Car Labelling glossary calls it a sale price supplied by ADEME. **VAT, options, discounts, registration tax and reference date are not documented.** |
| Limitations | Very uneven brand coverage (BMW 37% of rows, MINI 10%; Volkswagen, Mercedes and Audi have few models). Many exact repeats. Not a registration-weighted or representative sample of the French market. |
| Cost | Free |

### 2. RDW open data (Netherlands): registrations with catalogue price

Added as the permitted alternative while the EEA services were unavailable. It is outside
the originally preferred country scope.

| Field | Value |
|---|---|
| Organisation | RDW (Dutch vehicle authority) |
| Pages | https://opendata.rdw.nl/d/m9d7-ebf2 and https://opendata.rdw.nl/d/8ys7-d773 |
| Endpoints | `https://opendata.rdw.nl/resource/m9d7-ebf2.csv` (vehicles), `.../8ys7-d773.csv` (fuel), SoQL queries |
| Dataset ids / version | `m9d7-ebf2`, `8ys7-d773`; retrieved 2026-12-02 to 2026-12-03 (updated daily) |
| Licence | CC0 / public domain |
| Geography / period | Netherlands; retrieved first registrations 2019-01-01 to 2025-12-31 |
| Granularity | One row per vehicle (vehicle table); one row per vehicle and fuel (fuel table, about 17.1 million rows in total) |
| Filter | `voertuigsoort='Personenauto'` and first admission date = first Dutch registration date |
| Variables used | make, commercial name, body, first admission date, catalogue price, gross BPM, displacement, mass, length, type approval, variant, version, fuel, hybrid class, power, CO2, electric range |
| Price definition | RDW thesaurus: based on importer information, net list price plus VAT (BTW) and registration tax (BPM). Option treatment is not stated. Not a transaction price; discounts and incentives are not reflected. https://www.begrippenxl.nl/rdw/nl/page/v17 |
| Limitations | A current stock snapshot: vehicles removed since registration are missing, more for older years (see reconciliation). Commercial names are free text; for some makes they are engine designations. BPM depends on CO2 and changes over time, so prices are not tax-neutral. |
| Personal data | Licence plates are used only to join the two tables. They are not written to processed or published files. Raw files stay local and ignored by Git. |
| Cost | Free |

### 3. SDES vehicle registrations (France): powertrain totals

| Field | Value |
|---|---|
| Organisation | SDES, French Ministry for Ecological Transition |
| Page | https://www.data.gouv.fr/datasets/immatriculations-de-vehicules-routiers |
| Endpoint | `https://data.statistiques.developpement-durable.gouv.fr/dido/api/v1/datafiles/47354cb5-a501-446c-a4f7-1840d6e92f05/csv?millesime=2026-02&GROUPE=eq:VP` |
| Dataset id / version | dataset `682c30aad455a8571c7d00fe`, millésime 2026-02 |
| Licence | Licence Ouverte (Etalab) |
| Geography / period | France by commune; 2010 to 2025 (2019 to 2025 used) |
| Granularity | **Aggregated counts**: commune × fuel × user status, one column per year |
| Count field | `IMMAT_<year>`; row counts are meaningless |
| Variables | fuel, user status (company/private), vehicle group; **no make or model** |
| Notes | New vehicles include dealer demonstrators. Gas and undetermined fuels are merged; hydrogen is merged with electric. |
| Cost | Free |

### 4. Eurostat: European powertrain registrations

| Field | Value |
|---|---|
| Dataset id | `road_eqr_carpda`, new passenger cars by type of motor energy (updated 2026-12-02) |
| Endpoint | `https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/road_eqr_carpda` |
| Geography / period | EU-27 and member states; annual 2019 to 2025 |
| Granularity | Country × year × motor energy; `TOTAL` is the denominator |
| Limitations | Not every country reports every energy code (the Netherlands shows no petrol plug-ins separately, so its HEV figure appears to include them). Break (`b`) and other flags are kept in `reports/tables/europe_registration_flags.csv`. Compiled from national sources with national definitions. |
| Cost | Free |

### 5. Eurostat HICP: new motor cars

| Field | Value |
|---|---|
| Dataset id | `prc_hicp_ainr` (ECOICOP version 2), `coicop18=CP07111` (updated 2026-09-17) |
| Endpoint | `https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_ainr` |
| Use | Separate macroeconomic context only. An index, **not** a euro price, with no brand detail. |
| Cost | Free |

## Investigated and not used

| Source | Finding |
|---|---|
| EEA passenger-car CO2 monitoring (https://co2cars.apps.eea.europa.eu/) | **Blocked by an outage.** `discodata.eea.europa.eu` and `sdi.eea.europa.eu` returned HTTP 503 ("temporary disruption") on repeated tries; the app host failed the TLS handshake. No data was retrieved, so no schema claim is made here. The catalogue lists final datasets up to 2024. EEA content is CC BY with third-party exceptions. Retry in the next milestone. |
| ADEME historical files on data.gouv.fr ("Émissions de CO2 et de polluants des véhicules commercialisés en France") | Cover 2001 to 2015. The 2015 file was opened: technical and emission fields, **no price column**. The 2014 download link returned 404. So there is no price history from this source. |
| ECB `CAR` series | Country-level registration counts. Series metadata names ACEA as provider for at least the unadjusted series, and ECB free reuse excludes third-party data without the originator's permission. Not needed given Eurostat. |
