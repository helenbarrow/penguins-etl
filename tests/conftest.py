"""Shared test fixtures: paths to the small, fixed input files in tests/fixtures/."""

from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def small_csv() -> Path:
    """The 8-row sample described in tests/fixtures/README.md."""
    return FIXTURES / "penguins_small.csv"


@pytest.fixture
def expected_summary_csv() -> Path:
    """The summary of penguins_small.csv, computed by hand."""
    return FIXTURES / "expected_summary.csv"
