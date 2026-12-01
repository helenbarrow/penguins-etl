# penguins-etl

A containerized ETL pipeline for DS 2022 Data Project 1. It reads the **Palmer Penguins** CSV, cleans and validates it, and saves the **average body mass (kg) and flipper length by species and island**. It also saves the cleaned records, the rejected rows with the reason for each rejection, and run metrics. Optionally, it loads the summary into **MongoDB Atlas**.

Only Docker is needed to run the pipeline and the tests: Python, pandas and pytest are all inside the image.

## Architecture

![Architecture: the host data/ folder is mounted into the container; extract, transform and load run inside it; results are written to the mounted host output/ folder and optionally to MongoDB Atlas](assets/architecture.svg)

| Stage | Module | What it does |
|---|---|---|
| Extract | [`extract.py`](src/penguins_etl/extract.py) | Reads the CSV with every column as text and checks that the 8 required columns exist |
| Transform | [`transform.py`](src/penguins_etl/transform.py) | Standardizes text and missing-value markers, rejects invalid rows, converts types, removes duplicates, adds `body_mass_kg`, summarizes by species and island |
| Load | [`load.py`](src/penguins_etl/load.py), [`database.py`](src/penguins_etl/database.py) | Writes 3 CSV files and 1 JSON file to `output/`; upserts the summary into Atlas if it is configured |
| Orchestration | [`pipeline.py`](src/penguins_etl/pipeline.py) | Runs the stages in order, times the run, and writes the metrics |

## Data source

[Palmer Penguins](https://allisonhorst.github.io/palmerpenguins/): 344 penguins from 3 islands in the Palmer Archipelago, Antarctica. The file has 8 columns (`species, island, bill_length_mm, bill_depth_mm, flipper_length_mm, body_mass_g, sex, year`), and missing values are written as `NA`. The sample input [`data/penguins.csv`](data/penguins.csv) is a fixed copy of [`penguins.csv`](https://raw.githubusercontent.com/allisonhorst/palmerpenguins/main/inst/extdata/penguins.csv), downloaded on 2026-12-01. It needs no account or API key.

## Build, run, and test

Run these commands from the top folder of this repository.

**1. Build the image**

```bash
docker build -t penguins-etl:1.0.0 .
```

**2. Run the complete pipeline on the sample data**

```bash
docker run --rm -v "$(pwd)/data:/app/data:ro" -v "$(pwd)/output:/app/output" penguins-etl:1.0.0
```

- `-v "$(pwd)/data:/app/data:ro"` mounts the input folder **read-only**.
- `-v "$(pwd)/output:/app/output"` mounts the output folder, so the results **stay in `output/` on your computer** after the container exits.
- In Windows PowerShell, write `${PWD}` instead of `$(pwd)`.
- On Linux, the container runs as user `app` (uid 1000). If your user ID is not 1000 (check with `id -u`) and the run fails with `Permission denied` on `output/`, add `--user "$(id -u):$(id -g)"` after `docker run --rm`. Docker Desktop on macOS and Windows does not need this.

The last line of the log looks like this:

```
INFO Read 344 records, rejected 2 {'missing body_mass_g': 2}, removed 0 duplicates, wrote 342 clean records and 5 summary rows to output/ in 0.012 s
```

**3. Run all automated tests inside the container**

```bash
docker run --rm penguins-etl:1.0.0 pytest
```

pytest prints `PASSED` or `FAILED` for each test, and exits with status 1 if any test fails.

**Run without building (GitHub Container Registry).** The image is also published for `linux/amd64` and `linux/arm64`:

```bash
mkdir -p output && docker run --rm -v "$(pwd)/output:/app/output" ghcr.io/helenbarrow/penguins-etl:1.0.0
```

This uses the copy of the sample data inside the image, so no clone is needed: only an `output/` folder.

## Output

The results are written to **`output/`** in this repository (`/app/output` inside the container). [`expected_output/`](expected_output/) holds the result of a correct run, for comparison.

| File | Contents |
|---|---|
| `summary.csv` | One row per species and island: `penguin_count`, `avg_body_mass_kg` (3 decimals), `avg_flipper_length_mm` (1 decimal) |
| `penguins_clean.csv` | The 342 valid, unique penguins with typed columns and the new `body_mass_kg` |
| `rejected.csv` | The rejected rows and a `reject_reason` column |
| `run_metrics.json` | Records read, rejected (by reason), duplicates removed, records written, summary rows, Atlas documents written, elapsed seconds |

Expected `summary.csv`:

| species | island | penguin_count | avg_body_mass_kg | avg_flipper_length_mm |
|---|---|---:|---:|---:|
| Adelie | Biscoe | 44 | 3.71 | 188.8 |
| Adelie | Dream | 56 | 3.688 | 189.7 |
| Adelie | Torgersen | 51 | 3.706 | 191.2 |
| Chinstrap | Dream | 68 | 3.733 | 195.8 |
| Gentoo | Biscoe | 123 | 5.076 | 217.2 |

## Transformations and data rules

1. **Standardize.** Trim whitespace, write species and island in title case and sex in lowercase (`" chinstrap "` → `Chinstrap`), and turn `NA`, `N/A`, `null` and blanks into missing values.
2. **Validate and reject.** A row is rejected, with its reason saved in `rejected.csv`, when:
   - species or island is missing: `missing species or island`
   - `body_mass_g` is missing: `missing body_mass_g`
   - `body_mass_g` is not a number: `non-numeric body_mass_g`
   - `body_mass_g` is outside 1,000–10,000 g (the real data ranges from 2,700 to 6,300 g): `body_mass_g out of range`

   A missing `sex` or a missing bill or flipper measurement is **kept**: the summary does not need them, and dropping those rows would lose valid body masses. Missing flipper lengths are left out of the flipper average.
3. **Convert types.** The measurements become floats and `year` an integer.
4. **Remove exact duplicates.** The real file has none (0 removed), but the test sample contains one.
5. **Calculate a field.** `body_mass_kg = body_mass_g / 1000`.
6. **Summarize.** Group by species and island and compute the count and the averages.

On the sample data, the 2 penguins with no measurements at all (one Adelie, one Gentoo) are rejected, which leaves 342.

## Configuration

Every setting is optional. Without any settings, the pipeline reads `data/penguins.csv` and writes to `output/`. See [`.env.example`](.env.example).

| Variable | Default | Purpose |
|---|---|---|
| `INPUT_PATH` | `data/penguins.csv` | Input CSV file (same as `--input`) |
| `OUTPUT_DIR` | `output` | Output folder (same as `--output-dir`) |
| `MONGODB_ATLAS_URL` | not set | Atlas connection string; when it is set, the summary is also loaded into Atlas |
| `MONGODB_ATLAS_USER`, `MONGODB_ATLAS_PWD` | not set | Atlas user name and password; required when `MONGODB_ATLAS_URL` is set |
| `MONGODB_DATABASE`, `MONGODB_COLLECTION` | `penguins`, `summary` | Where the summary documents go |

**Load into MongoDB Atlas as well.** Copy `.env.example` to `.env` (git and Docker both ignore `.env`), fill in your Atlas values, and pass the variables **by name**, so the password is never in the command or the image:

```bash
cp .env.example .env
```
```bash
set -a; source .env; set +a
```
```bash
docker run --rm -v "$(pwd)/data:/app/data:ro" -v "$(pwd)/output:/app/output" -e MONGODB_ATLAS_URL -e MONGODB_ATLAS_USER -e MONGODB_ATLAS_PWD penguins-etl:1.0.0
```

Each summary row becomes one document with `_id` `"<species>/<island>"` (for example `"Gentoo/Biscoe"`). A second run replaces the 5 documents instead of adding copies. The Atlas cluster's **Network Access** list must include the IP address of the computer that runs the container.

## Tests

The tests are in [`tests/`](tests/). Most use the 8-row sample [`tests/fixtures/penguins_small.csv`](tests/fixtures/penguins_small.csv), whose expected values are worked out by hand in [`tests/fixtures/README.md`](tests/fixtures/README.md). There are 31 tests in all, counting each parametrized case.

| Required case | Examples |
|---|---|
| Extraction | `test_extract_reads_all_8_rows_and_8_columns`, `test_extract_keeps_values_as_text` |
| Transformation | `test_body_mass_3750_g_becomes_3_75_kg`, `test_exact_duplicate_is_removed_once`, `test_summary_of_fixture_matches_hand_calculation` |
| Invalid or missing data | `test_invalid_or_missing_value_is_rejected_with_reason` (7 cases), `test_missing_sex_is_kept`, `test_extract_missing_column_raises_clear_error` |
| Loading | `test_load_csv_writes_expected_columns_and_values`, `test_load_mongodb_upserts_one_document_per_summary_row` (uses a fake collection, no Atlas needed) |
| Complete pipeline | `test_full_pipeline_saves_expected_summary` (compares with [`expected_summary.csv`](tests/fixtures/expected_summary.csv)), `test_full_pipeline_saves_clean_rejected_and_metrics_files` |

To work on the code without Docker, use [uv](https://docs.astral.sh/uv/): run `uv sync`, then `uv run pytest` or `uv run penguins-etl`.

## Project layout

```
├── Dockerfile, .dockerignore     image definition (python:3.13-slim, uv 0.12.18, user app)
├── pyproject.toml, uv.lock       dependencies: pandas, numpy, pymongo; dev group: pytest
├── data/penguins.csv             sample input (344 rows)
├── src/penguins_etl/             extract.py, transform.py, load.py, database.py, pipeline.py
├── tests/                        test files and tests/fixtures/
├── expected_output/              the result of a correct run
├── output/                       the pipeline writes here (mounted from the host)
├── assets/architecture.svg       architecture diagram
└── docs/EXTRA_CREDIT.md          GHCR, EC2, Atlas and metrics steps, with evidence
```

## Extra credit

- **Run metrics:** records read, rejected, duplicates removed, written, and the elapsed time, logged and saved in `output/run_metrics.json` ([example](docs/evidence/run_metrics.json)).
- **GitHub Container Registry:** the public image `ghcr.io/helenbarrow/penguins-etl:1.0.0`, for linux/amd64 and linux/arm64; see the run command above and [the registry record](docs/evidence/ghcr-image.txt).
- **Database:** the summary is also loaded into MongoDB Atlas (`penguins.summary`, 5 documents), with credentials read from environment variables ([`.env.example`](.env.example)); see the [Atlas screenshot](docs/evidence/atlas-summary.png), the [run log](docs/evidence/atlas-run.log), and the [documents read back](docs/evidence/atlas-documents.txt).
- **Cloud execution:** the GHCR image ran on an AWS EC2 `t3.micro` (Amazon Linux 2023, x86_64), launched with [this user data](docs/ec2-user-data.sh); see the [run log with the saved output](docs/evidence/ec2/ec2-run.txt).

The steps and the evidence for each are in [`docs/EXTRA_CREDIT.md`](docs/EXTRA_CREDIT.md).

## Credits and license

- **Data:** Horst AM, Hill AP, Gorman KB (2020). *palmerpenguins: Palmer Archipelago (Antarctica) penguin data*. R package version 0.1.0. <https://allisonhorst.github.io/palmerpenguins/>. The data was collected and made available by Dr. Kristen Gorman and the Palmer Station Long Term Ecological Research Program, part of the US LTER Network, and is released under [CC0](https://creativecommons.org/publicdomain/zero/1.0/).
- **Code:** written for DS 2022 (University of Virginia, Fall 2026), with help from Claude (Anthropic). It uses [pandas](https://pandas.pydata.org/), [PyMongo](https://pymongo.readthedocs.io/), [pytest](https://pytest.org/), and [uv](https://docs.astral.sh/uv/). The Dockerfile follows the structure of DS 2022 Lab 09.
- **License:** [MIT](LICENSE).
