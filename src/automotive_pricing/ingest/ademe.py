"""ADEME Car Labelling: a single current snapshot of new cars marketed in France."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from .. import config, download, names, powertrain

RAW_DIR = config.RAW / "ademe_car_labelling"
CSV_PATH = RAW_DIR / "ademe-car-labelling.csv"
META_PATH = RAW_DIR / "metadata.json"
OUTPUT = config.INTERIM / "ademe_variants.parquet"

# Source column -> normalised column. Original columns are kept as ``src_*``.
COLUMNS = {
    "Marque": "src_make",
    "Libellé modèle": "src_model_family",
    "Modèle": "src_model",
    "Groupe": "src_group",
    "Description Commerciale": "src_description",
    "Energie": "src_energy",
    "Carrosserie": "body",
    "Cylindrée": "displacement_cc",
    "Gamme": "gamme",
    "Puissance fiscale": "fiscal_power_cv",
    "Puissance maximale": "engine_power_kw",
    "Puissance nominale électrique": "electric_nominal_power_kw",
    "Poids à vide": "kerb_mass_kg",
    "Type de boite": "gearbox",
    "Nombre rapports": "gears",
    "Conso vitesse mixte Min": "fuel_l_100km_min",
    "Conso vitesse mixte Max": "fuel_l_100km_max",
    "Autonomie elec Min": "electric_range_a_km",
    "Autonomie elec Max": "electric_range_b_km",
    "CO2 vitesse mixte Min": "co2_g_km_min",
    "CO2 vitesse mixte Max": "co2_g_km_max",
    "Bonus-Malus": "bonus_malus_label",
    "Barème Bonus-Malus": "bonus_malus_eur",
    "Prix véhicule": "price_eur",
}

NUMERIC = (
    "displacement_cc",
    "fiscal_power_cv",
    "engine_power_kw",
    "electric_nominal_power_kw",
    "kerb_mass_kg",
    "gears",
    "fuel_l_100km_min",
    "fuel_l_100km_max",
    "electric_range_a_km",
    "electric_range_b_km",
    "co2_g_km_min",
    "co2_g_km_max",
    "bonus_malus_eur",
    "price_eur",
)


def download_raw(*, overwrite: bool = False) -> None:
    cfg = config.sources()["ademe"]
    download.fetch(cfg["metadata_url"], META_PATH, overwrite=overwrite)
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    download.fetch(
        cfg["raw_url"],
        CSV_PATH,
        overwrite=overwrite,
        extra={"dataset_id": cfg["dataset_id"], "data_updated_at": meta.get("dataUpdatedAt")},
    )


def read_raw(path: Path = CSV_PATH) -> pd.DataFrame:
    return pd.read_csv(path, sep=";", decimal=",", encoding="utf-8-sig")


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    """Normalise names and types. Rows are kept one-to-one with the source file."""
    missing = [c for c in COLUMNS if c not in raw.columns]
    if missing:
        raise ValueError(f"ADEME schema changed, missing columns: {missing}")
    out = raw[list(COLUMNS)].rename(columns=COLUMNS).copy()
    for column in NUMERIC:
        out[column] = pd.to_numeric(out[column], errors="coerce")
    out["make"] = out["src_make"].map(names.normalise_make)
    out["model"] = [
        names.normalise_model(m, mk)
        for m, mk in zip(out["src_model"], out["src_make"], strict=True)
    ]
    out["model_family"] = [
        names.normalise_model(m, mk) or str(m)
        for m, mk in zip(out["src_model_family"], out["src_make"], strict=True)
    ]
    # BMW and MINI sell models with the make name itself as the family label.
    out["model_family"] = out["model_family"].replace("", "UNSPECIFIED")
    out["powertrain"] = out["src_energy"].map(powertrain.from_ademe)
    out["co2_g_km"] = out[["co2_g_km_min", "co2_g_km_max"]].mean(axis=1)
    out["fuel_l_100km"] = out[["fuel_l_100km_min", "fuel_l_100km_max"]].mean(axis=1)
    # The source's Min/Max range columns are not consistently ordered, so take the midpoint.
    out["electric_range_km"] = out[["electric_range_a_km", "electric_range_b_km"]].mean(axis=1)
    out["country"] = "FR"
    out["price_type"] = "list price, basis undocumented"
    if (out["price_eur"].dropna() <= 0).any():
        raise ValueError("Non-positive prices in ADEME file")
    return out


def build() -> pd.DataFrame:
    config.ensure_dirs()
    out = clean(read_raw())
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    out["snapshot_date"] = str(meta.get("dataUpdatedAt", ""))[:10]
    out.to_parquet(OUTPUT, index=False)
    return out
