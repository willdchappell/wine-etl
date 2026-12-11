"""Load step: write DataFrames to CSV files in the output folder."""

from pathlib import Path


def load_csv(df, out_dir, filename):
    """Write df to out_dir/filename as CSV (no index column) and return the path.

    Creates out_dir if it does not exist yet.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / filename
    df.to_csv(path, index=False)
    return path
