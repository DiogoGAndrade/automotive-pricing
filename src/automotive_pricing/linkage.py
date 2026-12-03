"""Auditable make/model linkage between two vehicle lists.

Nothing is accepted on a similarity score. Matches are exact (after normalisation) or come
from a reviewed alias table. Weaker evidence is only listed as a candidate for review.
"""

from __future__ import annotations

import pandas as pd

EXACT = "exact"
ALIAS = "reviewed_alias"
CANDIDATE = "candidate_needs_review"
AMBIGUOUS = "ambiguous"
UNMATCHED = "unmatched"
MAKE_ABSENT = "make_absent_in_reference"

ACCEPTED = (EXACT, ALIAS)


def link_models(
    left: pd.DataFrame, reference: pd.DataFrame, aliases: pd.DataFrame | None = None
) -> pd.DataFrame:
    """Classify each (make, model) of ``left`` against the models in ``reference``.

    ``left`` keeps one output row per input row, so counts attached to it cannot be
    duplicated. A candidate is a reference model whose full token sequence is a leading
    part of the left name (or the reverse); candidates are never counted as matches.
    """
    left_keys = left[["make", "model"]]
    if left_keys.duplicated().any():
        raise ValueError("left must have one row per make and model")
    known: dict[str, set[str]] = {}
    for make, model in reference[["make", "model"]].drop_duplicates().itertuples(index=False):
        known.setdefault(make, set()).add(model)
    alias_map = {}
    if aliases is not None and len(aliases):
        alias_map = {(r.make, r.model): r.reference_model for r in aliases.itertuples(index=False)}

    results = []
    for make, model in left_keys.itertuples(index=False):
        models = known.get(make)
        matched, candidates, status = None, [], UNMATCHED
        if models is None:
            status = MAKE_ABSENT
        elif model in models:
            matched, status = model, EXACT
        elif alias_map.get((make, model)) in models:
            matched, status = alias_map[(make, model)], ALIAS
        else:
            tokens = model.split()
            for other in sorted(models):
                other_tokens = other.split()
                shorter = min(len(tokens), len(other_tokens))
                if shorter and tokens[:shorter] == other_tokens[:shorter]:
                    candidates.append(other)
            if len(candidates) == 1:
                status = CANDIDATE
            elif candidates:
                status = AMBIGUOUS
        results.append((matched, status, "; ".join(candidates)))
    extra = pd.DataFrame(results, columns=["matched_model", "status", "candidates"])
    out = pd.concat([left.reset_index(drop=True), extra], axis=1)
    if len(out) != len(left):
        raise AssertionError("Linkage changed the number of rows")
    return out


def summarise(linked: pd.DataFrame, weight: str = "registrations") -> pd.DataFrame:
    """Rows and weight by status."""
    out = linked.groupby("status").agg(models=("model", "size"), weight=(weight, "sum"))
    out["model_share"] = out["models"] / out["models"].sum()
    out["weight_share"] = out["weight"] / out["weight"].sum()
    return out.rename(columns={"weight": weight}).sort_values("weight_share", ascending=False)


def review_sample(linked: pd.DataFrame, per_status: int = 15, seed: int = 42) -> pd.DataFrame:
    """Reproducible stratified sample for a human reviewer. Verdicts start empty."""
    parts = [
        group.sample(min(per_status, len(group)), random_state=seed)
        for _, group in linked.sort_values(["status", "make", "model"]).groupby("status")
    ]
    out = pd.concat(parts)[["make", "model", "status", "matched_model", "candidates"]]
    return out.assign(reviewer_verdict="", reviewer_note="")


def key_collisions(frame: pd.DataFrame, key: list[str], attribute: str) -> dict:
    """Audit a join key: how often does one key carry several values of ``attribute``?"""
    complete = frame.dropna(subset=key)
    per_key = complete.groupby(key, observed=True)[attribute].nunique()
    return {
        "key": "+".join(key),
        "rows_with_key": len(complete),
        "rows_total": len(frame),
        "distinct_keys": len(per_key),
        "share_keys_with_multiple_values": float((per_key > 1).mean()) if len(per_key) else 0.0,
    }
