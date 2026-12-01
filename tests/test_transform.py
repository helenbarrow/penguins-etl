"""Transformation tests, including the invalid and missing data cases.

Each test uses the 8-row fixture (see tests/fixtures/README.md) or a few
hard-coded rows, and compares the result with values computed by hand.
"""

import pandas as pd
import pytest

from penguins_etl.extract import extract
from penguins_etl.transform import (
    REASON_MASS_OUT_OF_RANGE,
    REASON_MISSING_GROUP,
    REASON_MISSING_MASS,
    REASON_NON_NUMERIC_MASS,
    add_body_mass_kg,
    convert_types,
    remove_duplicates,
    split_valid_rejected,
    standardize,
    summarize,
    transform,
)


def make_rows(*rows: dict) -> pd.DataFrame:
    """Build text rows like the extract stage returns; unspecified fields get normal values."""
    defaults = {
        "species": "Adelie",
        "island": "Dream",
        "bill_length_mm": "39.0",
        "bill_depth_mm": "18.0",
        "flipper_length_mm": "190",
        "body_mass_g": "3700",
        "sex": "female",
        "year": "2008",
    }
    return pd.DataFrame([{**defaults, **row} for row in rows])


# --- Transformations produce specific, correct values ---------------------------


def test_standardize_trims_spaces_fixes_case_and_marks_na_missing():
    df = standardize(make_rows({"species": " chinstrap ", "sex": "MALE", "bill_length_mm": "NA"}))

    assert df.loc[0, "species"] == "Chinstrap"
    assert df.loc[0, "sex"] == "male"
    assert pd.isna(df.loc[0, "bill_length_mm"])


def test_body_mass_3750_g_becomes_3_75_kg():
    df = add_body_mass_kg(convert_types(standardize(make_rows({"body_mass_g": "3750"}))))

    assert df.loc[0, "body_mass_g"] == 3750.0
    assert df.loc[0, "body_mass_kg"] == 3.75


def test_convert_types_makes_measurements_numeric():
    df = convert_types(standardize(make_rows({"flipper_length_mm": "181", "year": "2007"})))

    assert df["flipper_length_mm"].dtype == "float64"
    assert df.loc[0, "flipper_length_mm"] == 181.0
    assert df.loc[0, "year"] == 2007


def test_exact_duplicate_is_removed_once():
    # Rows 4 and 5 of the fixture are identical Gentoo penguins.
    rows = make_rows({"body_mass_g": "5000"}, {"body_mass_g": "5000"}, {"body_mass_g": "5500"})

    deduplicated, removed = remove_duplicates(convert_types(standardize(rows)))

    assert removed == 1
    assert deduplicated["body_mass_g"].tolist() == [5000.0, 5500.0]


def test_summary_of_fixture_matches_hand_calculation(small_csv):
    # Kept rows: Adelie 3750 + 3800, Chinstrap 3500, Gentoo 5000 + 5500.
    summary = transform(extract(small_csv)).summary

    assert summary.to_dict(orient="records") == [
        {"species": "Adelie", "island": "Torgersen", "penguin_count": 2,
         "avg_body_mass_kg": 3.775, "avg_flipper_length_mm": 183.5},
        {"species": "Chinstrap", "island": "Dream", "penguin_count": 1,
         "avg_body_mass_kg": 3.5, "avg_flipper_length_mm": 196.0},
        {"species": "Gentoo", "island": "Biscoe", "penguin_count": 2,
         "avg_body_mass_kg": 5.25, "avg_flipper_length_mm": 220.5},
    ]


def test_summarize_ignores_missing_flipper_length_in_average():
    clean = add_body_mass_kg(convert_types(standardize(make_rows(
        {"flipper_length_mm": "180"}, {"flipper_length_mm": "NA"}
    ))))

    summary = summarize(clean)

    assert summary.loc[0, "penguin_count"] == 2  # both penguins are counted
    assert summary.loc[0, "avg_flipper_length_mm"] == 180.0  # only one has a flipper length


# --- Invalid or missing data -----------------------------------------------------


@pytest.mark.parametrize(
    ("row", "expected_reason"),
    [
        ({"body_mass_g": "NA"}, REASON_MISSING_MASS),
        ({"body_mass_g": ""}, REASON_MISSING_MASS),
        ({"body_mass_g": "abc"}, REASON_NON_NUMERIC_MASS),
        ({"body_mass_g": "-50"}, REASON_MASS_OUT_OF_RANGE),
        ({"body_mass_g": "99999"}, REASON_MASS_OUT_OF_RANGE),
        ({"species": "NA"}, REASON_MISSING_GROUP),
        ({"island": " "}, REASON_MISSING_GROUP),
    ],
)
def test_invalid_or_missing_value_is_rejected_with_reason(row, expected_reason):
    valid, rejected = split_valid_rejected(standardize(make_rows(row)))

    assert len(valid) == 0
    assert rejected["reject_reason"].tolist() == [expected_reason]


def test_missing_sex_is_kept():
    # sex is not used in the summary, so a missing value is allowed.
    valid, rejected = split_valid_rejected(standardize(make_rows({"sex": "NA"})))

    assert len(valid) == 1
    assert len(rejected) == 0
    assert pd.isna(valid.loc[0, "sex"])


def test_fixture_rejects_exactly_rows_3_and_7(small_csv):
    result = transform(extract(small_csv))

    assert result.rejected["reject_reason"].tolist() == [REASON_MISSING_MASS, REASON_NON_NUMERIC_MASS]
    assert result.duplicates_removed == 1
    assert len(result.clean) == 5  # 8 read - 2 rejected - 1 duplicate
