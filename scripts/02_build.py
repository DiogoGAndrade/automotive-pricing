"""Build validated intermediate tables from the raw files."""

import json

from automotive_pricing import config
from automotive_pricing.ingest import ademe, eurostat, rdw, sdes

if __name__ == "__main__":
    config.ensure_dirs()
    variants = ademe.build()
    registrations, hicp = eurostat.build()
    french = sdes.build()
    dutch = rdw.build()
    summary = {
        "ademe_rows": len(variants),
        "eurostat_registration_cells": len(registrations),
        "eurostat_hicp_cells": len(hicp),
        "sdes_fuel_year_cells": len(french),
        "rdw": dutch,
    }
    (config.TABLES / "build_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(summary, indent=2))
