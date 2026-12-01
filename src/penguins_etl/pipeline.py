"""Run the complete pipeline: extract, transform, load, and report run metrics.

Usage (inside the container the defaults already point to /app/data and /app/output):

    python -m penguins_etl.pipeline [--input data/penguins.csv] [--output-dir output]

The input path and output directory can also be set with the environment
variables INPUT_PATH and OUTPUT_DIR. The summary also goes to MongoDB Atlas when
MONGODB_ATLAS_URL, MONGODB_ATLAS_USER, and MONGODB_ATLAS_PWD are set.
"""

import argparse
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from pymongo.errors import PyMongoError

from penguins_etl.database import get_atlas_settings, load_summary_to_atlas
from penguins_etl.extract import extract
from penguins_etl.load import load_csv, load_json
from penguins_etl.transform import transform

DEFAULT_INPUT = "data/penguins.csv"
DEFAULT_OUTPUT_DIR = "output"

SUMMARY_FILE = "summary.csv"
CLEAN_FILE = "penguins_clean.csv"
REJECTED_FILE = "rejected.csv"
METRICS_FILE = "run_metrics.json"

logger = logging.getLogger("penguins_etl")


def run(input_path: str | Path, output_dir: str | Path, atlas_settings: dict | None = None) -> dict:
    """Run extract, transform, and load once, and return the run metrics.

    Writes summary.csv, penguins_clean.csv, rejected.csv, and run_metrics.json to
    ``output_dir``. If ``atlas_settings`` is given, also saves the summary to Atlas.
    """
    started_at = datetime.now(timezone.utc)
    start = time.perf_counter()

    raw = extract(input_path)
    result = transform(raw)

    load_csv(result.summary, output_dir, SUMMARY_FILE)
    load_csv(result.clean, output_dir, CLEAN_FILE)
    load_csv(result.rejected, output_dir, REJECTED_FILE)

    mongodb_documents = None
    if atlas_settings is not None:
        mongodb_documents = load_summary_to_atlas(result.summary, atlas_settings)

    reason_counts = result.rejected["reject_reason"].value_counts().sort_index()
    metrics = {
        "input_file": str(input_path),
        "started_at": started_at.isoformat(timespec="seconds"),
        "records_read": len(raw),
        "records_rejected": len(result.rejected),
        "rejected_by_reason": {reason: int(count) for reason, count in reason_counts.items()},
        "duplicates_removed": result.duplicates_removed,
        "records_written": len(result.clean),
        "summary_rows": len(result.summary),
        "mongodb_documents_written": mongodb_documents,
        "elapsed_seconds": round(time.perf_counter() - start, 3),
    }
    load_json(metrics, output_dir, METRICS_FILE)

    logger.info("Summary by species and island:\n%s", result.summary.to_string(index=False))
    return metrics


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Read the command-line options; the environment variables provide the defaults."""
    parser = argparse.ArgumentParser(
        description="Summarize Palmer Penguins body mass by species and island."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path(os.environ.get("INPUT_PATH", DEFAULT_INPUT)),
        help=f"input CSV file (default: $INPUT_PATH or {DEFAULT_INPUT})",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(os.environ.get("OUTPUT_DIR", DEFAULT_OUTPUT_DIR)),
        help=f"directory for the output files (default: $OUTPUT_DIR or {DEFAULT_OUTPUT_DIR})",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point. Returns 0 on success and 1 on failure."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)

    try:
        atlas_settings = get_atlas_settings()
        if atlas_settings is None:
            logger.info("MONGODB_ATLAS_URL is not set: saving files only, skipping MongoDB Atlas")
        metrics = run(args.input, args.output_dir, atlas_settings)
    except (OSError, ValueError) as error:  # missing file, unwritable folder, bad columns
        logger.error("%s", error)
        return 1
    except PyMongoError as error:
        logger.error("The files were saved, but saving to MongoDB Atlas failed: %s", error)
        return 1

    logger.info(
        "Read %d records, rejected %d %s, removed %d duplicates, "
        "wrote %d clean records and %d summary rows to %s/ in %.3f s",
        metrics["records_read"],
        metrics["records_rejected"],
        metrics["rejected_by_reason"],
        metrics["duplicates_removed"],
        metrics["records_written"],
        metrics["summary_rows"],
        args.output_dir,
        metrics["elapsed_seconds"],
    )
    if metrics["mongodb_documents_written"] is not None:
        logger.info("Saved %d documents to MongoDB Atlas", metrics["mongodb_documents_written"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
