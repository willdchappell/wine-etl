from pathlib import Path

from data_project_1.database import load_to_db
from data_project_1.extract import extract
from data_project_1.load import load_csv
from data_project_1.metrics import RunMetrics
from data_project_1.transform import (
    add_quality,
    add_wine_type,
    drop_duplicates,
    reject_invalid,
    standardize_columns,
    summarize,
)

DATA_DIR = Path("data")
RED_PATH = DATA_DIR / "winequality-red.csv"
WHITE_PATH = DATA_DIR / "winequality-white.csv"
OUT_DIR = Path("output")


def run_pipeline(red_path=RED_PATH, white_path=WHITE_PATH, out_dir=OUT_DIR):
    """Run every ETL step on the two input files.
    """
    metrics = RunMetrics()
    metrics.start()
    r_data, w_data = extract(red_path, white_path)
    metrics.record_read("red", len(r_data))
    metrics.record_read("white", len(w_data))
    r_data, w_data = standardize_columns(r_data, w_data)
    df = add_wine_type(r_data, w_data)

    df, rejected = reject_invalid(df)
    for reason, count in rejected.items():
        metrics.record_rejected(reason, count)

    before = len(df)
    df = drop_duplicates(df)
    metrics.record_duplicates(before - len(df))

    df = add_quality(df)
    summary = summarize(df)

    load_csv(df, out_dir, "wines_clean.csv")
    load_csv(summary, out_dir, "wine_summary.csv")
    metrics.record_written("wines_clean.csv", len(df))
    metrics.record_written("wine_summary.csv", len(summary))

    loaded = load_to_db(df, "wines_clean")
    load_to_db(summary, "wine_summary")
    metrics.record_db_load(loaded)
    metrics.stop()
    print(metrics.summary())
    metrics.save(out_dir)

    return df, summary, metrics


def main():
    """Command-line entry point: run the pipeline with the default paths."""
    run_pipeline()


if __name__ == "__main__":
    main()
