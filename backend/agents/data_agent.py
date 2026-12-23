"""Data Agent: finds and loads the real Kaggle CSV, reports what it found.

v11 FIX (2026-12-13): the stratified sample no longer uses
``df.groupby("Severity").apply(...)``. In pandas 3.x, groupby.apply EXCLUDES
the grouping column from each group, so the sampled frame silently lost its
"Severity" column and Cleaning then failed with KeyError: ['Severity'] on
machines that installed the latest pandas. The sampler below samples each
Severity class explicitly and keeps every column, on every pandas version.
Column names are also normalised (strip / case-insensitive) before use.
"""
import glob, os
import pandas as pd
from .common import USECOLS_HINT, log_line, normalize_columns, require_columns


def stratified_sample(df, sample_n, target="Severity", random_state=42):
    """Proportional stratified sample that keeps ALL columns (incl. target).

    Works identically on pandas 2.x and 3.x - no groupby.apply involved.
    """
    require_columns(df, [target], stage="Sampling")
    pool = df[df[target].notna()]
    if sample_n >= len(pool):
        return pool.sample(frac=1, random_state=random_state).reset_index(drop=True)
    counts = pool[target].value_counts()
    # Proportional allocation with largest-remainder rounding, so the total
    # is exactly sample_n and every class keeps its real share.
    raw = counts * (sample_n / len(pool))
    take = raw.astype(int).clip(lower=1)
    take = take.clip(upper=counts)
    while take.sum() > sample_n:  # trim from the largest class
        biggest = take.idxmax()
        if take[biggest] <= 1:
            break
        take[biggest] -= 1
    remainders = (raw - raw.astype(int)).sort_values(ascending=False)
    for cls in remainders.index:
        if take.sum() >= sample_n:
            break
        if take[cls] < counts[cls]:
            take[cls] += 1
    parts = []
    for cls, group in pool.groupby(target):
        n = int(take.get(cls, 0))
        if n > 0:
            parts.append(group.sample(n=min(n, len(group)),
                                      random_state=random_state))
    out = pd.concat(parts, ignore_index=False)
    out = out.sample(frac=1, random_state=random_state).reset_index(drop=True)
    require_columns(out, [target], stage="Sampling")
    return out


class DataAgent:
    name = "Data Agent"
    def __init__(self, data_dir, logs):
        self.data_dir, self.logs = data_dir, logs
    def find_file(self):
        pats = [os.path.join(self.data_dir, "US_Accidents_March23.csv"),
                os.path.join(self.data_dir, "US_Accidents*.csv")]
        for p in pats:
            hits = sorted(glob.glob(p))
            if hits:
                return hits[0]
        return None
    def load(self, sample_n=300000):
        path = self.find_file()
        if not path:
            raise FileNotFoundError(
                "Dataset not found. Put US_Accidents_March23.csv inside the data/ folder "
                "(see README.md for the exact Kaggle download steps).")
        size_mb = os.path.getsize(path) / 1e6
        log_line(self.logs, self.name, f"Found dataset: {os.path.basename(path)} ({size_mb:.0f} MB)")
        # Read only the columns we need - much faster and lighter on a laptop.
        # Match header names robustly (strip / case-insensitive), then rename
        # to the canonical spelling the rest of the pipeline expects.
        header = pd.read_csv(path, nrows=0).columns.tolist()
        by_lower = {str(c).strip().lstrip("\ufeff").strip().lower(): c for c in header}
        actual = [by_lower[c.lower()] for c in USECOLS_HINT if c.lower() in by_lower]
        df = pd.read_csv(path, usecols=actual, low_memory=False)
        df = normalize_columns(df)
        require_columns(df, ["Severity", "Start_Time"], stage="Data loading")
        total = len(df)
        self.total_rows_in_file = total
        log_line(self.logs, self.name, f"Loaded {total:,} real accident rows, {len(header)} columns in file")
        if total:
            t = pd.to_datetime(df["Start_Time"], errors="coerce")
            log_line(self.logs, self.name, f"Date range in file: {t.min()} to {t.max()}")
        if sample_n and total > sample_n:
            # Stratified sample so the Severity mix stays like the real full data.
            df = stratified_sample(df, int(sample_n))
            log_line(self.logs, self.name,
                     f"Stratified sample taken: {len(df):,} rows (target {sample_n:,}) - sample is real rows only")
        elif sample_n and sample_n >= total:
            log_line(self.logs, self.name,
                     f"Requested sample ({sample_n:,}) is larger than the file, "
                     f"so all {total:,} real rows in the file will be used.")
            df = df.sample(frac=1, random_state=42).reset_index(drop=True)
        return df, path
