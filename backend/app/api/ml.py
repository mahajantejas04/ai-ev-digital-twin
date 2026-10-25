"""
Machine Learning Model Benchmark & Inference Endpoints
"""

import os
import json
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any

from app.ml.predictor import get_ml_predictor

router = APIRouter(prefix="/ml", tags=["Machine Learning"])

class TelemetryPredictionRequest(BaseModel):
    cycle_count: int = 50
    internal_resistance_mohm: float = 70.0
    voltage: float = 3.65
    voltage_mean: Optional[float] = None
    voltage_max: Optional[float] = 4.18
    voltage_min: Optional[float] = 2.7
    temperature: float = 28.0
    temp_max: Optional[float] = None
    temp_mean: Optional[float] = None
    discharge_duration_s: Optional[float] = 3200.0
    energy_wh: Optional[float] = 7.0

@router.get("/metrics")
def get_ml_metrics():
    """
    Returns comparative evaluation metrics: Baseline Ridge vs Random Forest vs Gradient Boosting,
    plus classification confusion matrix, test curves, and feature importance.
    """
    predictor = get_ml_predictor()
    metrics_path = os.path.join(predictor.models_dir, "evaluation_metrics.json")
    if os.path.exists(metrics_path):
        with open(metrics_path, "r") as f:
            return json.load(f)
    return predictor.evaluation_metrics

@router.get("/dataset")
def get_dataset_info():
    """
    Returns NASA PCoE battery dataset metadata and splitting methodology.
    """
    backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    meta_path = os.path.join(backend_dir, "data", "dataset_metadata.json")
    if os.path.exists(meta_path):
        with open(meta_path, "r") as f:
            return json.load(f)
    raise HTTPException(status_code=404, detail="Dataset metadata not found.")

@router.post("/predict")
def predict_telemetry(payload: TelemetryPredictionRequest):
    """
    Runs real-time ML inference on arbitrary battery telemetry.
    """
    predictor = get_ml_predictor()
    input_data = payload.model_dump()
    result = predictor.predict(input_data)
    return result
