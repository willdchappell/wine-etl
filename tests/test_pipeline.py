"""Tests for the wine ETL pipeline. Run with: uv run pytest -v

Fixture files (tests/fixtures/):
  red_sample.csv       8 rows: 3 good, 4 invalid (blank alcohol, quality "abc",
                       quality -1, alcohol -10) and 1 exact duplicate of row 1
  white_sample.csv     3 good rows
  expected_summary.csv the summary worked out by hand from the good rows
"""

from pathlib import Path

import pandas as pd
import pytest

from data_project_1.database import load_to_db
from data_project_1.extract import extract
from data_project_1.load import load_csv
from data_project_1.pipeline import run_pipeline
from data_project_1.transform import (
    add_quality,
    add_wine_type,
    reject_invalid,
    standardize_columns,
    summarize,
)

FIXTURES = Path(__file__).parent / "fixtures"
RED = FIXTURES / "red_sample.csv"
WHITE = FIXTURES / "white_sample.csv"


@pytest.fixture(autouse=True)
def no_database(monkeypatch):
    """Make sure no test ever writes to the real MongoDB, even if .env is loaded."""
    monkeypatch.delenv("MONGODB_URI", raising=False)
    monkeypatch.delenv("MONGODB_DB", raising=False)


# 1. Extraction ---------------------------------------------------------------
def test_extract_reads_semicolon_files():
    """Both fixture files load with the right row counts and 12 split columns."""
    r_data, w_data = extract(RED, WHITE)

    assert len(r_data) == 8
    assert len(w_data) == 3
    # If sep=";" were wrong, each file would come back as a single column.
    assert r_data.shape[1] == 12
    assert w_data.shape[1] == 12
    assert "fixed acidity" in r_data.columns
    assert r_data.loc[0, "alcohol"] == 9.4


# 2. Transformation -----------------------------------------------------------
def test_transform_values():
    """Columns are renamed, wine type and quality tier are set, and the summary is right."""
    r_data, w_data = standardize_columns(*extract(RED, WHITE))
    assert "fixed_acidity" in r_data.columns
    assert "fixed acidity" not in r_data.columns

    df = add_wine_type(r_data, w_data)
    assert len(df) == 11
    assert df.loc[0, "red_or_white"] == "red"
    assert df.loc[10, "red_or_white"] == "white"

    df, _ = reject_invalid(df)
    df = add_quality(df)
    tiers = dict(zip(df["quality"], df["quality_tier"]))
    assert tiers == {5: "low", 6: "medium", 7: "high"}

    summary = summarize(df.drop_duplicates())
    white_6 = summary[(summary["red_or_white"] == "white") & (summary["quality"] == 6)]
    assert white_6["avg_alcohol"].item() == 9.15   # (8.8 + 9.5) / 2
    assert white_6["wine_count"].item() == 2


# 3. Invalid / missing data ---------------------------------------------------
def test_reject_invalid_rows():
    """The 4 bad red rows are rejected, one for each reason, and good rows are kept."""
    r_data, w_data = standardize_columns(*extract(RED, WHITE))
    df = add_wine_type(r_data, w_data)

    clean, rejected = reject_invalid(df)

    assert rejected == {
        "missing_values": 1,
        "non_numeric": 1,
        "invalid_quality": 1,
        "negative_alcohol": 1,
    }
    assert sum(rejected.values()) == 4
    assert len(clean) == 11 - 4
    assert clean["alcohol"].min() >= 0
    assert clean["quality"].between(0, 10).all()
    assert clean.notna().all().all()
    # The column that held "abc" comes back as real numbers.
    assert pd.api.types.is_integer_dtype(clean["quality"])


# 4. Loading ------------------------------------------------------------------
def test_load_csv_writes_readable_file(tmp_path):
    """load_csv creates the folder, writes the file without an index, and the data reads back."""
    df = pd.DataFrame({"red_or_white": ["red", "white"], "alcohol": [9.4, 10.1]})
    out_dir = tmp_path / "new_folder"          # does not exist yet

    path = load_csv(df, out_dir, "test.csv")

    assert path == out_dir / "test.csv"
    back = pd.read_csv(path)
    assert list(back.columns) == ["red_or_white", "alcohol"]   # no "Unnamed: 0"
    pd.testing.assert_frame_equal(back, df)


# 5. Complete pipeline --------------------------------------------------------
def test_full_pipeline_matches_expected(tmp_path):
    """The whole pipeline on the fixtures writes all files and matches the expected summary."""
    clean, summary, metrics = run_pipeline(RED, WHITE, tmp_path)

    for name in ("wines_clean.csv", "wine_summary.csv", "run_metrics.json"):
        assert (tmp_path / name).exists()

    expected = pd.read_csv(FIXTURES / "expected_summary.csv")
    actual = pd.read_csv(tmp_path / "wine_summary.csv")
    pd.testing.assert_frame_equal(actual, expected)

    m = metrics.to_dict()
    assert m["rows_read"] == {"red": 8, "white": 3}
    assert m["total_rows_rejected"] == 4
    assert m["duplicates_removed"] == 1
    assert m["rows_written"]["wines_clean.csv"] == 6
    assert m["db_rows_loaded"] is None
    # Every row read is accounted for.
    assert m["total_rows_read"] - m["total_rows_rejected"] - m["duplicates_removed"] == len(clean)


# Bonus -----------------------------------------------------------------------
def test_database_step_skips_without_env():
    """With no MONGODB_* variables set, the database load is skipped and returns None."""
    df = pd.DataFrame({"a": [1]})
    assert load_to_db(df, "anything", env={}) is None


def test_database_load_with_fake_client():
    """load_to_db empties the collection, then inserts every row (uses a fake client, not Atlas)."""
    calls = []

    class FakeCollection:
        def delete_many(self, query):
            calls.append(("delete_many", query))

        def insert_many(self, docs):
            calls.append(("insert_many", docs))

    class FakeClient:
        def __init__(self, uri, **kwargs):
            self.uri = uri

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def __getitem__(self, name):
            return {"wines": FakeCollection()}

    df = pd.DataFrame({"red_or_white": ["red", "white"], "alcohol": [9.4, 10.1]})
    env = {"MONGODB_URI": "mongodb://fake", "MONGODB_DB": "test_db"}

    count = load_to_db(df, "wines", env=env, client_factory=FakeClient)

    assert count == 2
    assert calls[0] == ("delete_many", {})
    assert calls[1][0] == "insert_many"
    assert calls[1][1][0] == {"red_or_white": "red", "alcohol": 9.4}
