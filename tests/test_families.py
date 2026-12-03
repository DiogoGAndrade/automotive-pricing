"""Model-family rules on representative Dutch commercial names."""

import pandas as pd
import pytest

from automotive_pricing import families

RULES = families.load_rules()


@pytest.mark.parametrize(
    ("make", "model", "expected"),
    [
        ("VOLKSWAGEN", "ID 3 PRO 150 KW", "ID 3"),
        ("VOLKSWAGEN", "E GOLF", "GOLF"),
        ("SKODA", "ELROQ 60", "ELROQ"),
        ("SKODA", "ELROQ 85", "ELROQ"),
        ("TOYOTA", "YARIS CROSS", "YARIS CROSS"),
        ("TOYOTA", "YARIS HYBRID", "YARIS"),
        ("KIA", "XCEED", "XCEED"),
        ("BMW", "118I", "1 SERIES"),
        ("BMW", "M340D XDRIVE", "3 SERIES"),
        ("BMW", "M3", "M3"),
        ("BMW", "IX1 EDRIVE20", "IX1"),
        ("BMW", "I3S", "I3"),
        ("MERCEDES-BENZ", "GLC 300 E 4MATIC", "GLC"),
        ("MERCEDES-BENZ", "A 180 D", "A"),
        ("MERCEDES-BENZ", "AMG A 35", "A"),
        ("MERCEDES-BENZ", "AMG GT 63", "AMG GT"),
        ("AUDI", "Q4 SPORTBACK 45 E TRON", "Q4"),
        ("AUDI", "E TRON GT", "E TRON GT"),
        ("AUDI", "E TRON SPORTBACK 55", "E TRON"),
        ("OPEL", "ASTRA SPORTS TOURER+", "ASTRA"),
        ("OPEL", "CROSSLAND X", "CROSSLAND"),
        ("MINI", "COOPER SE", "HATCH"),
        ("MINI", "COUNTRYMAN COOPER S", "COUNTRYMAN"),
        ("FORD", "MUSTANG MACH E", "MUSTANG MACH E"),
        ("CITROEN", "E C3 AIRCROSS", "C3 AIRCROSS"),
        ("LEXUS", "UX250H", "UX"),
        ("LAND ROVER", "RANGE ROVER SPORT", "RANGE ROVER SPORT"),
        ("RENAULT", "5 E TECH ELECTRIC", "5"),
        # Corrections from the release audit.
        ("MAZDA", "MAZDA2 HYBRID", "MAZDA2 HYBRID"),
        ("MAZDA", "MAZDA2", "MAZDA2"),
        ("TOYOTA", "PRIUS PLUS", "PRIUS PLUS"),
        ("TOYOTA", "PRIUS PHEV", "PRIUS"),
        ("CITROEN", "C4 PICASSO", "C4 PICASSO"),
        ("MINI", "JCW COUNTRYMAN ALL4", "COUNTRYMAN"),
        ("MINI", "JCW", "JCW BODY UNKNOWN"),
        ("AUDI", "RS 3 SPORTBACK", "RS3"),
        ("AUDI", "SQ6 SB E TRON", "SQ6"),
        ("PEUGEOT", "E RIFTER", "RIFTER"),
        ("JAECOO", "JAECOO7 PHEV", "JAECOO7"),
    ],
)
def test_family_rules(make, model, expected):
    assert families.family_of(make, model, RULES)[0] == expected


def test_unknown_names_keep_their_name_and_are_marked():
    assert families.family_of("FIAT", "SOMETHING NEW", RULES) == ("SOMETHING NEW", "unmapped")
    assert families.family_of("UNLISTED MAKE", "X 1", RULES) == ("X 1", "unmapped")
    # A nameplate must match whole words: "500X" is not "500".
    assert families.family_of("FIAT", "500X", RULES)[0] == "500X"


def test_assign_keeps_rows_and_original_model():
    frame = pd.DataFrame({"make": ["SKODA", "SKODA"], "model": ["ELROQ 60", "ELROQ 60"]})
    out = families.assign(frame, RULES)
    assert len(out) == 2
    assert out["model"].tolist() == ["ELROQ 60", "ELROQ 60"]
    assert out["family"].tolist() == ["ELROQ", "ELROQ"]
