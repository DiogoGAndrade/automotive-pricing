"""Public-safety checks on the export logic and on the committed site data."""

import json
import re

import pandas as pd
import pytest

from automotive_pricing import config, site_export

DATA = config.ROOT / "site" / "data"


def _counts(rows):
    return pd.DataFrame(rows, columns=[*site_export.CUBE, "registrations"])


def test_fold_small_keeps_totals_and_hides_small_names():
    counts = _counts(
        [
            (2025, "BEV", "A", "big", 100),
            (2025, "BEV", "A", "rare one", 3),
            (2025, "BEV", "A", "rare two", 4),
            (2025, "BEV", "SOME PERSON", "own build", 1),
            (2025, "HEV", "B", "x", 6),
            (2025, "HEV", "B", "y", 7),
        ]
    )
    out = site_export.fold_small(counts)
    assert out["registrations"].sum() == counts["registrations"].sum()
    assert "SOME PERSON" not in set(out["make"])
    assert not {"rare one", "rare two", "own build", "x", "y"} & set(out["family"])
    by_make = out.set_index(["make", "family"])["registrations"]
    assert by_make["A", site_export.OTHER_FAMILIES] == 7
    # B has 13 in total, so the make stays and only its families are folded.
    assert by_make["B", site_export.OTHER_FAMILIES] == 13
    assert by_make[site_export.OTHER_MAKES, site_export.OTHER_FAMILIES] == 1


def test_table_turns_missing_into_null_not_zero():
    frame = pd.DataFrame({"a": ["x", None], "b": [1.0, float("nan")]})
    assert site_export.table(frame, ["a", "b"])["rows"] == [["x", 1], [None, None]]


def _load(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def _frame(block):
    return pd.DataFrame(block["rows"], columns=block["columns"])


@pytest.mark.parametrize("name", ["meta", "pricing", "market", "positioning"])
def test_site_files_hold_no_identifiers_or_local_paths(name):
    text = (DATA / f"{name}.json").read_text(encoding="utf-8")
    json.loads(text)
    assert "kenteken" not in text.lower()
    assert "NaN" not in re.sub(r'"[^"]*"', '""', text)
    assert not re.search(r"[A-Za-z]:\\\\|/Users/|@[\w-]+\.\w+", text)


def test_dutch_cube_has_no_small_named_cells_and_matches_totals():
    market = _load("market")
    cube = _frame(market["nl"])
    named = cube[cube["family"] != site_export.OTHER_FAMILIES]
    assert named["registrations"].min() >= market["threshold"]
    makes = cube[cube["make"] != site_export.OTHER_MAKES]
    assert makes.groupby(["year", "powertrain", "make"])["registrations"].sum().min() >= 10
    totals = pd.read_csv(config.TABLES / "nl_totals.csv").set_index("year")["registrations"]
    assert cube.groupby("year")["registrations"].sum().to_dict() == totals.to_dict()


def test_positioning_panel_respects_minimum_cell():
    panel = _frame(_load("positioning")["panel"])
    assert panel["registrations"].min() >= 50
