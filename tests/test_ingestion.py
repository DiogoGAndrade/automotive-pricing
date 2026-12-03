"""Ingestion tests on small synthetic fixtures (no network, no real data)."""

import gzip

import pandas as pd
import pytest

from automotive_pricing import config, download, names, powertrain
from automotive_pricing.ingest import ademe, eurostat, rdw, sdes


@pytest.mark.parametrize(
    ("energy", "expected"),
    [
        ("ESSENCE", powertrain.PETROL),
        ("GAZ+ELEC HNR", powertrain.HEV),
        ("ELEC+ESSENC HR", powertrain.PHEV),
        ("ELECTRIC", powertrain.BEV),
        ("SOMETHING NEW", powertrain.UNKNOWN),
        (None, powertrain.UNKNOWN),
    ],
)
def test_ademe_powertrain(energy, expected):
    assert powertrain.from_ademe(energy) == expected


@pytest.mark.parametrize(
    ("fuels", "classes", "expected"),
    [
        (["Benzine"], [""], powertrain.PETROL),
        (["Diesel"], [], powertrain.DIESEL),
        (["Elektriciteit"], [None], powertrain.BEV),
        (["Benzine", "Elektriciteit"], ["OVC-HEV"], powertrain.PHEV),
        (["Benzine", "Elektriciteit"], ["NOVC-HEV"], powertrain.HEV),
        # Ambiguous: never guess HEV versus PHEV from the fuel list alone.
        (["Benzine", "Elektriciteit"], [""], powertrain.UNKNOWN),
        (["Waterstof"], [""], powertrain.OTHER),
        (["Benzine", "LPG"], [""], powertrain.OTHER),
        ([""], [""], powertrain.UNKNOWN),
    ],
)
def test_rdw_powertrain(fuels, classes, expected):
    assert powertrain.from_rdw(fuels, classes) == expected


def test_name_normalisation_keeps_variant_text():
    assert names.normalise_make("B.M.W.") == "BMW"
    assert names.normalise_make("Citroën") == "CITROEN"
    assert names.normalise_model("FIAT 500", "FIAT") == "500"
    assert names.normalise_model("BMW 118I M SPORT", "B.M.W.") == "118I M SPORT"
    assert names.normalise_model("VW GOLF", "VOLKSWAGEN") == "GOLF"
    assert names.normalise_model("e-208", "PEUGEOT") == "E 208"
    assert names.normalise_model("MINI", "MINI") == "MINI"
    assert names.normalise_model(None, "FIAT") == ""


def _ademe_row(**overrides):
    row = {column: None for column in ademe.COLUMNS}
    row.update(
        {
            "Marque": "B.M.W.",
            "Libellé modèle": "SERIE 1",
            "Modèle": "118",
            "Energie": "ESSENCE",
            "CO2 vitesse mixte Min": 120.0,
            "CO2 vitesse mixte Max": 140.0,
            "Prix véhicule": 31000,
        }
    )
    row.update(overrides)
    return row


def test_ademe_clean_keeps_rows_and_originals():
    out = ademe.clean(pd.DataFrame([_ademe_row(), _ademe_row()]))
    assert len(out) == 2
    assert out.loc[0, "src_make"] == "B.M.W."
    assert out.loc[0, "make"] == "BMW"
    assert out.loc[0, "co2_g_km"] == 130.0
    assert pd.isna(out.loc[0, "engine_power_kw"])


def test_ademe_clean_rejects_schema_change_and_bad_price():
    with pytest.raises(ValueError, match="missing columns"):
        ademe.clean(pd.DataFrame([{"Marque": "X"}]))
    with pytest.raises(ValueError, match="Non-positive"):
        ademe.clean(pd.DataFrame([_ademe_row(**{"Prix véhicule": 0})]))


def test_jsonstat_keeps_absent_cells_absent():
    payload = {
        "id": ["geo", "time"],
        "dimension": {
            "geo": {"category": {"index": {"NL": 0, "PT": 1}}},
            "time": {"category": {"index": {"2023": 0, "2024": 1}}},
        },
        "value": {"0": 10, "3": 0},
        "status": {"2": "c"},
    }
    out = eurostat.parse_jsonstat(payload)
    assert len(out) == 3  # NL 2024 has neither value nor flag, so it is not invented
    assert out.set_index(["geo", "time"]).loc[("PT", "2024"), "value"] == 0
    assert pd.isna(out.set_index(["geo", "time"]).loc[("PT", "2023"), "value"])


def test_sdes_aggregates_counts_across_chunks(tmp_path):
    path = tmp_path / "vp.csv"
    path.write_text(
        '"COMMUNE_CODE";"CARBURANT";"GROUPE";"IMMAT_2024"\n'
        '"1";"Essence - thermique";"VP";"3"\n'
        '"2";"Essence - thermique";"VP";"4"\n'
        '"3";"Hybride rechargeable";"VP";"5"\n',
        encoding="utf-8",
    )
    out = sdes.aggregate(path, range(2024, 2025), chunksize=1)
    counts = out.set_index("powertrain")["registrations"]
    assert counts[powertrain.PETROL] == 7
    assert counts[powertrain.PHEV] == 5


def _write_gz(path, header, rows):
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        handle.write(",".join(header) + "\n")
        for row in rows:
            handle.write(",".join(row) + "\n")


def test_rdw_build_does_not_duplicate_vehicles_with_two_fuels(tmp_path):
    def vehicle(plate, make, model, price):
        values = dict.fromkeys(rdw.VEHICLE_COLUMNS, "")
        values.update(
            kenteken=plate,
            merk=make,
            handelsbenaming=model,
            datum_eerste_toelating="20240305",
            catalogusprijs=price,
        )
        return [values[c] for c in rdw.VEHICLE_COLUMNS]

    def fuel(plate, number, kind, hybrid=""):
        values = dict.fromkeys(rdw.FUEL_COLUMNS, "")
        values.update(
            kenteken=plate,
            brandstof_volgnummer=number,
            brandstof_omschrijving=kind,
            klasse_hybride_elektrisch_voertuig=hybrid,
        )
        return [values[c] for c in rdw.FUEL_COLUMNS]

    _write_gz(
        tmp_path / "vehicles_2024_000.csv.gz",
        rdw.VEHICLE_COLUMNS,
        [
            vehicle("AA", "FIAT", "FIAT 500", "20000"),
            vehicle("BB", "KIA", "NIRO", "35000"),
            vehicle("CC", "KIA", "EV6", ""),
        ],
    )
    _write_gz(
        tmp_path / "fuel_000.csv.gz",
        rdw.FUEL_COLUMNS,
        [
            fuel("AA", "1", "Benzine"),
            fuel("BB", "1", "Benzine", "OVC-HEV"),
            fuel("BB", "2", "Elektriciteit", "OVC-HEV"),
            fuel("ZZ", "1", "Diesel"),
        ],
    )
    output = tmp_path / "out.parquet"
    stats = rdw.build(raw_dir=tmp_path, output=output)
    out = pd.read_parquet(output).sort_values("src_make").reset_index(drop=True)
    assert stats["rows_written"] == 3
    assert stats["rows_without_fuel"] == 1
    assert "kenteken" not in out.columns
    by_model = out.set_index("model")
    assert by_model.loc["500", "powertrain"] == powertrain.PETROL
    assert by_model.loc["NIRO", "powertrain"] == powertrain.PHEV
    assert by_model.loc["EV6", "powertrain"] == powertrain.UNKNOWN
    assert pd.isna(by_model.loc["EV6", "catalogue_price_eur"])


def test_manifest_records_hash(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setattr(config, "MANIFEST", tmp_path / "data" / "manifest.json")
    target = tmp_path / "data" / "raw" / "x.csv"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"abc")
    entry = download.record(target, "https://example.org/x.csv", None)
    assert entry["sha256"] == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert "data/raw/x.csv" in download.load_manifest()["files"]
