
"""ACCIDENTIQ backend - FastAPI. Serves the GUI and the agent APIs."""
import glob, json, os, threading
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from agents.boss import Boss, AGENTS
from agents.prediction_agent import PredictionAgent
from agents.route_agent import RouteAgent
from agents.live_agent import LiveAgent, LiveServiceError
from agents.chat_agent import ChatAgent
from agents.data_agent import DataAgent

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # project root
FRONTEND = os.path.join(BASE, "frontend")
MODELS = os.path.join(BASE, "models")
BUILD = "GUI v13 - TACTICAL FUSION - CHAT AGENT - 2026-12-16"
app = FastAPI(title="ACCIDENTIQ")
boss = Boss(BASE)
_predictor = {"obj": None, "mtime": None}
_live = {"obj": None}
_chat = {"obj": None}
_lock = threading.Lock()
_json_cache = {}
_dataset_cache = {"key": None, "info": None}

def _ensure_predictor():
    """Reload the active model if best_model.pkl changed (retrain/restore)."""
    p = os.path.join(MODELS, "best_model.pkl")
    mtime = os.path.getmtime(p) if os.path.exists(p) else None
    if _predictor["obj"] is None or _predictor.get("mtime") != mtime:
        with _lock:
            mtime = os.path.getmtime(p) if os.path.exists(p) else None
            if _predictor["obj"] is None or _predictor.get("mtime") != mtime:
                _predictor["obj"] = PredictionAgent(MODELS)
                _predictor["mtime"] = mtime
                _live["obj"] = None
                _chat["obj"] = None
    return _predictor["obj"]

def read_json(name):
    # v13: cache by mtime - /api/results is polled and re-reading +
    # re-parsing metrics/hotspots JSON every time is wasted work.
    p = os.path.join(MODELS, name)
    if not os.path.exists(p):
        _json_cache.pop(name, None)
        return None
    mtime = os.path.getmtime(p)
    hit = _json_cache.get(name)
    if hit and hit[0] == mtime:
        return hit[1]
    data = json.load(open(p))
    _json_cache[name] = (mtime, data)
    return data

@app.get("/api/version")
def version(): return {"build": BUILD, "project": "US Accident Severity Prediction - Multi-Agent ML System"}

@app.get("/api/status")
def status():
    trained = read_json("metrics.json") is not None
    return {"ok": True, "build": BUILD, "trained": trained,
            "dataset_present": DataAgent(os.path.join(BASE, "data"), []).find_file() is not None,
            "training_running": boss.state["running"]}

@app.get("/api/agents")
def agents(): return {"agents": AGENTS, "state": boss.state["agents"]}

@app.get("/api/dataset/info")
def dataset_info():
    da = DataAgent(os.path.join(BASE, "data"), [])
    path = da.find_file()
    if not path:
        return {"present": False, "message": "Dataset not found. Put US_Accidents_March23.csv in the data/ folder - see the Dataset page for steps."}
    key = (path, os.path.getmtime(path), os.path.getsize(path))
    if _dataset_cache["key"] == key and _dataset_cache["info"] is not None:
        return _dataset_cache["info"]
    info = {"present": True, "file": os.path.basename(path), "size_mb": round(os.path.getsize(path) / 1e6, 1)}
    try:
        # v13: read only the header line with the stdlib (no pandas import,
        # no scan of the 158 MB file) and cache it - this endpoint is polled.
        import csv as _csv
        with open(path, newline="", encoding="utf-8", errors="replace") as f:
            info["columns"] = next(_csv.reader(f))
    except Exception as e:
        info["columns_error"] = str(e)
    _dataset_cache["key"] = key
    _dataset_cache["info"] = info
    return info

class TrainReq(BaseModel):
    sample_n: int = 300000

@app.post("/api/train")
def train(req: TrainReq):
    if boss.state["running"]:
        return {"ok": False, "message": "Training is already running"}
    if DataAgent(os.path.join(BASE, "data"), []).find_file() is None:
        return JSONResponse({"ok": False, "message": "Dataset not found in data/ folder. See Dataset page."}, status_code=400)
    boss.state["logs"] = []
    threading.Thread(target=boss.run_pipeline, args=(max(1000, min(int(req.sample_n), 2000000)),), daemon=True).start()
    return {"ok": True, "message": "Training started"}

@app.get("/api/train/status")
def train_status():
    return {"running": boss.state["running"], "done": boss.state["done"], "error": boss.state["error"],
            "outcome": boss.state.get("outcome"), "backup_available": boss.has_backup(),
            "logs": boss.state["logs"][-160:], "agents": boss.state["agents"]}

@app.post("/api/train/restore")
def train_restore():
    """One-click restore of the shipped model trio from backup_shipped/."""
    if boss.state["running"]:
        return {"ok": False, "message": "Training is running - wait for it to finish first."}
    out = boss.restore_shipped()
    _predictor["obj"] = None; _predictor["mtime"] = None
    _live["obj"] = None; _chat["obj"] = None
    return out

@app.get("/api/results")
def results():
    m, h = read_json("metrics.json"), read_json("hotspots.json")
    if not m:
        return {"trained": False, "message": "Not trained yet"}
    return {"trained": True, "metrics": m, "hotspots": h,
            "retrain": read_json("retrain_metrics.json"),
            "backup_available": boss.has_backup(),
            "outcome": boss.state.get("outcome")}

class PredictReq(BaseModel):
    state: str = "CA"; weather_condition: str = "Clear"
    temperature: float = 70; visibility: float = 10; precipitation: float = 0
    wind_speed: float = 8; humidity: float = 50; pressure: float = 30.0
    hour: int = 12; weekday: int = 2
    crossing: bool = False; junction: bool = False; traffic_signal: bool = False
    sunrise_sunset: str = "Day"

@app.post("/api/predict")
def predict(req: PredictReq):
    try:
        return {"ok": True, "prediction": _ensure_predictor().predict(req.dict())}
    except FileNotFoundError as e:
        return JSONResponse({"ok": False, "message": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "message": f"Prediction failed: {e}"}, status_code=500)

class RouteReq(BaseModel):
    from_city: str; to_city: str
    from_state: str = ""; to_state: str = ""
    hour: int = 12; weather: str = "Fair"; weekday: int = 2

@app.get("/api/map")
def map_data():
    h = read_json("hotspots.json")
    if not h:
        return {"trained": False, "message": "Not trained yet"}
    return {"trained": True, "total": h.get("total"), "severe_pct": h.get("severe_pct"),
            "hotspots_source": h.get("hotspots_source", "training_sample"),
            "cities": h.get("cities", []), "route_cities": h.get("route_cities", [])}

@app.post("/api/route")
def route(req: RouteReq):
    try:
        agent = RouteAgent(MODELS, _ensure_predictor())
        out = agent.plan({"city": req.from_city, "state": req.from_state or None},
                         {"city": req.to_city, "state": req.to_state or None},
                         hour=req.hour, weather=req.weather, weekday=req.weekday)
        return {"ok": True, "route": out}
    except FileNotFoundError as e:
        return JSONResponse({"ok": False, "message": str(e)}, status_code=400)
    except ValueError as e:
        return JSONResponse({"ok": False, "message": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "message": f"Route failed: {e}"}, status_code=500)


def _get_live():
    predictor = _ensure_predictor()
    if _live["obj"] is None:
        _live["obj"] = LiveAgent(MODELS, predictor)
    return _live["obj"]

@app.get("/api/geocode")
def geocode(q: str = ""):
    """Address search proxy (Nominatim). Needs internet; honest error if not."""
    try:
        return {"ok": True, "results": _get_live().geocode(q)}
    except LiveServiceError as e:
        return JSONResponse({"ok": False, "message": str(e), "offline": True}, status_code=503)

class LivePlace(BaseModel):
    lat: float; lng: float; label: str = ""

class LiveRouteReq(BaseModel):
    from_place: LivePlace = Field(..., alias="from")
    to_place: LivePlace = Field(..., alias="to")
    hour: int = -1; weekday: int = -1
    class Config:
        populate_by_name = True

@app.post("/api/live-route")
def live_route(req: LiveRouteReq):
    """Real road routes (OSRM) scored by real accident history + live weather."""
    try:
        out = _get_live().live_route(
            req.from_place.dict(), req.to_place.dict(),
            hour=None if req.hour < 0 else req.hour,
            weekday=None if req.weekday < 0 else req.weekday)
        return {"ok": True, "route": out}
    except LiveServiceError as e:
        return JSONResponse({"ok": False, "message": str(e), "offline": True}, status_code=503)
    except FileNotFoundError as e:
        return JSONResponse({"ok": False, "message": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"ok": False, "message": f"Live route failed: {e}"}, status_code=500)

class ChatReq(BaseModel):
    message: str = ""

@app.post("/api/chat")
def chat(req: ChatReq):
    """Built-in Chat Agent: project details + actions (route/predict/
    hotspot/weather/compare). Intent-based, no API key, grounded answers."""
    try:
        if _chat["obj"] is None:
            _chat["obj"] = ChatAgent(MODELS, _get_live().predictor, _get_live(), AGENTS)
        out = _chat["obj"].chat(req.message)
        return {"ok": True, **out}
    except Exception as e:
        return JSONResponse({"ok": False, "message": f"Chat failed: {e}"}, status_code=500)

def _warm_up():
    # v13: load the model + build chat/live agents in the background at
    # startup, so the first Predict/Chat click does not pay the load cost.
    try:
        _get_live()
        if _chat["obj"] is None:
            _chat["obj"] = ChatAgent(MODELS, _get_live().predictor, _get_live(), AGENTS)
    except Exception:
        pass  # warm-up is best-effort; endpoints still build on demand

threading.Thread(target=_warm_up, daemon=True).start()

app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
