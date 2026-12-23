
"""Feature Engineering Agent: builds model features from the raw columns."""
from .common import engineer_features, ALL_FEATURES, log_line, require_columns

class FeatureAgent:
    name = "Feature Agent"
    def __init__(self, logs): self.logs = logs
    def build(self, df):
        df = engineer_features(df)
        require_columns(df, ["Severity"], stage="Feature building")
        keep = [c for c in dict.fromkeys(ALL_FEATURES + ["Severity", "City"]) if c in df.columns]
        out = df[keep].copy()
        log_line(self.logs, self.name,
                 f"Built {len(ALL_FEATURES)} features: time (hour/weekday/rush/night), weather, road (crossing/junction/signal), location")
        return out
