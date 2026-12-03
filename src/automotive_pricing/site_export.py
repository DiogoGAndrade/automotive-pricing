"""Public-safe JSON for the static site. Aggregates only; no row of the Dutch register."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

# Dutch names below this are folded, so rare names (including one-off builds) never appear.
# The residual "Other" groups can themselves hold fewer cars.
THRESHOLD = 10
OTHER_FAMILIES = "Other families"
OTHER_MAKES = "Other makes"
CUBE = ["year", "powertrain", "make", "family"]


def fold_small(counts: pd.DataFrame, threshold: int = THRESHOLD) -> pd.DataFrame:
    """Fold small year x powertrain x make x family counts without changing any total.

    A family under the threshold joins "Other families" of its make. A make whose whole
    year x powertrain total is under the threshold joins "Other makes".
    """

    def regroup(frame: pd.DataFrame) -> pd.DataFrame:
        return frame.groupby(CUBE, as_index=False, observed=True)["registrations"].sum()

    out = regroup(counts.astype({"powertrain": str, "make": str, "family": str}))
    out.loc[out["registrations"] < threshold, "family"] = OTHER_FAMILIES
    out = regroup(out)
    make_total = out.groupby(["year", "powertrain", "make"])["registrations"].transform("sum")
    out.loc[make_total < threshold, ["make", "family"]] = [OTHER_MAKES, OTHER_FAMILIES]
    return regroup(out)


def table(frame: pd.DataFrame, columns: list[str], digits: int = 5) -> dict:
    """Compact column list plus rows; missing values become null, never zero."""
    part = frame[columns]
    rows = []
    for record in part.itertuples(index=False, name=None):
        row = []
        for value in record:
            if pd.isna(value):
                row.append(None)
            elif isinstance(value, str | bool):
                row.append(value)
            else:
                number = float(value)
                row.append(int(number) if number.is_integer() else float(f"{number:.{digits}g}"))
        rows.append(row)
    return {"columns": columns, "rows": rows}


def write_json(path: Path, payload: dict) -> None:
    text = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    path.write_text(text + "\n", encoding="utf-8", newline="\n")
