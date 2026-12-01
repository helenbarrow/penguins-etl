"""Optional load stage: save the summary to MongoDB Atlas as well as to a file.

The connection settings come from environment variables, the same ones used in
Labs 07 and 09: ``MONGODB_ATLAS_URL``, ``MONGODB_ATLAS_USER``, and
``MONGODB_ATLAS_PWD``. When ``MONGODB_ATLAS_URL`` is not set, the pipeline skips
this step and only writes files.
"""

import os
from datetime import datetime, timezone

import pandas as pd
from pymongo import MongoClient, ReplaceOne

DEFAULT_DATABASE = "penguins"
DEFAULT_COLLECTION = "summary"


def get_atlas_settings(environ: dict | None = None) -> dict | None:
    """Return the Atlas settings from the environment, or None if Atlas is not configured.

    Raises:
        ValueError: if ``MONGODB_ATLAS_URL`` is set but the user or password is not.
    """
    environ = os.environ if environ is None else environ
    if not environ.get("MONGODB_ATLAS_URL"):
        return None

    missing = [name for name in ("MONGODB_ATLAS_USER", "MONGODB_ATLAS_PWD") if not environ.get(name)]
    if missing:
        raise ValueError(f"MONGODB_ATLAS_URL is set, but these variables are not: {missing}")

    return {
        "url": environ["MONGODB_ATLAS_URL"],
        "user": environ["MONGODB_ATLAS_USER"],
        "password": environ["MONGODB_ATLAS_PWD"],
        "database": environ.get("MONGODB_DATABASE", DEFAULT_DATABASE),
        "collection": environ.get("MONGODB_COLLECTION", DEFAULT_COLLECTION),
    }


def summary_to_documents(summary: pd.DataFrame, loaded_at: datetime) -> list[dict]:
    """Turn each summary row into a MongoDB document with plain Python values.

    The ``_id`` is ``"<species>/<island>"``, so running the pipeline again replaces
    the documents instead of adding copies.
    """
    documents = []
    for row in summary.to_dict(orient="records"):
        flipper = row["avg_flipper_length_mm"]
        documents.append(
            {
                "_id": f"{row['species']}/{row['island']}",
                "species": str(row["species"]),
                "island": str(row["island"]),
                "penguin_count": int(row["penguin_count"]),
                "avg_body_mass_kg": float(row["avg_body_mass_kg"]),
                "avg_flipper_length_mm": None if pd.isna(flipper) else float(flipper),
                "loaded_at": loaded_at,
            }
        )
    return documents


def load_mongodb(summary: pd.DataFrame, collection) -> int:
    """Insert or replace one document per summary row in ``collection``.

    Returns:
        The number of documents inserted or replaced.
    """
    documents = summary_to_documents(summary, loaded_at=datetime.now(timezone.utc))
    if not documents:
        return 0
    requests = [ReplaceOne({"_id": doc["_id"]}, doc, upsert=True) for doc in documents]
    result = collection.bulk_write(requests)
    # matched = existing documents that were replaced; upserted = new documents
    return result.matched_count + result.upserted_count


def load_summary_to_atlas(summary: pd.DataFrame, settings: dict) -> int:
    """Connect to Atlas with ``settings``, save the summary, and close the connection.

    Returns:
        The number of documents inserted or replaced.
    """
    client = MongoClient(
        settings["url"],
        username=settings["user"],
        password=settings["password"],
        serverSelectionTimeoutMS=10_000,  # fail after 10 s instead of 30 s
    )
    try:
        collection = client[settings["database"]][settings["collection"]]
        return load_mongodb(summary, collection)
    finally:
        client.close()  # closes the connections to Atlas, also after an error
