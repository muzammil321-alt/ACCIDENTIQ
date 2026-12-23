"""Cleaning Agent: duplicates, missing Severity, missing values.

v11 FIX: normalises column names first and fails with a plain-English
message (never a raw KeyError) if Severity is genuinely absent.
"""
import pandas as pd
from .common import log_line, normalize_columns, require_columns

class CleaningAgent:
    name = "Cleaning Agent"
    def __init__(self, logs): self.logs = logs
    def clean(self, df):
        df = normalize_columns(df.copy())
        require_columns(df, ["Severity"], stage="Cleaning")
        before = len(df)
        df = df.drop_duplicates()
        df["Severity"] = pd.to_numeric(df["Severity"], errors="coerce")
        df = df.dropna(subset=["Severity"])
        df["Severity"] = df["Severity"].astype(int)
        df = df[df["Severity"].isin([1, 2, 3, 4])]
        if df.empty:
            raise ValueError(
                "Cleaning removed every row: no valid Severity values (1-4) "
                "were found in the dataset. Please check the CSV file.")
        # Weather is important; rows without it get the most common value later
        # by the model pipeline imputer, so we keep them here.
        log_line(self.logs, self.name,
                 f"Cleaned: {before:,} -> {len(df):,} rows ({before-len(df):,} duplicates/invalid removed)")
        missing_top = df.isna().sum().sort_values(ascending=False).head(5)
        log_line(self.logs, self.name,
                 "Most missing values (filled by median/mode in the model pipeline): " +
                 ", ".join(f"{c}={int(v)}" for c, v in missing_top.items()))
        return df
