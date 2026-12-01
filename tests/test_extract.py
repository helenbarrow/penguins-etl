"""Extraction tests: a known file produces the expected records and fields."""

import pandas as pd
import pytest

from penguins_etl.extract import REQUIRED_COLUMNS, extract


def test_extract_reads_all_8_rows_and_8_columns(small_csv):
    df = extract(small_csv)

    assert len(df) == 8
    assert list(df.columns) == REQUIRED_COLUMNS


def test_extract_keeps_values_as_text(small_csv):
    # Row 1 is "Adelie,Torgersen,39.1,18.7,181,3750,male,2007"; row 3 has NA markers.
    df = extract(small_csv)

    assert df.loc[0].to_dict() == {
        "species": "Adelie",
        "island": "Torgersen",
        "bill_length_mm": "39.1",
        "bill_depth_mm": "18.7",
        "flipper_length_mm": "181",
        "body_mass_g": "3750",
        "sex": "male",
        "year": "2007",
    }
    assert df.loc[2, "body_mass_g"] == "NA"  # not converted yet: transform decides


def test_extract_missing_column_raises_clear_error(tmp_path):
    # A file without body_mass_g cannot be processed.
    path = tmp_path / "no_mass.csv"
    pd.DataFrame({"species": ["Adelie"], "island": ["Dream"]}).to_csv(path, index=False)

    with pytest.raises(ValueError, match="missing required columns: .*body_mass_g"):
        extract(path)


def test_extract_missing_file_raises_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError, match="Input file not found"):
        extract(tmp_path / "does_not_exist.csv")
