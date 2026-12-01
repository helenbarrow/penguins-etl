"""Complete pipeline tests: extract through load on the fixed sample gives the expected output."""

import json

import pandas as pd
from pandas.testing import assert_frame_equal

from penguins_etl.pipeline import main, run


def test_full_pipeline_saves_expected_summary(small_csv, expected_summary_csv, tmp_path):
    run(small_csv, tmp_path)

    actual = pd.read_csv(tmp_path / "summary.csv")
    expected = pd.read_csv(expected_summary_csv)
    assert_frame_equal(actual, expected)


def test_full_pipeline_saves_clean_rejected_and_metrics_files(small_csv, tmp_path):
    metrics = run(small_csv, tmp_path)

    clean = pd.read_csv(tmp_path / "penguins_clean.csv")
    assert len(clean) == 5
    assert clean["body_mass_kg"].tolist() == [3.75, 3.8, 5.0, 5.5, 3.5]

    rejected = pd.read_csv(tmp_path / "rejected.csv")
    assert rejected["reject_reason"].tolist() == ["missing body_mass_g", "non-numeric body_mass_g"]

    saved_metrics = json.loads((tmp_path / "run_metrics.json").read_text())
    assert saved_metrics == metrics
    assert metrics["records_read"] == 8
    assert metrics["records_rejected"] == 2
    assert metrics["duplicates_removed"] == 1
    assert metrics["records_written"] == 5
    assert metrics["summary_rows"] == 3
    assert metrics["mongodb_documents_written"] is None  # Atlas not configured
    assert metrics["elapsed_seconds"] >= 0


def test_main_returns_1_for_missing_input_file(tmp_path, monkeypatch):
    monkeypatch.delenv("MONGODB_ATLAS_URL", raising=False)

    exit_code = main(["--input", str(tmp_path / "missing.csv"), "--output-dir", str(tmp_path)])

    assert exit_code == 1


def test_main_returns_0_and_writes_files(small_csv, tmp_path, monkeypatch):
    monkeypatch.delenv("MONGODB_ATLAS_URL", raising=False)

    exit_code = main(["--input", str(small_csv), "--output-dir", str(tmp_path)])

    assert exit_code == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "penguins_clean.csv",
        "rejected.csv",
        "run_metrics.json",
        "summary.csv",
    ]
