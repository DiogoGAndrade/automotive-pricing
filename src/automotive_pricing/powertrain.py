"""One powertrain classification, applied only where the source states it explicitly."""

from __future__ import annotations

from collections.abc import Iterable

PETROL = "Petrol ICE"
DIESEL = "Diesel ICE"
HEV = "HEV"
PHEV = "PHEV"
BEV = "BEV"
OTHER = "Other"
UNKNOWN = "Unknown"

CATEGORIES = (PETROL, DIESEL, HEV, PHEV, BEV, OTHER, UNKNOWN)

# ADEME "Energie": HNR = non-rechargeable hybrid (includes mild hybrids), HR = rechargeable.
ADEME_ENERGY = {
    "ESSENCE": PETROL,
    "GAZOLE": DIESEL,
    "ESS+ELEC HNR": HEV,
    "GAZ+ELEC HNR": HEV,
    "ELEC+ESSENC HR": PHEV,
    "ELEC+GAZOLE HR": PHEV,
    "ELECTRIC": BEV,
    "SUPERETHANOL": OTHER,
    "ESS+G.P.L.": OTHER,
}


def from_ademe(energy: str | None) -> str:
    if not isinstance(energy, str):
        return UNKNOWN
    return ADEME_ENERGY.get(energy.strip().upper(), UNKNOWN)


def from_rdw(fuels: Iterable[str | None], hybrid_classes: Iterable[str | None]) -> str:
    """Classify one RDW vehicle from all of its fuel rows.

    The hybrid class (OVC / NOVC) decides plug-in versus self-charging. An electricity row
    next to a combustion fuel without a class is ambiguous and stays Unknown.
    """
    fuel_set = {f for f in fuels if isinstance(f, str) and f}
    class_set = {c for c in hybrid_classes if isinstance(c, str) and c}
    if not fuel_set:
        return UNKNOWN
    if any("FCHV" in c for c in class_set) or "Waterstof" in fuel_set:
        return OTHER
    if "OVC-HEV" in class_set:
        return PHEV
    if "NOVC-HEV" in class_set:
        return HEV
    if fuel_set == {"Elektriciteit"}:
        return BEV
    if "Elektriciteit" in fuel_set:
        return UNKNOWN
    if fuel_set == {"Benzine"}:
        return PETROL
    if fuel_set == {"Diesel"}:
        return DIESEL
    return OTHER


# SDES "CARBURANT" (France, new registrations).
SDES_FUEL = {
    "Essence - thermique": PETROL,
    "Diesel - thermique": DIESEL,
    "Essence - hybride NR": HEV,
    "Diesel - hybride NR": HEV,
    "Hybride rechargeable": PHEV,
    "Electrique et hydrogène": BEV,  # hydrogen is not separable in the source
    "Gaz et ND": OTHER,  # gas and undetermined are not separable in the source
}


def from_sdes(fuel: str | None) -> str:
    if not isinstance(fuel, str):
        return UNKNOWN
    return SDES_FUEL.get(fuel, UNKNOWN)
