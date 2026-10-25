"""
Simulation Control Endpoints
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.digital_twin.simulation_engine import get_simulation_engine

router = APIRouter(prefix="/simulation", tags=["Simulation Engine"])

class SpeedRequest(BaseModel):
    speed: float

class ScenarioRequest(BaseModel):
    scenario: str

class StepRequest(BaseModel):
    dt_seconds: Optional[float] = 1.0

@router.get("/status")
def get_simulation_status():
    """
    Returns current simulation state (running, speed, active scenario, elapsed time).
    """
    engine = get_simulation_engine()
    return engine.get_status()

@router.post("/start")
def start_simulation():
    """
    Starts virtual fleet simulation loop.
    """
    engine = get_simulation_engine()
    engine.start()
    return {"status": "success", "message": "Simulation started."}

@router.post("/pause")
def pause_simulation():
    """
    Pauses virtual fleet simulation loop.
    """
    engine = get_simulation_engine()
    engine.pause()
    return {"status": "success", "message": "Simulation paused."}

@router.post("/reset")
def reset_simulation():
    """
    Resets simulation elapsed time and fleet states to baseline.
    """
    engine = get_simulation_engine()
    engine.reset()
    return {"status": "success", "message": "Simulation reset to baseline."}

@router.post("/speed")
def set_simulation_speed(payload: SpeedRequest):
    """
    Sets simulation speed multiplier (e.g. 1.0, 2.0, 5.0, 10.0).
    """
    engine = get_simulation_engine()
    engine.set_speed(payload.speed)
    return {"status": "success", "speed_multiplier": engine.speed_multiplier}

@router.post("/scenario")
def set_simulation_scenario(payload: ScenarioRequest):
    """
    Applies test scenario:
    - NORMAL
    - ACCELERATED_DEGRADATION
    - THERMAL_ANOMALY
    - VOLTAGE_SAG_ANOMALY
    - SENSOR_DRIFT_ANOMALY
    """
    valid_scenarios = [
        "NORMAL",
        "ACCELERATED_DEGRADATION",
        "THERMAL_ANOMALY",
        "VOLTAGE_SAG_ANOMALY",
        "SENSOR_DRIFT_ANOMALY"
    ]
    if payload.scenario not in valid_scenarios:
        raise HTTPException(status_code=400, detail=f"Invalid scenario. Must be one of {valid_scenarios}")

    engine = get_simulation_engine()
    engine.set_scenario(payload.scenario)
    return {"status": "success", "active_scenario": payload.scenario}

@router.post("/step")
def step_simulation(payload: StepRequest):
    """
    Manually advances simulation by dt_seconds.
    """
    engine = get_simulation_engine()
    engine.step_once(payload.dt_seconds or 1.0)
    return {"status": "success", "elapsed_sim_seconds": engine.elapsed_sim_seconds}
