"""Make and model name normalisation. Original strings are always kept next to the result."""

from __future__ import annotations

import re
import unicodedata

# Source spelling -> canonical make. Only unambiguous spelling variants of the same brand.
MAKE_ALIASES = {
    "B M W": "BMW",
    "BMW I": "BMW",
    "MERCEDES": "MERCEDES-BENZ",
    "MERCEDES BENZ": "MERCEDES-BENZ",
    "MERCEDES AMG": "MERCEDES-BENZ",
    "VW": "VOLKSWAGEN",
    "VOLKSWAGEN VW": "VOLKSWAGEN",
    "ROLLS ROYC": "ROLLS-ROYCE",
    "ROLLS ROYCE": "ROLLS-ROYCE",
    "LAMBORGHIN": "LAMBORGHINI",
    "M G": "MG",
    "LAND ROVER": "LAND ROVER",
    "ALFA": "ALFA ROMEO",
    "DS AUTOMOBILES": "DS",
    "LYNK CO": "LYNK & CO",
    "LYNK AND CO": "LYNK & CO",
    "TESLA MOTORS": "TESLA",
    "FORD CNG TECHNIK": "FORD",
}


def clean_text(value: object) -> str:
    """Upper-case, strip accents and collapse punctuation to single spaces."""
    if not isinstance(value, str):
        return ""
    text = unicodedata.normalize("NFKD", value)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"[^A-Z0-9+]+", " ", text.upper())
    return text.strip()


def normalise_make(value: object) -> str:
    text = clean_text(value)
    return MAKE_ALIASES.get(text, text)


def normalise_model(model: object, make: object = None) -> str:
    """Normalise a commercial model name and remove a repeated make prefix.

    Trim and engine text is deliberately preserved: removing it is a matching decision,
    not a cleaning step.
    """
    text = clean_text(model)
    if not text:
        return ""
    prefixes = {clean_text(make)}
    canonical = normalise_make(make)
    prefixes.add(clean_text(canonical))
    prefixes |= {alias for alias, target in MAKE_ALIASES.items() if target == canonical}
    for prefix in sorted((p for p in prefixes if p), key=len, reverse=True):
        if text.startswith(prefix + " "):
            return text[len(prefix) + 1 :]
    return text
