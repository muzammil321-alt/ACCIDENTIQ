
"""Hotspot Agent: real counts computed from the cleaned sampled data.

v5 SUPER: also emits a "cities" list (top 60 by count) with each city's real
centroid (mean Start_Lat/Start_Lng), severe share and peak accident hour -
this powers the Map & Safe Route page. The shipped v5 hotspots.json was
computed the same way over the FULL 7.7M-row dataset (chunked aggregation);
a GUI retrain recomputes it from whatever sample was loaded, and the
"hotspots_source" field says which one a given file came from.
"""
from .common import log_line, require_columns

class HotspotAgent:
    name = "Hotspot Agent"
    def __init__(self, logs): self.logs = logs
    def compute(self, df):
        require_columns(df, ["Severity"], stage="Hotspot calculation")
        total = len(df)
        severe_pct = round(float((df["Severity"] >= 3).mean() * 100), 2) if total else 0.0
        out = {
            "total": int(total),
            "hotspots_source": "training_sample",
            "by_state_top10": {str(k): int(v) for k, v in df["State"].value_counts().head(10).items()} if "State" in df else {},
            "by_city_top10": {str(k): int(v) for k, v in df["City"].value_counts().head(10).items()} if "City" in df else {},
            "by_hour": {str(int(k)): int(v) for k, v in df["Hour"].value_counts().sort_index().items()} if "Hour" in df else {},
            "by_weather_top10": {str(k): int(v) for k, v in df["Weather_Condition"].value_counts().head(10).items()} if "Weather_Condition" in df else {},
            "severity_distribution": {str(int(k)): int(v) for k, v in df["Severity"].value_counts().sort_index().items()},
            "severe_pct": severe_pct,
            "cities": [],
            "route_cities": [],
        }
        if {"City", "State", "Start_Lat", "Start_Lng"}.issubset(df.columns):
            g = df.groupby(["City", "State"])
            stats = g.agg(total=("Severity", "size"),
                          severe=("Severity", lambda s: int((s >= 3).sum())),
                          lat=("Start_Lat", "mean"), lng=("Start_Lng", "mean")).reset_index()
            peak = {}
            if "Hour" in df.columns:
                hg = df.groupby(["City", "State", "Hour"]).size().reset_index(name="n")
                for r in hg.sort_values("n").itertuples(index=False):
                    peak[(r.City, r.State)] = (int(r.Hour), int(r.n))  # last = max per city
            cities = []
            for r in stats.itertuples(index=False):
                ph, phn = peak.get((r.City, r.State), (None, 0))
                cities.append({"city": str(r.City), "state": str(r.State), "total": int(r.total),
                               "severe": int(r.severe),
                               "severe_pct": round(100.0 * r.severe / r.total, 2) if r.total else 0.0,
                               "lat": round(float(r.lat), 5), "lng": round(float(r.lng), 5),
                               "peak_hour": ph, "peak_hour_count": phn})
            cities.sort(key=lambda c: -c["total"])
            out["cities"] = cities[:60]
            out["route_cities"] = cities[:40]
        log_line(self.logs, self.name,
                 f"Hotspots computed: severe (3+4) = {severe_pct}% of {total:,} analysed accidents")
        return out
