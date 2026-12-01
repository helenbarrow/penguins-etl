"""Transform stage: clean, validate, deduplicate, enrich, and summarize the penguins."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

# Text that means "no value" in the source data (compared case-insensitively).
MISSING_MARKERS = {"", "na", "n/a", "nan", "null", "none"}

NUMERIC_COLUMNS = ["bill_length_mm", "bill_depth_mm", "flipper_length_mm", "body_mass_g"]

# Plausible body mass in grams. The real data ranges from 2,700 g to 6,300 g.
MIN_BODY_MASS_G = 1_000
MAX_BODY_MASS_G = 10_000

# Reasons a row is rejected. When a row has several problems, the first one listed wins.
REASON_MISSING_GROUP = "missing species or island"
REASON_MISSING_MASS = "missing body_mass_g"
REASON_NON_NUMERIC_MASS = "non-numeric body_mass_g"
REASON_MASS_OUT_OF_RANGE = f"body_mass_g out of range ({MIN_BODY_MASS_G}-{MAX_BODY_MASS_G} g)"

SUMMARY_COLUMNS = [
    "species",
    "island",
    "penguin_count",
    "avg_body_mass_kg",
    "avg_flipper_length_mm",
]


@dataclass
class TransformResult:
    """Everything the transform stage produces."""

    clean: pd.DataFrame  # one row per valid, unique penguin, with typed columns
    summary: pd.DataFrame  # one row per species and island
    rejected: pd.DataFrame  # the rejected rows plus a reject_reason column
    duplicates_removed: int  # how many exact duplicate rows were dropped


def standardize(df: pd.DataFrame) -> pd.DataFrame:
    """Trim whitespace, turn missing-value markers into real missing values, and fix case.

    ``" chinstrap "`` becomes ``"Chinstrap"``, ``"NA"`` and blanks become ``<NA>``,
    and ``sex`` is lowercase.
    """
    out = df.copy()
    for column in out.columns:
        values = out[column].astype("string").str.strip()
        out[column] = values.mask(values.str.lower().isin(MISSING_MARKERS))

    out["species"] = out["species"].str.title()
    out["island"] = out["island"].str.title()
    out["sex"] = out["sex"].str.lower()
    return out


def split_valid_rejected(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Separate rows that can be summarized from rows that cannot.

    A row is rejected when species or island is missing, or when body_mass_g is
    missing, not a number, or outside the plausible range. A missing ``sex`` or a
    missing bill or flipper measurement is allowed: the summary does not need it.

    Returns:
        ``(valid, rejected)``. ``rejected`` keeps the original columns and adds
        ``reject_reason``.
    """
    mass = pd.to_numeric(df["body_mass_g"], errors="coerce").astype("float64")

    reasons = np.select(
        [
            (df["species"].isna() | df["island"].isna()).to_numpy(dtype=bool),
            df["body_mass_g"].isna().to_numpy(dtype=bool),
            mass.isna().to_numpy(dtype=bool),
            ((mass < MIN_BODY_MASS_G) | (mass > MAX_BODY_MASS_G)).to_numpy(dtype=bool),
        ],
        [
            REASON_MISSING_GROUP,
            REASON_MISSING_MASS,
            REASON_NON_NUMERIC_MASS,
            REASON_MASS_OUT_OF_RANGE,
        ],
        default="",
    )

    is_valid = reasons == ""
    valid = df[is_valid].reset_index(drop=True)
    rejected = df[~is_valid].assign(reject_reason=reasons[~is_valid]).reset_index(drop=True)
    return valid, rejected


def convert_types(df: pd.DataFrame) -> pd.DataFrame:
    """Convert the measurements to floats and ``year`` to a nullable integer.

    Call this after :func:`split_valid_rejected`, so body_mass_g is always valid.
    An optional measurement that is not a number becomes missing.
    """
    out = df.copy()
    for column in NUMERIC_COLUMNS:
        out[column] = pd.to_numeric(out[column], errors="coerce").astype("float64")
    out["year"] = pd.to_numeric(out["year"], errors="coerce").astype("Int64")
    return out


def remove_duplicates(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Drop rows that are exact copies of an earlier row.

    Returns:
        ``(deduplicated rows, number of rows removed)``.
    """
    deduplicated = df.drop_duplicates().reset_index(drop=True)
    return deduplicated, len(df) - len(deduplicated)


def add_body_mass_kg(df: pd.DataFrame) -> pd.DataFrame:
    """Add ``body_mass_kg``: body_mass_g divided by 1,000, rounded to 3 decimals."""
    out = df.copy()
    out["body_mass_kg"] = (out["body_mass_g"] / 1000).round(3)
    return out


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    """Return one row per species and island with the count and the average measurements.

    ``avg_body_mass_kg`` is rounded to 3 decimals and ``avg_flipper_length_mm`` to 1;
    missing flipper lengths are left out of the average. Rows are sorted by
    species, then island.
    """
    summary = (
        df.groupby(["species", "island"], as_index=False)
        .agg(
            penguin_count=("body_mass_kg", "size"),
            avg_body_mass_kg=("body_mass_kg", "mean"),
            avg_flipper_length_mm=("flipper_length_mm", "mean"),
        )
        .sort_values(["species", "island"])
        .reset_index(drop=True)
    )
    summary["avg_body_mass_kg"] = summary["avg_body_mass_kg"].round(3)
    summary["avg_flipper_length_mm"] = summary["avg_flipper_length_mm"].round(1)
    return summary[SUMMARY_COLUMNS]


def transform(raw: pd.DataFrame) -> TransformResult:
    """Run every transformation, in order, on the rows from the extract stage."""
    standardized = standardize(raw)
    valid, rejected = split_valid_rejected(standardized)
    typed = convert_types(valid)
    unique, duplicates_removed = remove_duplicates(typed)
    clean = add_body_mass_kg(unique)
    return TransformResult(
        clean=clean,
        summary=summarize(clean),
        rejected=rejected,
        duplicates_removed=duplicates_removed,
    )
