"""Loading tests: the saved files contain the expected fields and values."""

import json

import pandas as pd

from penguins_etl.load import load_csv, load_json


def test_load_csv_writes_expected_columns_and_values(tmp_path):
    summary = pd.DataFrame(
        {
            "species": ["Adelie", "Gentoo"],
            "island": ["Torgersen", "Biscoe"],
            "penguin_count": [2, 2],
            "avg_body_mass_kg": [3.775, 5.25],
            "avg_flipper_length_mm": [183.5, 220.5],
        }
    )

    path = load_csv(summary, tmp_path, "summary.csv")

    assert path == tmp_path / "summary.csv"
    assert path.read_text().splitlines() == [
        "species,island,penguin_count,avg_body_mass_kg,avg_flipper_length_mm",
        "Adelie,Torgersen,2,3.775,183.5",
        "Gentoo,Biscoe,2,5.25,220.5",
    ]


def test_load_csv_creates_missing_output_directory(tmp_path):
    output_dir = tmp_path / "new" / "folder"

    path = load_csv(pd.DataFrame({"a": [1]}), output_dir, "out.csv")

    assert path.is_file()
    assert pd.read_csv(path)["a"].tolist() == [1]


def test_load_json_writes_metrics(tmp_path):
    path = load_json({"records_read": 8, "records_rejected": 2}, tmp_path, "run_metrics.json")

    assert json.loads(path.read_text()) == {"records_read": 8, "records_rejected": 2}
