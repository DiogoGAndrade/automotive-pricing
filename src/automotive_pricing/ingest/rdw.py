"""RDW open data (Netherlands): one row per registered vehicle, with catalogue price.

A "new" car here is a passenger car whose first admission date equals its first Dutch
registration date. The register is a current stock snapshot, so vehicles removed
from it since then (for example on export or scrapping) are missing from older cohorts.

Licence plates are used only to join the fuel table and are not carried into outputs.
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path

import duckdb
import pandas as pd

from .. import config, download, names, powertrain

RAW_DIR = config.RAW / "rdw"
OUTPUT = config.INTERIM / "nl_new_cars.parquet"
FUEL_OUTPUT = config.INTERIM / "nl_fuel.parquet"

VEHICLE_COLUMNS = (
    "kenteken",
    "merk",
    "handelsbenaming",
    "inrichting",
    "datum_eerste_toelating",
    "catalogusprijs",
    "bruto_bpm",
    "cilinderinhoud",
    "massa_ledig_voertuig",
    "lengte",
    "europese_voertuigcategorie",
    "typegoedkeuringsnummer",
    "variant",
    "uitvoering",
    "export_indicator",
    "taxi_indicator",
)
FUEL_COLUMNS = (
    "kenteken",
    "brandstof_volgnummer",
    "brandstof_omschrijving",
    "klasse_hybride_elektrisch_voertuig",
    "nettomaximumvermogen",
    "netto_max_vermogen_elektrisch",
    "nominaal_continu_maximumvermogen",
    "emissie_co2_gecombineerd_wltp",
    "emis_co2_gewogen_gecombineerd_wltp",
    "actie_radius_enkel_elektrisch_wltp",
)


def _count_rows(path: Path) -> int:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        return max(sum(1 for _ in handle) - 1, 0)


def _fetch_page(url: str, params: dict, dest: Path) -> int:
    """Download one CSV page, store it gzip-compressed and return its row count."""
    if not dest.exists():
        tmp = dest.with_name(dest.name.removesuffix(".gz"))
        download.fetch(url, tmp, params, overwrite=True)
        with open(tmp, "rb") as source, gzip.GzipFile(dest, "wb", mtime=0) as target:
            while block := source.read(1 << 20):
                target.write(block)
        tmp.unlink()
        manifest = download.load_manifest()
        manifest["files"].pop(tmp.relative_to(config.ROOT).as_posix(), None)
        config.MANIFEST.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
        )
        download.record(dest, url, params, {"rows": _count_rows(dest)})
    return _count_rows(dest)


def download_metadata() -> None:
    cfg = config.sources()["rdw"]
    for dataset in (cfg["vehicles_id"], cfg["fuel_id"]):
        download.fetch(f"{cfg['metadata_url']}/{dataset}.json", RAW_DIR / f"{dataset}.json")


def vehicle_where(year: int) -> str:
    return (
        "voertuigsoort='Personenauto' "
        f"AND datum_eerste_toelating between {year}0101 and {year}1231 "
        "AND datum_eerste_toelating = datum_eerste_tenaamstelling_in_nederland"
    )


def download_vehicles(years: range) -> None:
    cfg = config.sources()["rdw"]
    url = f"{cfg['base_url']}/{cfg['vehicles_id']}.csv"
    size = cfg["vehicle_page_size"]
    for year in years:
        page = 0
        while True:
            dest = RAW_DIR / f"vehicles_{year}_{page:03d}.csv.gz"
            params = {
                "$select": ",".join(VEHICLE_COLUMNS),
                "$where": vehicle_where(year),
                "$order": "kenteken",
                "$limit": size,
                "$offset": page * size,
            }
            rows = _fetch_page(url, params, dest)
            print(f"rdw vehicles {year} page {page}: {rows} rows", flush=True)
            if rows < size:
                break
            page += 1


def download_fuel() -> None:
    """Download the fuel table page by page (it cannot be filtered by vehicle type)."""
    cfg = config.sources()["rdw"]
    url = f"{cfg['base_url']}/{cfg['fuel_id']}.csv"
    size = cfg["fuel_page_size"]
    page = 0
    while True:
        dest = RAW_DIR / f"fuel_{page:03d}.csv.gz"
        params = {
            "$select": ",".join(FUEL_COLUMNS),
            "$order": "kenteken,brandstof_volgnummer",
            "$limit": size,
            "$offset": page * size,
        }
        rows = _fetch_page(url, params, dest)
        print(f"rdw fuel page {page}: {rows} rows", flush=True)
        if rows < size:
            break
        page += 1


def download_raw() -> None:
    study = config.sources()["study"]
    download_metadata()
    download_vehicles(range(study["first_year"], study["last_full_year"] + 1))
    download_fuel()


def _classify(frame: pd.DataFrame) -> pd.Series:
    """Map the distinct (fuel set, class set) combinations, which are few."""
    keys = list(zip(frame["fuel_set"], frame["class_set"], strict=True))
    table = {key: powertrain.from_rdw(key[0].split("|"), key[1].split("|")) for key in set(keys)}
    return pd.Series([table[key] for key in keys], index=frame.index)


def build(raw_dir: Path = RAW_DIR, output: Path = OUTPUT) -> dict:
    """Join vehicles to their fuel rows in DuckDB and write one row per vehicle."""
    config.ensure_dirs()
    con = duckdb.connect()
    con.execute("SET memory_limit='4GB'")
    con.execute("SET preserve_insertion_order=false")
    vehicles = (raw_dir / "vehicles_*.csv.gz").as_posix()
    fuel = (raw_dir / "fuel_*.csv.gz").as_posix()
    con.execute(
        f"CREATE TABLE v AS SELECT * FROM read_csv('{vehicles}', header=true, "
        "all_varchar=true, union_by_name=true)"
    )
    total = con.execute("SELECT count(*) FROM v").fetchone()[0]
    distinct = con.execute("SELECT count(DISTINCT kenteken) FROM v").fetchone()[0]
    if total != distinct:
        con.execute("CREATE OR REPLACE TABLE v AS SELECT DISTINCT * FROM v")
    con.execute(
        f"""
        CREATE TABLE f AS
        SELECT r.* FROM read_csv('{fuel}', header=true, all_varchar=true, union_by_name=true) r
        SEMI JOIN v USING (kenteken)
        """
    )
    con.execute(
        """
        CREATE TABLE fa AS
        SELECT kenteken,
          string_agg(DISTINCT coalesce(brandstof_omschrijving, ''), '|'
                     ORDER BY coalesce(brandstof_omschrijving, '')) AS fuel_set,
          string_agg(DISTINCT coalesce(klasse_hybride_elektrisch_voertuig, ''), '|'
                     ORDER BY coalesce(klasse_hybride_elektrisch_voertuig, '')) AS class_set,
          max(try_cast(nettomaximumvermogen AS DOUBLE)) AS engine_power_kw,
          max(try_cast(netto_max_vermogen_elektrisch AS DOUBLE)) AS electric_power_kw,
          max(coalesce(try_cast(emis_co2_gewogen_gecombineerd_wltp AS DOUBLE),
                       try_cast(emissie_co2_gecombineerd_wltp AS DOUBLE))) AS co2_wltp_g_km,
          max(try_cast(actie_radius_enkel_elektrisch_wltp AS DOUBLE)) AS electric_range_km
        FROM f GROUP BY kenteken
        """
    )
    joined = con.execute(
        """
        SELECT
          try_cast(substr(v.datum_eerste_toelating, 1, 4) AS INTEGER) AS year,
          try_cast(substr(v.datum_eerste_toelating, 5, 2) AS INTEGER) AS month,
          v.merk AS src_make,
          v.handelsbenaming AS src_model,
          v.inrichting AS body,
          try_cast(v.catalogusprijs AS DOUBLE) AS catalogue_price_eur,
          try_cast(v.bruto_bpm AS DOUBLE) AS gross_bpm_eur,
          try_cast(v.cilinderinhoud AS DOUBLE) AS displacement_cc,
          try_cast(v.massa_ledig_voertuig AS DOUBLE) AS kerb_mass_kg,
          try_cast(v.lengte AS DOUBLE) AS length_cm,
          v.europese_voertuigcategorie AS eu_category,
          v.typegoedkeuringsnummer AS type_approval,
          v.variant AS variant,
          v.uitvoering AS version,
          v.export_indicator AS export_indicator,
          v.taxi_indicator AS taxi_indicator,
          coalesce(fa.fuel_set, '') AS fuel_set,
          coalesce(fa.class_set, '') AS class_set,
          fa.engine_power_kw, fa.electric_power_kw, fa.co2_wltp_g_km, fa.electric_range_km
        FROM v LEFT JOIN fa USING (kenteken)
        """
    ).df()
    con.close()
    if len(joined) != distinct:
        raise ValueError(f"Fuel join changed the row count: {distinct} -> {len(joined)}")

    joined["powertrain"] = _classify(joined)
    pairs = joined[["src_make", "src_model"]].drop_duplicates()
    pairs = pairs.assign(
        make=pairs["src_make"].map(names.normalise_make),
        model=[
            names.normalise_model(m, mk)
            for m, mk in zip(pairs["src_model"], pairs["src_make"], strict=True)
        ],
    )
    out = joined.merge(pairs, on=["src_make", "src_model"], how="left", validate="many_to_one")
    if len(out) != len(joined):
        raise ValueError("Name normalisation changed the row count")
    out["country"] = "NL"
    for column in (
        "src_make",
        "make",
        "body",
        "powertrain",
        "fuel_set",
        "class_set",
        "country",
        "eu_category",
    ):
        out[column] = out[column].astype("category")
    out.to_parquet(output, index=False)
    return {
        "vehicle_rows_downloaded": total,
        "vehicle_rows_unique": distinct,
        "rows_written": len(out),
        "rows_without_fuel": int((out["fuel_set"] == "").sum()),
    }
