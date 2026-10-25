"""
Fleet Management Endpoints
"""

from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.digital_twin.twin_manager import get_twin_manager
from app.digital_twin.simulation_engine import get_simulation_engine

router = APIRouter(prefix="/fleet", tags=["Fleet Management"])

@router.get("")
def get_fleet_overview():
    """
    Returns summary statistics for the entire EV fleet and state of each vehicle.
    """
    twin_manager = get_twin_manager()
    return twin_manager.get_fleet_summary()

@router.post("/reset")
def reset_fleet():
    """
    Resets all vehicles back to default factory baseline state.
    """
    sim_engine = get_simulation_engine()
    sim_engine.reset()
    return {"status": "success", "message": "Fleet Digital Twin states reset to baseline."}
