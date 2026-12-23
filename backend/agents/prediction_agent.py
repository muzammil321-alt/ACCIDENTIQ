
"""Prediction Agent: loads the saved best model and predicts one accident scenario.

v5 SUPER additions:
  * The Predict form still only asks the v4 dropdown questions. The v5 model
    also uses extra pre-accident features; at predict time they take these
    FIXED, documented defaults (they are the neutral / most-common values):
      - 10 road flags (Amenity, Bump, Give_Way, No_Exit, Railway, Roundabout,
        Station, Stop, Traffic_Calming, Turning_Loop): 0 = not present.
        (In the real data each is present in under 3% of accidents.)
      - Wind_Chill(F): equal to the chosen Temperature (no extra chill info).
      - Wind_Direction: "CALM" (the most common value in the training data).
    An internal caller (the Route Agent) may pass explicit values, plus
    lat/lng of a real city, through the same predict() input dict.
  * case_factors: case-specific influences for THIS scenario. Method (honest,
    not SHAP): take the winning model's global feature importances (stored in
    metrics.json) and keep only the features that are in a risky/active state
    in this specific input (rules in _case_factors), ranked by importance.
"""
import os
import joblib
import pandas as pd
from .common import ALL_FEATURES, ROAD_FEATURES, log_line

RISK = {1: "Low", 2: "Medium", 3: "High", 4: "Critical"}

# v3 FINAL fix: the model was trained on the dataset's top-10 weather labels.
# Free-form labels like "Rain" are unknown to the one-hot encoder and were
# silently encoded as all-zero. Map synonyms onto a trained label.
WEATHER_SYNONYMS = {"Rain": "Light Rain", "Heavy Rain": "Other", "Snow": "Light Snow",
                    "Heavy Snow": "Other", "Fog": "Other", "Thunderstorm": "Other",
                    "Windy": "Other", "Hail": "Other", "Drizzle": "Light Rain"}

# Fixed defaults for the v5-only features (see module docstring).
PREDICT_DEFAULTS = {**{c: 0 for c in ROAD_FEATURES}, "Wind_Direction": "CALM"}

class PredictionAgent:
    name = "Prediction Agent"
    def __init__(self, models_dir, logs=None):
        self.models_dir, self.logs = models_dir, (logs if logs is not None else [])
        self._model, self._meta = None, None
    def _load(self):
        import json
        mp, jp = os.path.join(self.models_dir, "best_model.pkl"), os.path.join(self.models_dir, "metrics.json")
        if not (os.path.exists(mp) and os.path.exists(jp)):
            raise FileNotFoundError("Not trained yet. Train the model first in the Training Lab.")
        self._model = joblib.load(mp)
        self._meta = json.load(open(jp))
    def build_row(self, inp):
        hour, weekday = int(inp.get("hour", 12)), int(inp.get("weekday", 2))
        temp = float(inp.get("temperature", 70))
        row = {
            "Temperature(F)": temp, "Wind_Chill(F)": float(inp.get("wind_chill", temp)),
            "Humidity(%)": float(inp.get("humidity", 50)),
            "Pressure(in)": float(inp.get("pressure", 30.0)), "Visibility(mi)": float(inp.get("visibility", 10)),
            "Wind_Speed(mph)": float(inp.get("wind_speed", 8)), "Precipitation(in)": float(inp.get("precipitation", 0)),
            "Start_Lat": float(inp.get("lat", 39.0)), "Start_Lng": float(inp.get("lng", -98.0)),
            "Hour": hour, "Weekday": weekday, "Month": int(inp.get("month", 6)),
            "Is_Weekend": int(weekday >= 5), "Is_Rush_Hour": int(hour in [7, 8, 9, 16, 17, 18]),
            "Is_Night": int(hour >= 20 or hour <= 5),
            "Crossing": int(bool(inp.get("crossing"))), "Junction": int(bool(inp.get("junction"))),
            "Traffic_Signal": int(bool(inp.get("traffic_signal"))),
            "State": inp.get("state", "CA"),
            "Weather_Condition": WEATHER_SYNONYMS.get(inp.get("weather_condition", "Clear"),
                                                      inp.get("weather_condition", "Clear")),
            "Sunrise_Sunset": inp.get("sunrise_sunset", "Day"),
            "Wind_Direction": inp.get("wind_direction", PREDICT_DEFAULTS["Wind_Direction"]),
        }
        for c in ROAD_FEATURES:
            row[c] = int(inp.get(c.lower(), PREDICT_DEFAULTS[c]))
        return row
    def _case_factors(self, row):
        """Global importances of the winning model, filtered to features that
        are risky/active in THIS row, ranked by importance. Returns raw
        feature names; the GUI maps them to friendly labels."""
        imp = {f["feature"]: f["importance"] for f in self._meta.get("feature_importance", [])}
        med = self._meta.get("feature_medians", {})
        active = {}
        def on(feat, why_feat=None):
            if feat in imp:
                active[feat] = imp[feat]
        if row["Visibility(mi)"] < min(3.0, med.get("Visibility(mi)", 10)): on("Visibility(mi)")
        if row["Precipitation(in)"] > 0: on("Precipitation(in)")
        if row["Is_Night"]: on("Is_Night")
        if row["Is_Rush_Hour"]: on("Is_Rush_Hour")
        if row["Junction"]: on("Junction")
        if row["Crossing"]: on("Crossing")
        if row["Wind_Speed(mph)"] > max(25.0, med.get("Wind_Speed(mph)", 8)): on("Wind_Speed(mph)")
        if row["Temperature(F)"] < 32 or row["Temperature(F)"] > 95: on("Temperature(F)")
        if row["Weather_Condition"] not in ("Fair", "Clear"):
            on(f"Weather_Condition_{row['Weather_Condition']}")
        on(f"State_{row['State']}")
        on("Hour"); on("Month")
        ranked = sorted(active.items(), key=lambda kv: -kv[1])
        return [{"feature": k, "importance": round(float(v), 4)} for k, v in ranked[:5]]
    def predict(self, inp):
        if self._model is None:
            self._load()
        row = self.build_row(inp)
        X = pd.DataFrame([row])[ALL_FEATURES]
        # v13: one inference pass instead of predict()+predict_proba()
        # (the severity is the argmax class of the same probabilities).
        probs = None
        if hasattr(self._model, "predict_proba"):
            _p = self._model.predict_proba(X)[0]
            probs = {str(int(c)): round(float(p), 4)
                     for c, p in zip(self._model.classes_, _p)}
            sev = int(self._model.classes_[int(_p.argmax())])
        else:
            sev = int(self._model.predict(X)[0])
        reasons = []
        if row["Visibility(mi)"] < 3: reasons.append("Very low visibility")
        if row["Precipitation(in)"] > 0.1: reasons.append("Rain / precipitation on the road")
        if row["Is_Night"]: reasons.append("Night time")
        if row["Is_Rush_Hour"]: reasons.append("Rush hour traffic")
        if row["Junction"]: reasons.append("Accident location is a junction")
        if row["Wind_Speed(mph)"] > 25: reasons.append("Strong wind")
        top_feats = [f["feature"] for f in self._meta.get("feature_importance", [])[:5]]
        return {"severity": sev, "risk_level": RISK[sev], "probabilities": probs,
                "reasons": reasons or ["No single extreme factor - prediction is mainly from the overall pattern"],
                "case_factors": self._case_factors(row),
                "top_model_factors": top_feats, "best_model": self._meta.get("best_model")}
