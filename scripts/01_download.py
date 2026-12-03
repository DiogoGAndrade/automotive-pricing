"""Download every source (resumable: existing files are kept).

Usage: python scripts/01_download.py [ademe eurostat sdes rdw]
"""

import sys

from automotive_pricing import config
from automotive_pricing.ingest import ademe, eurostat, rdw, sdes

SOURCES = {"ademe": ademe, "eurostat": eurostat, "sdes": sdes, "rdw": rdw}

if __name__ == "__main__":
    config.ensure_dirs()
    for name in sys.argv[1:] or SOURCES:
        print(f"== {name}", flush=True)
        SOURCES[name].download_raw()
