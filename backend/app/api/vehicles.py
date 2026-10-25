"""
Individual Vehicle Digital Twin Endpoints
"""

from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel
from typing import Optional
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Vehicle, TelemetryRecord
from app.digital_twin.twin_manager import get_twin_manager

router = APIRouter(prefix="/vehicles", tags=["Vehicle Digital Twin"])

class StatusUpdateRequest(BaseModel):
    status: str
    target_power_kw: Optional[float] = None

@router.get("/{vehicle_id}")
def get_vehicle_details(vehicle_id: str):
    """
    Returns full Digital Twin telemetry, specifications, and ML evaluation for a vehicle.
    """
    twin_manager = get_twin_manager()
    data = twin_manager.get_vehicle_state(vehicle_id)
    if not data:
        raise HTTPException(status_code=404, detail=f"Vehicle {vehicle_id} not found in fleet.")
    return data

@router.post("/{vehicle_id}/status")
def update_vehicle_status(vehicle_id: str, payload: StatusUpdateRequest):
    """
    Updates operational status of an individual EV (e.g. Parked, En Route, Fast Charging).
    """
    twin_manager = get_twin_manager()
    valid_statuses = ["Parked", "En Route", "Fast Charging", "Slow Charging", "Idle", "Maintenance Required"]
    if payload.status not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Invalid status. Must be one of {valid_statuses}")

    twin_manager.set_vehicle_status(vehicle_id, payload.status, payload.target_power_kw)
    return {"status": "success", "vehicle_id": vehicle_id, "new_status": payload.status}

@router.get("/{vehicle_id}/history")
def get_vehicle_telemetry_history(
    vehicle_id: str,
    limit: int = Query(50, ge=5, le=500),
    db: Session = Depends(get_db)
):
    """
    Returns historical telemetry records stored in SQLite database.
    """
    records = db.query(TelemetryRecord).filter(
        TelemetryRecord.vehicle_id == vehicle_id
    ).order_by(TelemetryRecord.timestamp.desc()).limit(limit).all()

    # Return in chronological order
    return [r.to_dict() for r in reversed(records)]
