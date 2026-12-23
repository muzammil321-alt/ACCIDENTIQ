
"""Evaluation Agent: real metrics for every model, picks the best by F1-macro."""
import numpy as np
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix
from .common import log_line

class EvaluationAgent:
    name = "Evaluation Agent"
    def __init__(self, logs): self.logs = logs
    def evaluate(self, trained, split):
        X_tr, X_te, y_tr, y_te = split
        results, importances = {}, {}
        best_name, best_f1 = None, -1.0
        for name, pipe in trained.items():
            pred = pipe.predict(X_te)
            p, r, f1, _ = precision_recall_fscore_support(y_te, pred, average="macro", zero_division=0)
            results[name] = {
                "accuracy": round(float(accuracy_score(y_te, pred)), 4),
                "precision_macro": round(float(p), 4), "recall_macro": round(float(r), 4),
                "f1_macro": round(float(f1), 4),
                "confusion_matrix": confusion_matrix(y_te, pred, labels=[1, 2, 3, 4]).tolist(),
            }
            if f1 > best_f1:
                best_f1, best_name = float(f1), name
            model = pipe.named_steps["model"]
            if hasattr(model, "feature_importances_"):
                names = pipe.named_steps["prep"].get_feature_names_out()
                imp = sorted(zip(names, model.feature_importances_), key=lambda x: -x[1])
                importances[name] = [{"feature": str(k).split("__")[-1], "importance": round(float(v), 4)}
                                     for k, v in imp[:15]]
            log_line(self.logs, self.name,
                     f"{name}: accuracy={results[name]['accuracy']}, F1-macro={results[name]['f1_macro']}")
        log_line(self.logs, self.name, f"Best model by F1-macro: {best_name} (F1={best_f1:.4f})")
        # Feature importance: best model's own if it has one, else best tree model.
        fi = importances.get(best_name)
        if fi is None and importances:
            tree_best = max(importances, key=lambda k: results[k]["f1_macro"])
            fi = importances[tree_best]
        return results, best_name, (fi or [])
