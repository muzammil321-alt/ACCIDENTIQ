
"""Route Agent (v5 SUPER): "Best Path / Safe Route" planning on the Map page.

Honesty first: this is NOT live navigation and NOT live traffic. It ranks a
few candidate routes between two real hotspot cities using
  (a) REAL historical accident statistics (2016-2023, full dataset) of the
      cities on each route, and
  (b) the trained model's severity prediction for the traveller's chosen
      hour + weather, evaluated at each route's midpoint city.

Candidate routes: the direct corridor (start -> end) plus routes via 1-2
intermediate hub cities picked from the top-40 hotspot cities by geography:
hubs whose detour is smallest and which lie near the straight line
(perpendicular distance to the start-end line), one "northern/eastern" and
one "southern/western" style alternative when available.

Risk formula (also shown in plain words in the GUI):
  For every city c on a route, let sev_c = its historical severe-accident
  share (Severity 3+4, %) and n_c = its historical accident count.
  history_risk = sum(n_c * sev_c) / sum(n_c)          (count-weighted severe %)
  model_score  = expected severity from the trained model at the route
                 midpoint for the chosen hour/weather (1..4 scale), from the
                 model's predicted probabilities.
  risk_score   = 0.7 * (history_risk / 30 * 4) + 0.3 * model_score
                 (history severe % is rescaled: 30% severe -> 4.0)
  Levels: < 1.6 Low, < 2.2 Medium, < 2.9 High, otherwise Critical.
Distance is the sum of haversine distances between consecutive cities
(straight-line segments, so it UNDERSTATES real road distance - labelled
"approx" in the GUI).
"""
import json, math, os
from .common import log_line

RISK_LEVELS = [(1.6, "Low"), (2.2, "Medium"), (2.9, "High"), (99, "Critical")]

def haversine_miles(a, b):
    R = 3958.8
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    dp = math.radians(b["lat"] - a["lat"]); dl = math.radians(b["lng"] - a["lng"])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))

def _line_dist_miles(p, a, b):
    """Perpendicular distance from point p to the straight line a-b (miles, equirect approx)."""
    ax, ay = a["lng"], a["lat"]; bx, by = b["lng"], b["lat"]; px, py = p["lng"], p["lat"]
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 == 0:
        return haversine_miles(p, a)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    q = {"lat": ay + t * dy, "lng": ax + t * dx}
    return haversine_miles(p, q), t

class RouteAgent:
    name = "Route Agent"
    def __init__(self, models_dir, predictor, logs=None):
        self.models_dir, self.predictor = models_dir, predictor
        self.logs = logs if logs is not None else []
        hp = os.path.join(models_dir, "hotspots.json")
        self.hotspots = json.load(open(hp)) if os.path.exists(hp) else {}
        self.cities = self.hotspots.get("route_cities") or self.hotspots.get("cities", [])[:40]
        self.by_key = {(c["city"], c["state"]): c for c in self.cities}

    def _find(self, city, state=None):
        if state and (city, state) in self.by_key:
            return self.by_key[(city, state)]
        for c in self.cities:
            if c["city"] == city:
                return c
        return None

    def plan(self, from_city, to_city, hour=12, weather="Fair", weekday=2):
        a, b = self._find(from_city.get("city"), from_city.get("state")), \
               self._find(to_city.get("city"), to_city.get("state"))
        if not a or not b:
            raise ValueError("Unknown city. Pick a From and To city from the dropdown list.")
        if a is b:
            raise ValueError("From and To are the same city - pick two different cities.")
        direct = haversine_miles(a, b)
        # candidate hubs: near the corridor, small detour, not the endpoints
        cands = []
        for c in self.cities:
            if c is a or c is b:
                continue
            detour = haversine_miles(a, c) + haversine_miles(c, b)
            if detour > direct * 1.45 + 60:
                continue
            off, t = _line_dist_miles(c, a, b)
            if 0.12 < t < 0.88:
                cands.append((detour, off, c))
        cands.sort(key=lambda x: x[0])
        routes_def = [[a, b]]
        if cands:
            routes_def.append([a, cands[0][2], b])
        if len(cands) > 1:
            # second alternative: the candidate on the opposite side of the line / farthest along it
            first = cands[0][2]
            alt = None
            for detour, off, c in cands[1:]:
                if haversine_miles(c, first) > 120:
                    alt = c; break
            if alt is not None:
                routes_def.append([a, alt, b])
        if len(routes_def) == 1:
            # Short corridors may have NO hub inside the strict corridor band
            # (e.g. Miami -> Orlando). Fall back to the single lowest-detour
            # other top city within 1.6x the direct distance, so the traveller
            # still gets one real alternative (Miami -> Tampa -> Orlando is
            # the actual I-75/I-4 road alternative).
            extra = []
            for c in self.cities:
                if c is a or c is b:
                    continue
                detour = haversine_miles(a, c) + haversine_miles(c, b)
                if detour <= direct * 1.6 + 80:
                    extra.append((detour, c))
            if extra:
                extra.sort(key=lambda x: x[0])
                routes_def.append([a, extra[0][1], b])
        routes = [self._score(r, hour, weather, weekday) for r in routes_def]
        routes.sort(key=lambda r: r["risk_score"])
        for i, r in enumerate(routes):
            r["is_safest"] = (i == 0)
        log_line(self.logs, self.name,
                 f"Route {a['city']} -> {b['city']}: {len(routes)} options, safest via "
                 f"{' -> '.join(c['city'] for c in routes[0]['cities'])} (risk {routes[0]['risk_score']})")
        return {"from": a, "to": b, "hour": hour, "weather": weather, "routes": routes,
                "note": "Based on real accident history 2016-2023 - not live traffic."}

    def _score(self, cities_on_route, hour, weather, weekday):
        tot_n = sum(c["total"] for c in cities_on_route)
        history_risk = sum(c["total"] * c["severe_pct"] for c in cities_on_route) / max(tot_n, 1)
        mid = cities_on_route[len(cities_on_route) // 2]
        pred = self.predictor.predict({
            "state": mid["state"], "weather_condition": weather, "temperature": 70,
            "visibility": 10, "precipitation": 0.25 if "Rain" in weather else 0.0,
            "wind_speed": 10, "humidity": 50, "pressure": 29.9,
            "hour": hour, "weekday": weekday,
            "sunrise_sunset": "Night" if (hour >= 20 or hour <= 5) else "Day",
            "crossing": False, "junction": False, "traffic_signal": False,
            "lat": mid["lat"], "lng": mid["lng"]})
        probs = pred.get("probabilities") or {}
        expected = sum(int(k) * v for k, v in probs.items()) if probs else float(pred["severity"])
        risk = 0.7 * (history_risk / 30.0 * 4.0) + 0.3 * expected
        level = next(name for cap, name in RISK_LEVELS if risk < cap)
        dist = sum(haversine_miles(cities_on_route[i], cities_on_route[i + 1])
                   for i in range(len(cities_on_route) - 1))
        return {"name": " -> ".join(c["city"] for c in cities_on_route),
                "cities": cities_on_route, "distance_miles": round(dist),
                "historical_accidents": int(tot_n),
                "history_severe_pct": round(history_risk, 2),
                "model_expected_severity": round(expected, 2),
                "model_severity_at_midpoint": pred["severity"],
                "risk_score": round(risk, 2), "risk_level": level, "is_safest": False}
