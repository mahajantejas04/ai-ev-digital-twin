"""
Integration tests for FastAPI REST Endpoints
"""

import pytest
from fastapi.testclient import TestClient
from app.main import app

@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client

def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "simulation" in data

def test_get_fleet(client):
    response = client.get("/api/fleet")
    assert response.status_code == 200
    data = response.json()
    assert "total_vehicles" in data
    assert data["total_vehicles"] == 8
    assert "fleet" in data
    assert len(data["fleet"]) == 8

def test_get_vehicle_detail(client):
    response = client.get("/api/vehicles/EV-001")
    assert response.status_code == 200
    data = response.json()
    assert data["vehicle"]["id"] == "EV-001"
    assert "physical_state" in data
    assert "ml_evaluation" in data

def test_update_vehicle_status(client):
    response = client.post("/api/vehicles/EV-001/status", json={"status": "En Route", "target_power_kw": -25.0})
    assert response.status_code == 200
    assert response.json()["new_status"] == "En Route"

def test_simulation_controls(client):
    # Start
    res_start = client.post("/api/simulation/start")
    assert res_start.status_code == 200

    # Status
    res_status = client.get("/api/simulation/status")
    assert res_status.status_code == 200
    assert res_status.json()["is_running"] is True

    # Speed
    res_speed = client.post("/api/simulation/speed", json={"speed": 2.0})
    assert res_speed.status_code == 200
    assert res_speed.json()["speed_multiplier"] == 2.0

    # Scenario
    res_scen = client.post("/api/simulation/scenario", json={"scenario": "ACCELERATED_DEGRADATION"})
    assert res_scen.status_code == 200
    assert res_scen.json()["active_scenario"] == "ACCELERATED_DEGRADATION"

    # Step
    res_step = client.post("/api/simulation/step", json={"dt_seconds": 1.0})
    assert res_step.status_code == 200

    # Pause
    res_pause = client.post("/api/simulation/pause")
    assert res_pause.status_code == 200

def test_maintenance_alerts(client):
    response = client.get("/api/maintenance/alerts")
    assert response.status_code == 200
    alerts = response.json()
    assert isinstance(alerts, list)

def test_ml_metrics_and_predict(client):
    res_metrics = client.get("/api/ml/metrics")
    assert res_metrics.status_code == 200
    metrics = res_metrics.json()
    assert "models" in metrics
    assert "baseline_ridge" in metrics["models"]
    assert "random_forest_regressor" in metrics["models"]
    assert "gradient_boosting_regressor" in metrics["models"]

    # Inference endpoint test
    res_pred = client.post("/api/ml/predict", json={
        "cycle_count": 50,
        "internal_resistance_mohm": 75.0,
        "voltage": 3.7,
        "temperature": 29.0
    })
    assert res_pred.status_code == 200
    pred = res_pred.json()
    assert "ml_soh_prediction" in pred
    assert "degradation_assessment" in pred
    assert "anomaly_analysis" in pred
