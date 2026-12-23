"""Boss Agent: orchestrates the whole pipeline and records live progress.

v11 FIX (2026-12-13):
- Human-readable errors only (never a raw "['Severity']" KeyError).
- On ANY failure every agent status is reset cleanly - no agent is left
  stuck on WORKING - and TRAIN can simply be pressed again.
- Shipped-model protection: the shipped model/metrics/hotspots are backed
  up to models/backup_shipped/ before a retrain. A retrain candidate is
  saved separately (models/retrain_candidate.pkl + retrain_metrics.json)
  and only becomes the active model if its best F1-macro BEATS the shipped
  model's F1. Otherwise the shipped model stays active, and the GUI says
  so in plain English. One-click restore of the shipped trio is supported.
  Shipped hotspots (computed from all 7.7M rows) are never overwritten by
  a sample retrain.
"""
import json, os, shutil, threading
from datetime import datetime
from .data_agent import DataAgent
from .cleaning_agent import CleaningAgent
from .feature_agent import FeatureAgent
from .training_agent import TrainingAgent
from .evaluation_agent import EvaluationAgent
from .hotspot_agent import HotspotAgent
from .common import ALL_FEATURES, NUMERIC_FEATURES, log_line
import joblib

AGENTS = [
    {"id": "boss", "name": "Boss", "role": "Orchestrator - controls the whole pipeline"},
    {"id": "data", "name": "Data Agent", "role": "Loads the real Kaggle US Accidents CSV"},
    {"id": "cleaning", "name": "Cleaning Agent", "role": "Duplicates, missing values, invalid rows"},
    {"id": "feature", "name": "Feature Agent", "role": "Hour, rush hour, night, weekend + encoding"},
    {"id": "training", "name": "Training Agent", "role": "Trains Logistic Regression, Decision Tree, Random Forest, Gradient Boosting, XGBoost, LightGBM"},
    {"id": "evaluation", "name": "Evaluation Agent", "role": "Accuracy, F1, confusion matrix - picks the best model"},
    {"id": "prediction", "name": "Prediction Agent", "role": "Predicts severity for a new scenario"},
    {"id": "hotspot", "name": "Hotspot Agent", "role": "Top states, cities, hours and weather hotspots"},
    {"id": "route", "name": "Route Agent", "role": "Map hotspots + safest route from real accident history"},
    {"id": "live", "name": "Live Route Agent", "role": "Live street map, real road routes (OSRM) + live weather (Open-Meteo)"},
    {"id": "chat", "name": "Chat Agent", "role": "Built-in assistant - explains the project and does work on command (EN + Roman Urdu, no API key)"},
]

SHIPPED_FILES = ["best_model.pkl", "metrics.json", "hotspots.json"]


def human_error(e):
    """Turn any exception into a plain-English sentence for the GUI log."""
    if isinstance(e, KeyError):
        cols = e.args[0] if e.args else "?"
        if isinstance(cols, (list, tuple)):
            cols = ", ".join(str(c) for c in cols)
        return (f"Training stopped: a required data column is missing ({cols}). "
                "Please use the original Kaggle US Accidents CSV with its "
                "original column names. Your shipped model was not changed - "
                "you can press TRAIN ALL MODELS again.")
    if isinstance(e, (FileNotFoundError, ValueError)):
        return f"{e} Your shipped model was not changed - you can press TRAIN ALL MODELS again."
    return (f"Training stopped because of an unexpected problem "
            f"({type(e).__name__}: {e}). Your shipped model was not changed - "
            "you can press TRAIN ALL MODELS again.")


class Boss:
    def __init__(self, base_dir):
        self.base_dir = base_dir
        self.data_dir = os.path.join(base_dir, "data")
        self.models_dir = os.path.join(base_dir, "models")
        self.backup_dir = os.path.join(self.models_dir, "backup_shipped")
        self.state = {"running": False, "done": False, "error": None, "logs": [],
                      "outcome": None,
                      "agents": {a["id"]: {"status": "idle", "message": "Waiting"} for a in AGENTS}}
        self.lock = threading.Lock()

    def _set(self, agent_id, status, message):
        with self.lock:
            self.state["agents"][agent_id] = {"status": status, "message": message}

    def _reset_agents(self, boss_status, boss_message):
        """No agent may stay stuck on WORKING after success or failure."""
        with self.lock:
            for a in AGENTS:
                cur = self.state["agents"][a["id"]]
                if a["id"] == "boss":
                    self.state["agents"][a["id"]] = {"status": boss_status, "message": boss_message}
                elif cur["status"] == "working":
                    self.state["agents"][a["id"]] = {
                        "status": "idle",
                        "message": "Stopped - press TRAIN ALL MODELS to try again"
                        if boss_status == "error" else "Waiting"}

    # ---- shipped-model protection -------------------------------------
    def _read_metrics(self):
        p = os.path.join(self.models_dir, "metrics.json")
        try:
            return json.load(open(p)) if os.path.exists(p) else None
        except Exception:
            return None

    def _shipped_f1(self, metrics):
        if not metrics:
            return None
        try:
            return float(metrics["models"][metrics["best_model"]]["f1_macro"])
        except Exception:
            return None

    def ensure_backup(self):
        """Back up the shipped trio once; never overwrite the first backup."""
        os.makedirs(self.backup_dir, exist_ok=True)
        made = []
        for name in SHIPPED_FILES:
            src = os.path.join(self.models_dir, name)
            dst = os.path.join(self.backup_dir, name)
            if os.path.exists(src) and not os.path.exists(dst):
                shutil.copy2(src, dst)
                made.append(name)
        return made

    def has_backup(self):
        return os.path.exists(os.path.join(self.backup_dir, "best_model.pkl"))

    def restore_shipped(self):
        if not self.has_backup():
            return {"ok": False,
                    "message": "No shipped-model backup exists yet. A backup is "
                               "created automatically before the first retrain."}
        for name in SHIPPED_FILES:
            src = os.path.join(self.backup_dir, name)
            if os.path.exists(src):
                shutil.copy2(src, os.path.join(self.models_dir, name))
        msg = ("Shipped model restored. The original shipped model "
               "(trained on 1,500,000 rows) is active again.")
        self.state["outcome"] = {"replaced": False, "restored": True, "message": msg}
        self._reset_agents("done", "Shipped model restored")
        log_line(self.state["logs"], "Boss", msg)
        return {"ok": True, "message": msg}

    # ---- pipeline ------------------------------------------------------
    def run_pipeline(self, sample_n=300000):
        logs = self.state["logs"]
        try:
            self.state.update(running=True, done=False, error=None, outcome=None)
            for a in AGENTS:
                self._set(a["id"], "idle", "Waiting")
            self._set("boss", "working", "Pipeline started")
            os.makedirs(self.models_dir, exist_ok=True)
            shipped_metrics = self._read_metrics()
            shipped_f1 = self._shipped_f1(shipped_metrics)
            shipped_name = (shipped_metrics or {}).get("best_model")
            shipped_rows = (shipped_metrics or {}).get("sample_size") or (shipped_metrics or {}).get("rows_analysed")
            if shipped_metrics:
                made = self.ensure_backup()
                log_line(logs, "Boss",
                         f"Shipped model protected: {shipped_name} "
                         f"(F1-macro {shipped_f1}) is backed up"
                         + (" now." if made else " (backup already existed).")
                         + " A retrain only replaces it if it scores a better F1.")
            data_agent = DataAgent(self.data_dir, logs)
            self._set("data", "working", "Loading dataset")
            df, path = data_agent.load(sample_n)
            self._set("data", "done", f"{len(df):,} rows ready")
            self._set("cleaning", "working", "Cleaning data")
            df = CleaningAgent(logs).clean(df); self._set("cleaning", "done", "Data cleaned")
            self._set("feature", "working", "Building features")
            df = FeatureAgent(logs).build(df); self._set("feature", "done", "Features built")
            self._set("hotspot", "working", "Computing hotspots")
            hotspots = HotspotAgent(logs).compute(df); self._set("hotspot", "done", "Hotspots ready")
            self._set("training", "working", "Training all models")
            trained, split = TrainingAgent(logs).train(df); self._set("training", "done", "Models trained")
            self._set("evaluation", "working", "Evaluating models")
            results, best_name, fi = EvaluationAgent(logs).evaluate(trained, split)
            self._set("evaluation", "done", f"Best: {best_name}")
            candidate_f1 = float(results[best_name]["f1_macro"])
            medians = {c: float(df[c].median()) for c in NUMERIC_FEATURES if c in df.columns}
            metrics = {"best_model": best_name, "best_model_label": best_name,
                       "models": results, "feature_importance": fi,
                       "features": ALL_FEATURES, "feature_medians": medians,
                       "training_rows": int(len(split[0])),
                       "test_rows": int(len(split[1])),
                       "sample_size": int(len(df)),
                       "sample_n_requested": int(sample_n),
                       "rows_analysed": int(len(df)),
                       "class_distribution": {str(int(k)): int(v) for k, v in df["Severity"].value_counts().sort_index().items()},
                       "dataset_file": os.path.basename(path),
                       "dataset_rows_total": int(getattr(data_agent, "total_rows_in_file", len(df))),
                       "trained_at": datetime.now().isoformat(timespec="seconds")}
            # Candidate is always saved separately first - never straight
            # over the shipped model.
            joblib.dump(trained[best_name],
                        os.path.join(self.models_dir, "retrain_candidate.pkl"))
            replaced = False
            if shipped_f1 is None:
                replaced = True
                message = (f"New model saved: {best_name} (F1-macro {candidate_f1:.4f}) "
                           "is now the active model. There was no shipped model to protect.")
            elif candidate_f1 > shipped_f1:
                replaced = True
                message = (f"New model saved because it scored better: {best_name} "
                           f"F1-macro {candidate_f1:.4f} beats the shipped "
                           f"{shipped_name} F1-macro {shipped_f1:.4f}. The shipped "
                           "model is backed up - use RESTORE SHIPPED MODEL to go back.")
            else:
                message = (f"Your shipped model is still active. This retrain's best "
                           f"({best_name}, F1-macro {candidate_f1:.4f}) did not beat the "
                           f"shipped {shipped_name} (F1-macro {shipped_f1:.4f}"
                           + (f", trained on {int(shipped_rows):,} rows" if shipped_rows else "")
                           + "), so nothing was overwritten. The retrain "
                           "results are shown below for comparison.")
            metrics["retrain_outcome"] = {
                "replaced": replaced, "candidate_model": best_name,
                "candidate_f1_macro": candidate_f1,
                "shipped_model": shipped_name, "shipped_f1_macro": shipped_f1,
                "message": message}
            with open(os.path.join(self.models_dir, "retrain_metrics.json"), "w") as f:
                json.dump(metrics, f, indent=2)
            if replaced:
                self.ensure_backup()
                shutil.copy2(os.path.join(self.models_dir, "retrain_candidate.pkl"),
                             os.path.join(self.models_dir, "best_model.pkl"))
                active = dict(metrics)
                active["selection_note"] = message
                with open(os.path.join(self.models_dir, "metrics.json"), "w") as f:
                    json.dump(active, f, indent=2)
                if not os.path.exists(os.path.join(self.models_dir, "hotspots.json")):
                    with open(os.path.join(self.models_dir, "hotspots.json"), "w") as f:
                        json.dump(hotspots, f, indent=2)
                else:
                    log_line(logs, "Boss",
                             "Map hotspots kept from the full 7.7 million-row "
                             "analysis (not overwritten by this sample retrain).")
            self.state["outcome"] = metrics["retrain_outcome"]
            self._set("prediction", "done",
                      "New model active - prediction is ready" if replaced
                      else "Shipped model still active - prediction is ready")
            log_line(logs, "Boss", message)
            log_line(logs, "Boss",
                     f"Pipeline complete. Retrain best: {best_name} "
                     f"(F1-macro {candidate_f1:.4f}).")
            self.state.update(done=True)
            self._reset_agents("done", message)
        except Exception as e:
            msg = human_error(e)
            self.state["error"] = msg
            self.state["outcome"] = {"replaced": False, "error": True, "message": msg}
            log_line(logs, "Boss", f"FAILED: {msg}")
            self._reset_agents("error", msg)
        finally:
            self.state["running"] = False
