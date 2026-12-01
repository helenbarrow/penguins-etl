"""Extract stage: read the raw penguins CSV."""

from pathlib import Path

import pandas as pd

# Columns the rest of the pipeline relies on, in the order of the source file.
REQUIRED_COLUMNS = [
    "species",
    "island",
    "bill_length_mm",
    "bill_depth_mm",
    "flipper_length_mm",
    "body_mass_g",
    "sex",
    "year",
]


def extract(path: str | Path) -> pd.DataFrame:
    """Read the penguins CSV at ``path`` and return its rows as text.

    Every column is read as a string, and markers such as ``NA`` are kept as they
    are. Deciding what counts as missing or invalid is the job of the transform
    stage, so nothing is guessed here.

    Raises:
        FileNotFoundError: if ``path`` does not exist.
        ValueError: if a required column is missing from the file.
    """
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Input file not found: {path}")

    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    df.columns = df.columns.str.strip().str.lower()

    missing = [column for column in REQUIRED_COLUMNS if column not in df.columns]
    if missing:
        raise ValueError(f"Input file {path} is missing required columns: {missing}")

    return df[REQUIRED_COLUMNS].reset_index(drop=True)
