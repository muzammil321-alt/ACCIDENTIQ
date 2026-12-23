
"""Shared feature engineering + constants. Used by training AND prediction,
so a prediction row is built exactly the same way as a training row.

v5 SUPER (2026-12-03): feature set grows with pre-accident road/weather
columns already in the Kaggle file - 10 road flags (Amenity, Bump, Give_Way,
No_Exit, Railway, Roundabout, Station, Stop, Traffic_Calming, Turning_Loop),
Wind_Chill(F) and Wind_Direction. At predict time they take fixed sensible
defaults (documented in prediction_agent.py). NO leakage features: nothing
from End_Time, Distance(mi), End_Lat/End_Lng or Description."""
import numpy as np
import pandas as pd

ROAD_FEATURES = ["Amenity", "Bump", "Give_Way", "No_Exit", "Railway", "Roundabout",
                 "Station", "Stop", "Traffic_Calming", "Turning_Loop"]
NUMERIC_FEATURES = ["Temperature(F)", "Wind_Chill(F)", "Humidity(%)", "Pressure(in)",
    "Visibility(mi)", "Wind_Speed(mph)", "Precipitation(in)", "Start_Lat", "Start_Lng",
    "Hour", "Weekday", "Month", "Is_Weekend", "Is_Rush_Hour", "Is_Night",
    "Crossing", "Junction", "Traffic_Signal"] + ROAD_FEATURES
CATEGORICAL_FEATURES = ["State", "Weather_Condition", "Sunrise_Sunset", "Wind_Direction"]
ALL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
TARGET = "Severity"
# Columns dropped: ID/description/address-like columns can leak or add noise.
DROP_COLUMNS = ["ID", "Description", "Street", "Zipcode", "Country", "Airport_Code",
    "Weather_Timestamp", "End_Time", "End_Lat", "End_Lng", "Distance(mi)", "Number",
    "County", "Timezone", "Nautical_Twilight",
    "Civil_Twilight", "Astronomical_Twilight"]
USECOLS_HINT = ["Severity", "Start_Time", "Start_Lat", "Start_Lng", "City", "State",
    "Temperature(F)", "Wind_Chill(F)", "Humidity(%)", "Pressure(in)", "Visibility(mi)",
    "Wind_Speed(mph)", "Precipitation(in)", "Weather_Condition", "Wind_Direction",
    "Crossing", "Junction", "Traffic_Signal", "Sunrise_Sunset"] + ROAD_FEATURES

# v11 FIX: robust column-name handling. Different Kaggle exports / Excel
# round-trips can change casing or add spaces/BOM. Map every known column
# case-insensitively (ignoring surrounding spaces) to its canonical name so
# the pipeline never depends on fragile exact spelling.
KNOWN_COLUMNS = list(dict.fromkeys(
    USECOLS_HINT + DROP_COLUMNS + ALL_FEATURES +
    ["Source", "Street", "County", "Zipcode", "Country", "Timezone"]))
_CANONICAL = {c.strip().lower(): c for c in KNOWN_COLUMNS}

def normalize_columns(df):
    """Rename known columns to canonical spelling (strip + case-insensitive).
    Unknown columns are kept, with surrounding whitespace removed."""
    rename = {}
    for col in df.columns:
        clean = str(col).strip().lstrip("\ufeff").strip()
        rename[col] = _CANONICAL.get(clean.lower(), clean)
    # If normalising would create duplicates, keep the first of each name.
    df = df.rename(columns=rename)
    return df.loc[:, ~df.columns.duplicated()]

def require_columns(df, columns, stage="Training"):
    """Raise a plain-English error (never a raw KeyError) if columns miss."""
    missing = [c for c in columns if c not in df.columns]
    if missing:
        raise ValueError(
            f"{stage} cannot continue: the dataset is missing the "
            f"{', '.join(repr(c) for c in missing)} column"
            f"{'s' if len(missing) > 1 else ''}. Please use the original "
            "Kaggle US Accidents CSV with its original column names.")
    return df

def _bool_to_int(s):
    if s.dtype == bool:
        return s.astype(int)
    return s.astype(str).str.lower().isin(["true", "1", "t", "yes"]).astype(int)

def engineer_features(df):
    """Raw (cleaned) dataframe -> dataframe with ALL_FEATURES + Severity."""
    df = normalize_columns(df.copy())
    require_columns(df, ["Start_Time", TARGET], stage="Feature building")
    t = pd.to_datetime(df["Start_Time"], errors="coerce")
    df["Hour"] = t.dt.hour.fillna(12).astype(int)
    df["Weekday"] = t.dt.weekday.fillna(0).astype(int)   # Monday=0
    df["Month"] = t.dt.month.fillna(1).astype(int)
    df["Is_Weekend"] = (df["Weekday"] >= 5).astype(int)
    df["Is_Rush_Hour"] = df["Hour"].isin([7, 8, 9, 16, 17, 18]).astype(int)
    df["Is_Night"] = ((df["Hour"] >= 20) | (df["Hour"] <= 5)).astype(int)
    for c in ["Crossing", "Junction", "Traffic_Signal"] + ROAD_FEATURES:
        if c in df.columns:
            df[c] = _bool_to_int(df[c].fillna(False))
        else:
            df[c] = 0
    # Wind chill is missing on ~26% of rows; where Temperature exists and
    # chill does not, "chill = temperature" is the honest neutral value.
    if "Wind_Chill(F)" in df.columns and "Temperature(F)" in df.columns:
        df["Wind_Chill(F)"] = df["Wind_Chill(F)"].fillna(df["Temperature(F)"])
    # Cap high-cardinality weather values to the 10 most common, rest = Other
    if "Weather_Condition" in df.columns:
        top = df["Weather_Condition"].value_counts().head(10).index
        df["Weather_Condition"] = df["Weather_Condition"].where(df["Weather_Condition"].isin(top), "Other")
    # Wind direction: merge the CALM/Calm spelling split, cap to top 12.
    if "Wind_Direction" in df.columns:
        df["Wind_Direction"] = df["Wind_Direction"].replace({"Calm": "CALM"}).fillna("CALM")
        top = df["Wind_Direction"].value_counts().head(12).index
        df["Wind_Direction"] = df["Wind_Direction"].where(df["Wind_Direction"].isin(top), "Other")
    return df

def log_line(logs, agent, message):
    entry = {"agent": agent, "message": str(message)}
    logs.append(entry)
    print(f"[{agent}] {message}", flush=True)
