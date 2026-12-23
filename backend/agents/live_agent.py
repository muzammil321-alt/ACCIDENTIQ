"""Live Agent (v6 LIVE): real map services for the Map & Safe Route page.

What is LIVE here (real free services, no API keys):
  * Address search  -> Nominatim (OpenStreetMap geocoding)
  * Road routes     -> OSRM public router (real road geometry, distance, time)
  * Current weather -> Open-Meteo (real current conditions at sampled points)
  * Map tiles       -> OpenStreetMap street tiles (browser, Leaflet;
                       CARTO dark basemap now requires an API key - tested
                       2026-12-13, its tiles say "API KEY REQUIRED" - so
                       free OSM tiles are used and darkened via CSS)

What is NOT live (stated plainly in the GUI):
  * Accident risk is scored from REAL accident HISTORY (2016-2023, the full
    7.7M-row dataset's hotspot cities) plus the trained model's expected
    severity under the live weather. There is no live traffic and no live
    accident feed - those need paid API keys, and this project does not fake
    them.

Risk formula for one real road route (same documented style as v5):
  Sample ~20 points evenly along the route geometry. For each point find the
  nearest of the 60 hotspot cities (haversine) and take its historical
  severe-accident share (Severity 3+4, %); weight each point by
  1 / (1 + distance_miles / 50) so points far from any known hotspot city
  count less.
  history_risk = distance-weighted average severe % along the route
  model_score  = trained model's expected severity (1..4, from predicted
                 probabilities) at the route midpoint, using LIVE weather
                 (converted to the model's units/labels) + chosen hour.
  risk_score   = 0.7 * (history_risk / 30 * 4) + 0.3 * model_score
                 (30% severe history rescales to 4.0, as in v5)
  Levels: < 1.6 Low, < 2.2 Medium, < 2.9 High, otherwise Critical.
  The route with the lowest risk_score is marked SAFEST (exactly one).

Fair-use: Nominatim policy is respected - a descriptive User-Agent, results
cached in memory, and upstream calls throttled to ~1 per second. OSRM and
Open-Meteo public endpoints are used for single user-driven requests only.
Every call has a timeout; failures raise LiveServiceError with a plain
message so the GUI can fall back to the offline map instead of breaking.
"""
import json, math, os, threading, time, urllib.parse, urllib.request
from datetime import datetime

from .common import log_line
from .route_agent import haversine_miles, RISK_LEVELS

USER_AGENT = "ACCIDENTIQ/13.0 (student project)"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
OSRM = "https://router.project-osrm.org/route/v1/driving"
OPEN_METEO = "https://api.open-meteo.com/v1/forecast"


class LiveServiceError(Exception):
    """A live service could not be reached / returned nothing usable."""


def _get_json(url, timeout=8):
    # Accept-Language: en matters (v12): without it Nominatim returns
    # local-script labels (e.g. Lahore in Urdu) and can rank a same-named
    # US village above the real city, so weather answered for the wrong
    # place. English labels also match the GUI language.
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                                "Accept": "application/json",
                                                "Accept-Language": "en"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:
        raise LiveServiceError(str(e))


# WMO weather codes (Open-Meteo) -> the model's trained top-10 weather labels.
def weather_label(code):
    if code is None:
        return "Fair", "Unknown"
    code = int(code)
    if code == 0:
        return "Clear", "Clear sky"
    if code == 1:
        return "Fair", "Mainly clear"
    if code == 2:
        return "Partly Cloudy", "Partly cloudy"
    if code == 3:
        return "Overcast", "Overcast"
    if code in (45, 48):
        return "Other", "Fog"
    if code in (51, 53, 55, 56, 57):
        return "Light Rain", "Drizzle"
    if code in (61, 63, 65, 66, 67, 80, 81, 82):
        return "Light Rain", "Rain"
    if code in (71, 73, 75, 77, 85, 86):
        return "Light Snow", "Snow"
    if code in (95, 96, 99):
        return "Light Rain", "Thunderstorm"
    return "Fair", "Unknown"


class LiveAgent:
    name = "Live Route Agent"

    def __init__(self, models_dir, predictor, logs=None):
        self.models_dir, self.predictor = models_dir, predictor
        self.logs = logs if logs is not None else []
        hp = os.path.join(models_dir, "hotspots.json")
        self.hotspots = json.load(open(hp)) if os.path.exists(hp) else {}
        self.cities = self.hotspots.get("cities", [])
        self._geocode_cache = {}
        self._weather_cache = {}
        self._lock = threading.Lock()
        self._last_nominatim = 0.0

    # ---------------- geocoding (Nominatim, cached + throttled) ----------------
    def geocode(self, q):
        q = (q or "").strip()
        if len(q) < 3:
            return []
        key = q.lower()
        if key in self._geocode_cache:
            return self._geocode_cache[key]
        # v13: throttle start-times to ~1/s (Nominatim fair use) but do
        # NOT hold the lock during the HTTP call - that serialised every
        # chat route/weather lookup behind the slowest request.
        with self._lock:
            now = time.time()
            start_at = max(now, self._last_nominatim + 1.05)
            self._last_nominatim = start_at
        wait = start_at - time.time()
        if wait > 0:
            time.sleep(wait)
        url = NOMINATIM + "?" + urllib.parse.urlencode(
            {"format": "json", "limit": 5, "q": q})
        try:
            data = _get_json(url, timeout=8)
        except LiveServiceError:
            raise LiveServiceError(
                "Address search needs internet and could not reach the "
                "map service. Check your connection, or use the offline map.")
        results = [{"label": d.get("display_name", q),
                    "lat": float(d["lat"]), "lng": float(d["lon"])}
                   for d in data if d.get("lat") and d.get("lon")]
        if len(self._geocode_cache) > 300:
            self._geocode_cache.clear()
        self._geocode_cache[key] = results
        log_line(self.logs, self.name, f"Geocode '{q}': {len(results)} result(s)")
        return results

    # ---------------- live weather (Open-Meteo) ----------------
    def live_weather(self, lat, lng):
        """Real current weather at a point, converted to model units.
        Returns None (not an exception) if the service is unreachable, so
        routing can still work with an honestly-labelled neutral fallback."""
        key = (round(lat, 2), round(lng, 2))
        hit = self._weather_cache.get(key)
        if hit and time.time() - hit[0] < 600:
            return hit[1]
        url = OPEN_METEO + "?" + urllib.parse.urlencode({
            "latitude": lat, "longitude": lng,
            "current": "temperature_2m,relative_humidity_2m,precipitation,"
                       "weather_code,wind_speed_10m,pressure_msl",
            "hourly": "visibility", "forecast_days": 1})
        try:
            d = _get_json(url)
        except LiveServiceError:
            return None
        cur = d.get("current") or {}
        if "temperature_2m" not in cur:
            return None
        # visibility (metres) for the current hour from the hourly series
        vis_m = None
        hourly = d.get("hourly") or {}
        times, viss = hourly.get("time") or [], hourly.get("visibility") or []
        cur_hour = str(cur.get("time", ""))[:13]
        for t, v in zip(times, viss):
            if str(t)[:13] == cur_hour:
                vis_m = v
                break
        if vis_m is None and viss:
            vis_m = viss[min(datetime.utcnow().hour, len(viss) - 1)]
        label, plain = weather_label(cur.get("weather_code"))
        if plain == "Fog" and (vis_m is None or vis_m > 1600):
            vis_m = 800  # fog code but no/low visibility reading: cap at ~0.5 mi
        w = {
            "condition": plain,
            "weather_label": label,
            "temperature_c": cur.get("temperature_2m"),
            "temperature_f": round(cur["temperature_2m"] * 9 / 5 + 32, 1),
            "humidity": cur.get("relative_humidity_2m"),
            "precipitation_mm": cur.get("precipitation"),
            "precipitation_in": round((cur.get("precipitation") or 0) / 25.4, 3),
            "wind_kmh": cur.get("wind_speed_10m"),
            "wind_mph": round((cur.get("wind_speed_10m") or 0) * 0.621371, 1),
            "pressure_hpa": cur.get("pressure_msl"),
            "pressure_in": round((cur.get("pressure_msl") or 1013.25) * 0.02953, 2),
            "visibility_m": vis_m,
            "visibility_mi": round(vis_m / 1609.34, 2) if vis_m is not None else 10.0,
            "observed_at_utc": cur.get("time"),
        }
        with self._lock:
            if len(self._weather_cache) > 300:
                self._weather_cache.clear()
            self._weather_cache[key] = (time.time(), w)
        return w

    # ---------------- real road routes (OSRM) + risk scoring ----------------
    def _nearest_city(self, lat, lng):
        best, best_d = None, None
        for c in self.cities:
            d = haversine_miles({"lat": lat, "lng": lng}, c)
            if best_d is None or d < best_d:
                best, best_d = c, d
        return best, best_d

    def _score_route(self, route, hour, weekday):
        coords = route["geometry"]["coordinates"]  # [lng, lat] pairs, real roads
        n = len(coords)
        # ~20 evenly spaced sample points along the real geometry
        idx = sorted(set(int(i * (n - 1) / 19) for i in range(20))) if n > 1 else [0]
        wsum, hsum, near_names = 0.0, 0.0, []
        for i in idx:
            lng, lat = coords[i][0], coords[i][1]
            city, dist = self._nearest_city(lat, lng)
            if city is None:
                continue
            w = 1.0 / (1.0 + dist / 50.0)
            wsum += w
            hsum += w * city["severe_pct"]
            if dist <= 60 and city["city"] not in near_names:
                near_names.append(city["city"])
        history_risk = hsum / wsum if wsum else 0.0
        mid_lng, mid_lat = coords[n // 2][0], coords[n // 2][1]
        mid_city, _ = self._nearest_city(mid_lat, mid_lng)
        weather = self.live_weather(mid_lat, mid_lng)
        if weather:
            inp = {"state": (mid_city or {}).get("state", "CA"),
                   "weather_condition": weather["weather_label"],
                   "temperature": weather["temperature_f"],
                   "visibility": min(10.0, max(0.1, weather["visibility_mi"])),  # dataset caps at 10 mi; display stays real
                   "precipitation": weather["precipitation_in"],
                   "wind_speed": weather["wind_mph"],
                   "humidity": weather["humidity"] if weather["humidity"] is not None else 50,
                   "pressure": weather["pressure_in"]}
        else:
            # Honest neutral fallback, labelled in the response/GUI.
            inp = {"state": (mid_city or {}).get("state", "CA"),
                   "weather_condition": "Fair", "temperature": 70,
                   "visibility": 10, "precipitation": 0.0, "wind_speed": 10,
                   "humidity": 50, "pressure": 29.9}
        inp.update({"hour": hour, "weekday": weekday,
                    "month": datetime.now().month,
                    "sunrise_sunset": "Night" if (hour >= 20 or hour <= 5) else "Day",
                    "crossing": False, "junction": False, "traffic_signal": False,
                    "lat": mid_lat, "lng": mid_lng})
        pred = self.predictor.predict(inp)
        probs = pred.get("probabilities") or {}
        expected = sum(int(k) * v for k, v in probs.items()) if probs else float(pred["severity"])
        risk = 0.7 * (history_risk / 30.0 * 4.0) + 0.3 * expected
        level = next(name for cap, name in RISK_LEVELS if risk < cap)
        # Decimate geometry for the browser (keep shape, cap ~900 points).
        step = max(1, n // 900)
        line = [[round(c[1], 5), round(c[0], 5)] for c in coords[::step]]
        if line[-1] != [round(coords[-1][1], 5), round(coords[-1][0], 5)]:
            line.append([round(coords[-1][1], 5), round(coords[-1][0], 5)])
        return {
            "distance_km": round(route["distance"] / 1000, 1),
            "distance_miles": round(route["distance"] / 1609.34, 1),
            "duration_min": round(route["duration"] / 60),
            "geometry": line,
            "history_severe_pct": round(history_risk, 2),
            "nearby_hotspot_cities": near_names[:6],
            "model_expected_severity": round(expected, 2),
            "model_severity_at_midpoint": pred["severity"],
            "live_weather": weather,
            "weather_source": "live (Open-Meteo)" if weather else
                              "unavailable - neutral weather used for the model score",
            "risk_score": round(risk, 2),
            "risk_level": level,
            "is_safest": False,
        }

    def live_route(self, frm, to, hour=None, weekday=None):
        now = datetime.now()
        hour = now.hour if hour is None else int(hour)
        weekday = now.weekday() if weekday is None else int(weekday)
        url = (f"{OSRM}/{frm['lng']},{frm['lat']};{to['lng']},{to['lat']}"
               "?alternatives=3&overview=full&geometries=geojson")
        try:
            d = _get_json(url, timeout=20)
        except LiveServiceError:
            raise LiveServiceError(
                "Live routing needs internet and could not reach the road "
                "service. Check your connection, or use the offline map.")
        if d.get("code") != "Ok" or not d.get("routes"):
            raise LiveServiceError(
                "No driving route was found between those two places "
                f"(routing service said: {d.get('code', 'unknown')}).")
        # v13: score alternatives in parallel (each does a live-weather
        # call + a model prediction) instead of one after another.
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(3, len(d["routes"]))) as pool:
            routes = list(pool.map(
                lambda r: self._score_route(r, hour, weekday), d["routes"]))
        # Safest = lowest risk; tie-break on shorter driving time. Exactly one.
        order = sorted(range(len(routes)),
                       key=lambda i: (routes[i]["risk_score"], routes[i]["duration_min"]))
        routes[order[0]]["is_safest"] = True
        routes.sort(key=lambda r: (r["risk_score"], r["duration_min"]))
        log_line(self.logs, self.name,
                 f"Live route {frm.get('label','?')} -> {to.get('label','?')}: "
                 f"{len(routes)} real road option(s), safest risk "
                 f"{routes[0]['risk_score']} ({routes[0]['distance_km']} km)")
        return {"from": frm, "to": to, "hour": hour, "routes": routes,
                "note": "Live map, real roads and live weather. Accident risk "
                        "is scored from real accident history (2016-2023). "
                        "Live traffic is not included."}
