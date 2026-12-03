"""Eurostat: new passenger cars by motor energy, and the HICP index for new motor cars."""

from __future__ import annotations

import itertools
import json
from pathlib import Path

import pandas as pd

from .. import config, download

RAW_DIR = config.RAW / "eurostat"
REGISTRATIONS_PATH = RAW_DIR / "road_eqr_carpda.json"
HICP_PATH = RAW_DIR / "prc_hicp_ainr_cp07111.json"
REGISTRATIONS_OUTPUT = config.INTERIM / "eurostat_registrations.parquet"
HICP_OUTPUT = config.INTERIM / "eurostat_hicp_new_cars.parquet"


def download_raw(*, overwrite: bool = False) -> None:
    cfg = config.sources()["eurostat"]
    study = config.sources()["study"]
    common = {
        "format": "JSON",
        "lang": "EN",
        "geo": study["eurostat_geos"],
        "sinceTimePeriod": str(study["first_year"]),
    }
    download.fetch(
        f"{cfg['base_url']}/{cfg['registrations_id']}",
        REGISTRATIONS_PATH,
        common,
        overwrite=overwrite,
        extra={"dataset_id": cfg["registrations_id"]},
    )
    download.fetch(
        f"{cfg['base_url']}/{cfg['hicp_id']}",
        HICP_PATH,
        {**common, "coicop18": cfg["hicp_coicop"]},
        overwrite=overwrite,
        extra={"dataset_id": cfg["hicp_id"]},
    )


def parse_jsonstat(payload: dict) -> pd.DataFrame:
    """Flatten a JSON-stat 2.0 response. Absent cells stay absent (never zero)."""
    ids = payload["id"]
    categories = []
    for dim in ids:
        index = payload["dimension"][dim]["category"]["index"]
        categories.append(sorted(index, key=index.get))
    values = payload.get("value", {})
    status = payload.get("status", {})
    rows = []
    for position, combo in enumerate(itertools.product(*categories)):
        key = str(position)
        if key not in values and key not in status:
            continue
        row = dict(zip(ids, combo, strict=True))
        row["value"] = values.get(key)
        row["flag"] = status.get(key, "")
        rows.append(row)
    return pd.DataFrame(rows, columns=[*ids, "value", "flag"])


def _load(path: Path) -> tuple[pd.DataFrame, str]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return parse_jsonstat(payload), str(payload.get("updated", ""))[:10]


def build() -> tuple[pd.DataFrame, pd.DataFrame]:
    config.ensure_dirs()
    registrations, updated = _load(REGISTRATIONS_PATH)
    registrations = registrations.rename(columns={"time": "year", "value": "registrations"})
    registrations["year"] = registrations["year"].astype(int)
    registrations["source_updated"] = updated
    registrations.to_parquet(REGISTRATIONS_OUTPUT, index=False)

    hicp, updated = _load(HICP_PATH)
    hicp = hicp.rename(columns={"time": "year"})
    hicp["year"] = hicp["year"].astype(int)
    hicp["source_updated"] = updated
    hicp.to_parquet(HICP_OUTPUT, index=False)
    return registrations, hicp
