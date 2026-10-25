"""
Unit tests for Machine Learning Models, Inference, and Maintenance Rules
"""

import pytest
from app.ml.predictor import get_ml_predictor

@pytest.fixture
def predictor():
    return get_ml_predictor()

def test_predictor_loaded(predictor):
    assert predictor.rf_regressor is not None
    assert predictor.gb_regressor is not None
    assert predictor.degradation_classifier is not None
    assert predictor.anomaly_detector is not None

def test_healthy_battery_prediction(predictor):
    telemetry = {
        "cycle_count": 20,
        "internal_resistance_mohm": 80.0,
        "voltage": 3.65,
        "voltage_mean": 3.65,
        "temperature": 25.0,
        "temp_max": 27.0,
        "temp_mean": 25.0,
        "discharge_duration_s": 3300.0,
        "energy_wh": 6.3
    }
    result = predictor.predict(telemetry)
    assert "ml_soh_prediction" in result
    assert result["ml_soh_prediction"]["primary_soh"] > 88.0
    assert result["degradation_assessment"]["category"] == "Healthy"
    assert result["maintenance_recommendation"]["risk_level"] == "Healthy"

def test_degraded_battery_prediction(predictor):
    # Simulated aged battery near end-of-life
    telemetry = {
        "cycle_count": 160,
        "internal_resistance_mohm": 145.0,
        "voltage": 3.35,
        "voltage_mean": 3.35,
        "temperature": 39.0,
        "temp_max": 42.0,
        "temp_mean": 39.0,
        "discharge_duration_s": 2200.0,
        "energy_wh": 4.5
    }
    result = predictor.predict(telemetry)
    assert result["ml_soh_prediction"]["primary_soh"] < 80.0
    assert result["degradation_assessment"]["category"] in ["Inspection Recommended", "Maintenance Required"]
    assert result["maintenance_recommendation"]["risk_level"] in ["Inspection Recommended", "Maintenance Required"]

def test_anomaly_detection_flag(predictor):
    # Extremely abnormal condition (very high temperature and high internal resistance)
    telemetry = {
        "cycle_count": 30,
        "internal_resistance_mohm": 190.0,  # Highly anomalous for cycle 30
        "voltage": 3.1,
        "temperature": 52.0,  # Critical thermal condition
        "temp_max": 58.0
    }
    result = predictor.predict(telemetry)
    assert result["anomaly_analysis"]["is_anomaly"] is True
    assert result["maintenance_recommendation"]["risk_level"] == "Maintenance Required"
