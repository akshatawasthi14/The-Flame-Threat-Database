"""Train and evaluate the analyst threat classifier on generated data."""
import argparse
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import confusion_matrix, f1_score, log_loss, recall_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from app.enums import ThreatLevel
from app.ml.features import CATEGORICAL, FEATURES, NUMERIC

DATA = Path(__file__).resolve().parents[3] / "data"
ARTIFACT = Path(__file__).with_name("trained_models") / "threat_classifier.joblib"
LEVELS = [level.value for level in ThreatLevel]


def evaluate(model, frame):
    actual = frame["threat_level"]
    guessed = model.predict(frame[FEATURES])
    probabilities = model.predict_proba(frame[FEATURES])
    level_index = {level: index for index, level in enumerate(LEVELS)}
    confidence = probabilities.max(axis=1)
    correct = guessed == actual.to_numpy()
    bins = []
    for lower, upper in [(0.25, 0.50), (0.50, 0.70), (0.70, 0.85), (0.85, 1.01)]:
        selected = (confidence >= lower) & (confidence < upper)
        if selected.any():
            bins.append({"count": int(selected.sum()), "mean_confidence": float(confidence[selected].mean()),
                         "observed_accuracy": float(correct[selected].mean())})
    return {
        "rows": len(frame),
        "macro_f1": f1_score(actual, guessed, labels=LEVELS, average="macro", zero_division=0),
        "per_class_recall": dict(zip(LEVELS, recall_score(actual, guessed, labels=LEVELS, average=None, zero_division=0))),
        "within_one_level_accuracy": float(np.mean([
            abs(level_index[a] - level_index[b]) <= 1 for a, b in zip(actual, guessed)
        ])),
        "confusion_matrix": confusion_matrix(actual, guessed, labels=LEVELS).tolist(),
        "log_loss": log_loss(actual, probabilities, labels=model.classes_),
        "calibration_bins": bins,
    }


def train(output, metrics_path):
    source = DATA / "training_data.csv"
    frame = pd.read_csv(source)
    holdout = pd.read_csv(DATA / "evaluation" / "holdout_incidents.csv")
    if set(frame["group"]) & set(holdout["group"]):
        raise ValueError("Evaluation groups overlap with training data.")
    fit_ids, validation_ids = next(GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
                                   .split(frame, groups=frame["group"]))
    fit, validation = frame.iloc[fit_ids], frame.iloc[validation_ids]
    folds = list(GroupKFold(n_splits=4).split(fit, groups=fit["group"]))
    features = ColumnTransformer(
        [("numeric", "passthrough", NUMERIC),
         ("categorical", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL)]
    )
    model = CalibratedClassifierCV(
        Pipeline([("features", features), ("forest", RandomForestClassifier(
            n_estimators=200, class_weight="balanced", random_state=42, n_jobs=1,
        ))]),
        cv=folds, method="isotonic", n_jobs=1,
    )
    model.fit(fit[FEATURES], fit["threat_level"])
    version = "rf200-isotonic-v1-" + hashlib.sha256(source.read_bytes()).hexdigest()[:12]
    report = {
        "model_version": version, "class_order": LEVELS,
        "fit_rows": len(fit), "fit_groups": fit["group"].nunique(),
        "validation": evaluate(model, validation), "synthetic_holdout": evaluate(model, holdout),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = output.with_suffix(".tmp")
    joblib.dump({"version": version, "model": model}, staging, compress=3)
    staging.replace(output)
    if metrics_path:
        metrics_path.parent.mkdir(parents=True, exist_ok=True)
        metrics_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ARTIFACT)
    parser.add_argument("--metrics", type=Path, default=DATA / "evaluation" / "threat_metrics.json")
    args = parser.parse_args()
    print(json.dumps(train(args.output, args.metrics), indent=2))
