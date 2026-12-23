
"""Training Agent: trains and compares several real ML models.

v5 SUPER (2026-12-03): the competition grows from 4 to 6 model families -
Logistic Regression, Decision Tree, Random Forest (the v4 champion config),
HistGradientBoosting, XGBoost and LightGBM. XGBoost/LightGBM are imported
defensively: on a machine without them the other four still train.
The winner is chosen by F1-macro only (see Evaluation Agent).
"""
import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin, clone
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier
from sklearn.model_selection import train_test_split
from sklearn.utils.multiclass import check_classification_targets
from sklearn.utils.validation import check_is_fitted
from .common import NUMERIC_FEATURES, CATEGORICAL_FEATURES, log_line, require_columns


class LabelShiftClassifier(BaseEstimator, ClassifierMixin):
    """Wrap a booster that needs 0-based labels (XGBoost / LightGBM) so the
    rest of the project always sees the real Severity labels 1-4.
    Defined here (an importable project module) so a saved pipeline that
    contains this wrapper can be unpickled by the running app."""
    _estimator_type = "classifier"

    def __init__(self, base=None):
        self.base = base

    def fit(self, X, y, **kw):
        check_classification_targets(y)
        self.classes_ = np.unique(y)
        self._base = clone(self.base)
        self._base.fit(X, np.asarray(y) - self.classes_[0], **kw)
        if hasattr(self._base, "feature_importances_"):
            self.feature_importances_ = self._base.feature_importances_
        return self

    def predict(self, X):
        check_is_fitted(self, "_base")
        return self._base.predict(X) + self.classes_[0]

    def predict_proba(self, X):
        check_is_fitted(self, "_base")
        return self._base.predict_proba(X)


def make_preprocessor():
    num = Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler())])
    # Dense one-hot (v2 fix): with 49 states the combined matrix is sparse and
    # HistGradientBoosting refuses sparse input. ~120 columns, still light.
    cat = Pipeline([("imputer", SimpleImputer(strategy="most_frequent")),
                    ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False))])
    return ColumnTransformer([("num", num, NUMERIC_FEATURES), ("cat", cat, CATEGORICAL_FEATURES)])


def candidate_models():
    models = {
        "Logistic Regression": LogisticRegression(max_iter=1000, class_weight="balanced"),
        "Decision Tree": DecisionTreeClassifier(max_depth=20, class_weight="balanced", random_state=42),
        # v4 champion config, kept as the fair baseline in the v5 competition.
        "Random Forest": RandomForestClassifier(n_estimators=40, max_depth=21, min_samples_leaf=6,
                                                class_weight="balanced_subsample",
                                                n_jobs=-1, random_state=42),
        "Gradient Boosting": HistGradientBoostingClassifier(max_iter=200, random_state=42),
    }
    try:
        from xgboost import XGBClassifier
        models["XGBoost"] = LabelShiftClassifier(XGBClassifier(
            n_estimators=300, max_depth=7, learning_rate=0.08, subsample=0.9,
            colsample_bytree=0.9, tree_method="hist", n_jobs=-1, random_state=42))
    except Exception:
        pass
    try:
        from lightgbm import LGBMClassifier
        models["LightGBM"] = LabelShiftClassifier(LGBMClassifier(
            n_estimators=400, num_leaves=63, learning_rate=0.06, subsample=0.9,
            colsample_bytree=0.9, n_jobs=-1, random_state=42, verbose=-1))
    except Exception:
        pass
    return models


class TrainingAgent:
    name = "Training Agent"
    def __init__(self, logs): self.logs = logs
    def train(self, df):
        require_columns(df, NUMERIC_FEATURES + CATEGORICAL_FEATURES + ["Severity"], stage="Training")
        counts = df["Severity"].value_counts()
        if len(counts) < 2 or int(counts.min()) < 2:
            raise ValueError("Training cannot continue: the sample does not contain enough rows of every Severity class. Please choose a larger sample size.")
        X = df[NUMERIC_FEATURES + CATEGORICAL_FEATURES]
        y = df["Severity"].astype(int)
        X_tr, X_te, y_tr, y_te = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y)
        log_line(self.logs, self.name,
                 f"Stratified split: {len(X_tr):,} train / {len(X_te):,} test rows. "
                 f"Class mix (train): {y_tr.value_counts().sort_index().to_dict()}")
        trained = {}
        for name, model in candidate_models().items():
            log_line(self.logs, self.name, f"Training {name} ...")
            pipe = Pipeline([("prep", make_preprocessor()), ("model", model)])
            pipe.fit(X_tr, y_tr)
            trained[name] = pipe
            log_line(self.logs, self.name, f"Finished {name}")
        return trained, (X_tr, X_te, y_tr, y_te)
