"""Load stage: save the results as files in the output directory."""

import json
from pathlib import Path

import pandas as pd

# Writes 3.775 as "3.775" and 3750.0 as "3750", instead of "3750.0" or "3.7749999".
FLOAT_FORMAT = "%.10g"


def load_csv(df: pd.DataFrame, output_dir: str | Path, filename: str) -> Path:
    """Write ``df`` to ``output_dir/filename`` as CSV, without the index.

    Creates ``output_dir`` if it does not exist, and replaces an existing file.

    Returns:
        The path of the written file.
    """
    path = Path(output_dir) / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, float_format=FLOAT_FORMAT)
    return path


def load_json(data: dict, output_dir: str | Path, filename: str) -> Path:
    """Write ``data`` to ``output_dir/filename`` as indented JSON.

    Returns:
        The path of the written file.
    """
    path = Path(output_dir) / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")
    return path
