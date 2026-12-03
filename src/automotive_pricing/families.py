"""Group Dutch commercial names into model families with explicit, auditable rules."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from . import config

RULES_PATH = config.ROOT / "configs" / "nl_model_families.toml"
NAMEPLATE = "nameplate"
ALIAS = "alias"
PATTERN = "pattern"
UNMAPPED = "unmapped"


@dataclass(frozen=True)
class MakeRules:
    prefixes: dict[tuple[str, ...], tuple[str, str]]
    patterns: tuple[tuple[re.Pattern, str], ...]


def _tokens(text: str) -> tuple[str, ...]:
    return tuple(t.rstrip("+") or t for t in text.split())


def load_rules(path: Path = RULES_PATH) -> dict[str, MakeRules]:
    with open(path, "rb") as handle:
        raw = tomllib.load(handle)
    rules = {}
    for section, body in raw.items():
        make = body.get("make", section)
        prefixes: dict[tuple[str, ...], tuple[str, str]] = {}
        for name in body.get("nameplates", []):
            prefixes[_tokens(name)] = (name, NAMEPLATE)
        for name, family in body.get("aliases", {}).items():
            key = _tokens(name)
            if key in prefixes and prefixes[key][0] != family:
                raise ValueError(f"{make}: '{name}' is both a nameplate and an alias")
            prefixes[key] = (family, ALIAS)
        patterns = tuple((re.compile(p), family) for p, family in body.get("regex", []))
        rules[make] = MakeRules(prefixes, patterns)
    return rules


def family_of(make: str, model: str, rules: dict[str, MakeRules]) -> tuple[str, str]:
    """Return (family, rule type). Longest leading run of whole words wins."""
    make_rules = rules.get(make)
    if make_rules is None:
        return model, UNMAPPED
    tokens = _tokens(model)
    if make == "MERCEDES-BENZ" and tokens[:1] == ("AMG",) and tokens[1:2] != ("GT",):
        tokens = tokens[1:]
        model = " ".join(tokens)
    for length in range(len(tokens), 0, -1):
        hit = make_rules.prefixes.get(tokens[:length])
        if hit:
            return hit
    for pattern, family in make_rules.patterns:
        if pattern.match(model):
            return family, PATTERN
    return model, UNMAPPED


def assign(vehicles: pd.DataFrame, rules: dict[str, MakeRules] | None = None) -> pd.DataFrame:
    """Add ``family`` and ``family_rule`` without changing rows or the original ``model``."""
    rules = rules or load_rules()
    pairs = vehicles[["make", "model"]].astype(str).drop_duplicates()
    mapped = [family_of(mk, md, rules) for mk, md in pairs.itertuples(index=False)]
    pairs = pairs.assign(family=[m[0] for m in mapped], family_rule=[m[1] for m in mapped])
    out = vehicles.astype({"make": str, "model": str}).merge(
        pairs, on=["make", "model"], how="left", validate="many_to_one"
    )
    if len(out) != len(vehicles):
        raise AssertionError("Family assignment changed the number of rows")
    return out
