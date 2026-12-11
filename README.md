# Wine Quality ETL Pipeline

A containerized **extract → transform → load** pipeline for the UCI Wine Quality data. It reads the red and white wine CSV files, cleans and combines them, works out a summary of average alcohol by wine type and quality, and writes the results to CSV. If credentials are set, it also loads them into MongoDB Atlas. Every run prints metrics and saves them as JSON.

One command runs the whole pipeline on the sample data in the image. It needs no credentials and no setup:

```bash
docker build -t wine-etl .
docker run --rm -v "$(pwd)/output:/app/output" wine-etl
```

---

## Contents
- [Architecture](#architecture)
- [Data source](#data-source)
- [What the pipeline does](#what-the-pipeline-does)
- [Running it](#running-it)
- [Configuration (environment variables)](#configuration-environment-variables)
- [Output](#output)
- [Run metrics](#run-metrics)
- [Tests](#tests)
- [Container registry](#container-registry)
- [Cloud run (AWS EC2)](#cloud-run-aws-ec2)
- [Project structure](#project-structure)
- [License](#license)

---

## Architecture

![Architecture diagram](assets/architecture.png)

<!-- TODO: export the diagram to assets/architecture.png -->

- **Inputs:** `winequality-red.csv` and `winequality-white.csv`, which are **semicolon-separated** (`;`).
- **Extract:** reads both files into pandas DataFrames.
- **Transform:** standardizes columns, labels the wine type, rejects invalid rows, removes duplicates, adds the quality tier and summarizes.
- **Load:** writes CSV files to the mounted `output/` folder, and loads the same data into MongoDB as documents when it is configured.
- MongoDB Atlas is an **external service outside the container**. The pipeline gets its credentials from **environment variables** (`--env-file .env`).

Data formats: `CSV (;)` → `DataFrame` → `CSV` + `MongoDB documents` + `JSON metrics`

---

## Data source

**Wine Quality** dataset from the UCI Machine Learning Repository:
<https://archive.ics.uci.edu/dataset/186/wine+quality>

- `winequality-red.csv`: 1,599 red *vinho verde* wines
- `winequality-white.csv`: 4,898 white *vinho verde* wines
- 11 physicochemical measurements per wine, plus a `quality` score from 0 to 10 (the median of at least 3 expert ratings)

The full files are committed in `data/` and copied into the Docker image, so the image runs without the repo.

**Citation:**
> P. Cortez, A. Cerdeira, F. Almeida, T. Matos and J. Reis. *Modeling wine preferences by data mining from physicochemical properties.* Decision Support Systems, Elsevier, 47(4):547–553, 2009. ISSN: 0167-9236. <https://doi.org/10.1016/j.dss.2009.05.016>

The dataset is shared under a [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) license.

---

## What the pipeline does

| Step | Function | What it does |
|---|---|---|
| Extract | `extract.extract` | Reads both CSVs with `sep=";"` |
| Transform | `transform.standardize_columns` | `fixed acidity` → `fixed_acidity` |
| | `transform.add_wine_type` | Adds `red_or_white` and combines the two files into one table |
| | `transform.reject_invalid` | Removes bad rows and counts them by reason (see below), then converts columns to numbers |
| | `transform.drop_duplicates` | Removes exact duplicate rows. The real data has **1,177** of them. |
| | `transform.add_quality` | Adds `quality_tier`: low (≤ 5), medium (6), high (≥ 7) |
| | `transform.summarize` | Average alcohol and wine count for each wine type and quality |
| Load | `load.load_csv` | Writes CSV files to `output/` (creating the folder if needed) |
| | `database.load_to_db` | Replaces the MongoDB collections `wines_clean` and `wine_summary`. Skipped if no credentials are set. |
| Metrics | `metrics.RunMetrics` | Counts and timing, printed and saved to `run_metrics.json` |

**Validation rules.** Each rejected row is counted once, under the first rule it breaks:

| Reason | Rule |
|---|---|
| `missing_values` | any blank cell |
| `non_numeric` | text such as `abc` in a measurement column |
| `invalid_quality` | quality is not a whole number from 0 to 10 |
| `negative_alcohol` | alcohol below 0 |

The UCI files are clean, so the real data has 0 rejected rows. The test fixtures contain one bad row for each rule to show that validation works.

---

## Running it

### With Docker (recommended)

```bash
# Build the image
docker build -t wine-etl .

# Run the full pipeline. Results are written to ./output on your machine.
docker run --rm -v "$(pwd)/output:/app/output" wine-etl

# Run the tests inside the container
docker run --rm wine-etl pytest -v

# Run with the MongoDB load (needs a .env file, see Configuration)
docker run --rm --env-file .env -v "$(pwd)/output:/app/output" wine-etl
```

The `-v "$(pwd)/output:/app/output"` mount connects the container's output folder to `./output` in this repo, so the results are still there after the container exits.

### Without Docker (local, using [uv](https://docs.astral.sh/uv/))

```bash
uv sync                                   # install dependencies
uv run data-project-1                     # run the pipeline
uv run pytest -v                          # run the tests
uv run --env-file .env data-project-1     # run with the MongoDB load
```

Requires Python 3.13 or newer.

---

## Configuration (environment variables)

The database step is **optional**. If these variables are not set, the pipeline prints a message, skips the load and finishes normally.

| Variable | Example | Purpose |
|---|---|---|
| `MONGODB_URI` | `mongodb+srv://<user>:<password>@<cluster>.mongodb.net/` | Atlas connection string |
| `MONGODB_DB` | `wine_etl` | Database to load into (created automatically on the first write) |

Setup:
```bash
cp .env.example .env    # then fill in your real values
```

- `.env` is listed in `.gitignore` and `.dockerignore`, so credentials are never committed or built into the image.
- **Don't put quotes around values.** `docker run --env-file` keeps quotes as part of the value.

---

## Output

Every run writes these three files to `output/`:

| File | Contents |
|---|---|
| `wines_clean.csv` | All 5,320 valid, deduplicated wines, plus `red_or_white` and `quality_tier` |
| `wine_summary.csv` | Average alcohol and count for each wine type and quality (13 rows) |
| `run_metrics.json` | Run metrics (see below) |

With the database configured, the same data goes into the MongoDB collections `wines_clean` (5,320 documents) and `wine_summary` (13 documents). Each run replaces their contents, so running twice doesn't create duplicates.

### Expected output

A correct run on the included data gives the files in [`expected_output/`](expected_output/). The output is deterministic, so you can check a run with:

```bash
diff output/wine_summary.csv expected_output/wine_summary.csv && echo "matches"
```

`wine_summary.csv`:

| red_or_white | quality | avg_alcohol | wine_count |
|---|---|---|---|
| red | 3 | 9.96 | 10 |
| red | 4 | 10.27 | 53 |
| red | 5 | 9.89 | 577 |
| red | 6 | 10.66 | 535 |
| red | 7 | 11.49 | 167 |
| red | 8 | 12.16 | 17 |
| white | 3 | 10.34 | 20 |
| white | 4 | 10.2 | 153 |
| white | 5 | 9.86 | 1175 |
| white | 6 | 10.65 | 1788 |
| white | 7 | 11.52 | 689 |
| white | 8 | 11.88 | 131 |
| white | 9 | 12.18 | 5 |

For both red and white wines, higher-rated wines have more alcohol on average.

---

## Run metrics

Each run prints a summary and saves the same numbers to `output/run_metrics.json`. A run on the included data, with MongoDB configured:

```
RUN METRICS
Rows read (red): 1599
Rows read (white): 4898
Total rows read: 6497
Rows rejected (missing_values): 0
Rows rejected (non_numeric): 0
Rows rejected (invalid_quality): 0
Rows rejected (negative_alcohol): 0
Total rows rejected: 0
Duplicates removed: 1177
Rows written (wines_clean.csv): 5320
Rows written (wine_summary.csv): 13
Rows loaded to database: 5320
Elapsed time: 8.126 s
```

Without a database, the database line reads `skipped`, and a run takes well under a second. Every row is accounted for: 6,497 read − 0 rejected − 1,177 duplicates = 5,320 written.

---

## Tests

```bash
docker run --rm wine-etl pytest -v      # or: uv run pytest -v
```

The tests use small hand-made files in `tests/fixtures/`. The red sample has 3 good rows, 4 invalid rows (blank alcohol, quality `abc`, quality `-1`, alcohol `-10`) and 1 exact duplicate. `expected_summary.csv` was worked out by hand.

| Test | Checks |
|---|---|
| `test_extract_reads_semicolon_files` | Row counts, and 12 columns per file (proves the `;` split worked) |
| `test_transform_values` | Snake_case columns, wine type labels, quality tiers, and an exact summary average (9.15) |
| `test_reject_invalid_rows` | Exactly 1 rejection for each reason; the clean rows have no blanks and numeric types |
| `test_load_csv_writes_readable_file` | Folder is created, no index column, and the data reads back unchanged |
| `test_full_pipeline_matches_expected` | All outputs exist, the summary matches the expected CSV, and the metrics add up |
| `test_database_step_skips_without_env` | No credentials → database step skipped |
| `test_database_load_with_fake_client` | Database load clears the collection and inserts every row (fake client, never the real database) |

The tests clear the `MONGODB_*` variables automatically, so they never write to a real database.

---

## Container registry

The image is published to the GitHub Container Registry. You can run it without cloning this repo:

<!-- TODO: replace <your-github-username> everywhere below, push the image, and make the package public -->

```bash
docker run --rm -v "$(pwd)/output:/app/output" ghcr.io/<your-github-username>/wine-etl:v1.0.0
```

How it was published:
```bash
docker build --platform linux/amd64 -t ghcr.io/<your-github-username>/wine-etl:v1.0.0 .
echo $GITHUB_TOKEN | docker login ghcr.io -u <your-github-username> --password-stdin
docker push ghcr.io/<your-github-username>/wine-etl:v1.0.0
```

`--platform linux/amd64` makes the image run on standard x86 servers such as EC2, even when it's built on an Apple-silicon Mac.

---

## Cloud run (AWS EC2)

<!-- TODO: fill in after the EC2 run and add the screenshots to assets/cloud-run/ -->

The published image was pulled and run on an AWS EC2 instance (`t2.micro`, Amazon Linux 2023):

```bash
sudo dnf install -y docker && sudo systemctl start docker
mkdir -p output
sudo docker run --rm -v "$(pwd)/output:/app/output" ghcr.io/<your-github-username>/wine-etl:v1.0.0
ls output/
head output/wine_summary.csv
```

Evidence:
- [Pipeline run and metrics](assets/cloud-run/run.png)
- [Output files on the instance](assets/cloud-run/output.png)
- [Console log](assets/cloud-run/console.log)

The instance was terminated after the run.

---

## Project structure

```
.
├── src/data_project_1/
│   ├── extract.py        # read the two semicolon CSVs
│   ├── transform.py      # clean, validate, dedupe, tier, summarize
│   ├── load.py           # write CSVs to output/
│   ├── database.py       # optional MongoDB load
│   ├── metrics.py        # run counts and timing
│   └── pipeline.py       # main(): E → T → L → metrics
├── tests/
│   ├── fixtures/         # small hand-made CSVs, including bad rows
│   └── test_pipeline.py
├── data/                 # UCI input files (committed)
├── expected_output/      # what a correct run produces
├── output/               # results, written at runtime (mounted)
├── assets/               # architecture diagram and cloud-run evidence
├── Dockerfile
├── .dockerignore
├── .env.example          # database variable names (no real values)
├── pyproject.toml
└── uv.lock
```

---

## License

The code is released under the [MIT License](LICENSE). The Wine Quality dataset belongs to its authors (see [Data source](#data-source)) and is used under CC BY 4.0.
