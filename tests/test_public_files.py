"""The committed outputs stay aggregated, and the web app stays self-contained."""

import json
import re

import pandas as pd

from automotive_pricing import config
from automotive_pricing.site_export import THRESHOLD

SITE = config.ROOT / "site"
DATA = SITE / "data"
PRIVATE_FIELDS = re.compile(r"kenteken|licence_?plate|license_?plate|\bvin\b", re.IGNORECASE)


def load(name: str) -> dict:
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def frame(table: dict) -> pd.DataFrame:
    return pd.DataFrame(table["rows"], columns=table["columns"])


def test_committed_tables_have_no_vehicle_identifiers():
    paths = sorted(config.TABLES.rglob("*.csv"))
    assert paths
    for path in paths:
        header = path.read_text(encoding="utf-8").splitlines()[0]
        assert not PRIVATE_FIELDS.search(header), path.name
    for path in DATA.glob("*.json"):
        assert not PRIVATE_FIELDS.search(path.read_text(encoding="utf-8")), path.name


def test_named_dutch_groups_in_the_app_meet_the_threshold():
    cube = frame(load("market")["nl"])
    named = cube[~cube["family"].str.startswith("Other")]
    assert named["registrations"].min() >= THRESHOLD
    assert frame(load("positioning")["panel"])["registrations"].min() >= 50


def test_app_totals_match_the_saved_tables():
    cube = frame(load("market")["nl"])
    totals = pd.read_csv(config.TABLES / "nl_totals.csv").set_index("year")["registrations"]
    assert cube.groupby("year")["registrations"].sum().to_dict() == totals.to_dict()


def test_app_figures_match_the_saved_tables():
    pricing = load("pricing")
    assert len(pricing["variants"]["rows"]) == len(
        pd.read_csv(config.TABLES / "pricing_variant_estimates.csv")
    )
    shown = frame(load("positioning")["estimates"]).set_index(["unit", "id"])["coefficient"]
    saved = pd.read_csv(config.TABLES / "positioning_estimates.csv")
    saved = saved.set_index(["unit", "id"])["coefficient"]
    pd.testing.assert_series_equal(shown.sort_index(), saved.sort_index(), rtol=1e-3)


def test_app_loads_nothing_from_elsewhere():
    sources = [SITE / "index.html", SITE / "styles.css", *SITE.glob("js/*.js")]
    # Links a reader can follow are fine; anything the page would load is not.
    loads = re.compile(
        r"""(src=|url\(|@import|fetch\(|import[^\n]*from\s+)\s*["']?(https?:)?//""", re.IGNORECASE
    )
    for path in sources:
        assert not loads.search(path.read_text(encoding="utf-8")), path.name
    headers = (SITE / "_headers").read_text(encoding="utf-8")
    assert "default-src 'self'" in headers
    assert "frame-ancestors 'none'" in headers
