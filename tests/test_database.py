"""MongoDB loading tests. They use a fake collection, so no Atlas account is needed."""

from datetime import datetime, timezone
from types import SimpleNamespace

import pandas as pd
import pytest

from penguins_etl.database import get_atlas_settings, load_mongodb, summary_to_documents

SUMMARY = pd.DataFrame(
    {
        "species": ["Adelie", "Gentoo"],
        "island": ["Torgersen", "Biscoe"],
        "penguin_count": [2, 2],
        "avg_body_mass_kg": [3.775, 5.25],
        "avg_flipper_length_mm": [183.5, float("nan")],
    }
)


class FakeCollection:
    """Records the requests passed to bulk_write, like an empty MongoDB collection would receive."""

    def __init__(self):
        self.requests = []

    def bulk_write(self, requests):
        self.requests.extend(requests)
        return SimpleNamespace(matched_count=0, upserted_count=len(requests))


def test_atlas_is_skipped_when_url_is_not_set():
    assert get_atlas_settings({}) is None


def test_atlas_settings_read_from_environment():
    settings = get_atlas_settings(
        {"MONGODB_ATLAS_URL": "mongodb+srv://example", "MONGODB_ATLAS_USER": "u", "MONGODB_ATLAS_PWD": "p"}
    )

    assert settings == {
        "url": "mongodb+srv://example",
        "user": "u",
        "password": "p",
        "database": "penguins",
        "collection": "summary",
    }


def test_atlas_url_without_password_raises_clear_error():
    with pytest.raises(ValueError, match="MONGODB_ATLAS_PWD"):
        get_atlas_settings({"MONGODB_ATLAS_URL": "mongodb+srv://example", "MONGODB_ATLAS_USER": "u"})


def test_summary_rows_become_documents_with_stable_ids():
    loaded_at = datetime(2026, 12, 1, tzinfo=timezone.utc)

    documents = summary_to_documents(SUMMARY, loaded_at)

    assert documents[0] == {
        "_id": "Adelie/Torgersen",
        "species": "Adelie",
        "island": "Torgersen",
        "penguin_count": 2,
        "avg_body_mass_kg": 3.775,
        "avg_flipper_length_mm": 183.5,
        "loaded_at": loaded_at,
    }
    assert documents[1]["avg_flipper_length_mm"] is None  # NaN is stored as null


def test_load_mongodb_upserts_one_document_per_summary_row():
    collection = FakeCollection()

    written = load_mongodb(SUMMARY, collection)

    assert written == 2
    assert [request._filter for request in collection.requests] == [
        {"_id": "Adelie/Torgersen"},
        {"_id": "Gentoo/Biscoe"},
    ]
