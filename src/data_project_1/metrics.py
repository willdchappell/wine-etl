import json
import time
from pathlib import Path


class RunMetrics:
    """Collects counts during a pipeline run, then prints and saves them."""

    def __init__(self):
        """Start with empty counts. Call start() when the run begins."""
        self.rows_read = {}           
        self.rows_rejected = {}       
        self.duplicates_removed = 0
        self.rows_written = {}     
        self.db_rows_loaded = None    # if none, the database step was skipped
        self.elapsed_seconds = 0.0
        self._start_time = None

    def start(self):
        """Start the run timer."""
        self._start_time = time.perf_counter()

    def stop(self):
        """Stop the run timer and record the elapsed time in seconds."""
        if self._start_time is None:
            raise RuntimeError("call start() before stop()")
        self.elapsed_seconds = round(time.perf_counter() - self._start_time, 3)

    def record_read(self, label, count):
        """Record how many rows were read from one input file."""
        self.rows_read[label] = int(count)

    def record_rejected(self, reason, count):
        """Add rejected rows under a reason (adds to any earlier count for that reason)."""
        self.rows_rejected[reason] = self.rows_rejected.get(reason, 0) + int(count)

    def record_duplicates(self, count):
        """Record how many duplicate rows were removed."""
        self.duplicates_removed = int(count)

    def record_written(self, name, count):
        """Record how many rows were written to one output file."""
        self.rows_written[name] = int(count)

    def record_db_load(self, count):
        """Record how many rows were loaded into the database (None if skipped)."""
        self.db_rows_loaded = None if count is None else int(count)

    def to_dict(self):
        """Return all metrics as a plain dict, ready for JSON."""
        return {
            "rows_read": self.rows_read,
            "total_rows_read": sum(self.rows_read.values()),
            "rows_rejected": self.rows_rejected,
            "total_rows_rejected": sum(self.rows_rejected.values()),
            "duplicates_removed": self.duplicates_removed,
            "rows_written": self.rows_written,
            "db_rows_loaded": self.db_rows_loaded,
            "elapsed_seconds": self.elapsed_seconds,
        }

    def summary(self):
        """Return a human-readable, multi-line summary of the run."""
        m = self.to_dict()
        lines = ["RUN METRICS"]
        for label, count in m["rows_read"].items():
            lines.append(f"Rows read ({label}): {count}")
        lines.append(f"Total rows read: {m['total_rows_read']}")
        for reason, count in m["rows_rejected"].items():
            lines.append(f"Rows rejected ({reason}): {count}")
        lines.append(f"Total rows rejected: {m['total_rows_rejected']}")
        lines.append(f"Duplicates removed: {m['duplicates_removed']}")
        for name, count in m["rows_written"].items():
            lines.append(f"Rows written ({name}): {count}")
        db = m["db_rows_loaded"]
        lines.append(f"Rows loaded to database: {'skipped' if db is None else db}")
        lines.append(f"Elapsed time: {m['elapsed_seconds']:.3f} s")
        return "\n".join(lines)

    def save(self, out_dir):
        """Write the metrics to out_dir/run_metrics.json and return that path."""
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / "run_metrics.json"
        path.write_text(json.dumps(self.to_dict(), indent=2))
        return path
