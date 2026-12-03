from functools import lru_cache
import os
from pathlib import Path

import joblib
import pandas as pd
from dotenv import load_dotenv
from fastapi import HTTPException

from app.config import ENV_FILE
from app.enums import ThreatLevel
from app.ml.features import FEATURES
from app.ml.train import ARTIFACT


@lru_cache(maxsize=2)
def _load(path, modified_at):
    return joblib.load(path)


def model_path() -> Path:
    load_dotenv(ENV_FILE)
    return Path(os.getenv("FLAME_MODEL_PATH") or ARTIFACT)


def predict_threat(features: dict) -> dict:
    path = model_path()
    if not path.is_file():
        raise HTTPException(503, "Train the threat model with python -m app.ml.train before classifying.")
    artifact = _load(path, path.stat().st_mtime_ns)
    model = artifact["model"]
    values = model.predict_proba(pd.DataFrame([features], columns=FEATURES))[0]
    probabilities = {str(level): float(value) for level, value in zip(model.classes_, values)}
    level = max(probabilities, key=probabilities.get)
    confidence = probabilities[level]
    return {
        "suggested_level": level, "confidence": confidence, "probabilities": probabilities,
        "model_version": artifact["version"],
        "review_required": confidence < 0.70 or level in {ThreatLevel.HIGH, ThreatLevel.CRITICAL},
    }
