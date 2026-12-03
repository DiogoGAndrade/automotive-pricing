"""Project paths and source configuration. All paths are relative to the repository root."""

from __future__ import annotations

import tomllib
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RAW = DATA / "raw"
INTERIM = DATA / "interim"
PROCESSED = DATA / "processed"
MANIFEST = DATA / "manifest.json"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
TABLES = REPORTS / "tables"


@lru_cache
def sources() -> dict:
    """Return the parsed ``configs/sources.toml``."""
    with open(ROOT / "configs" / "sources.toml", "rb") as handle:
        return tomllib.load(handle)


def ensure_dirs() -> None:
    for path in (RAW, INTERIM, PROCESSED, FIGURES, TABLES):
        path.mkdir(parents=True, exist_ok=True)
