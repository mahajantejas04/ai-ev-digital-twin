"""
Predictive Maintenance Alerts Endpoints
"""

from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.db.database import get_db
from app.db.models import MaintenanceAlert

router = APIRouter(prefix="/maintenance", tags=["Predictive Maintenance"])

@router.get("/alerts")
def get_alerts(
    vehicle_id: Optional[str] = Query(None),
    risk_level: Optional[str] = Query(None),
    resolved: Optional[bool] = Query(None),
    db: Session = Depends(get_db)
):
    """
    Returns maintenance alerts with optional filters.
    """
    query = db.query(MaintenanceAlert)
    if vehicle_id:
        query = query.filter(MaintenanceAlert.vehicle_id == vehicle_id)
    if risk_level:
        query = query.filter(MaintenanceAlert.risk_level == risk_level)
    if resolved is not None:
        query = query.filter(MaintenanceAlert.resolved == resolved)

    alerts = query.order_by(MaintenanceAlert.timestamp.desc()).limit(100).all()
    return [a.to_dict() for a in alerts]

@router.post("/alerts/{alert_id}/resolve")
def resolve_alert(alert_id: int, db: Session = Depends(get_db)):
    """
    Marks an alert as acknowledged / resolved.
    """
    alert = db.query(MaintenanceAlert).filter(MaintenanceAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")

    alert.resolved = True
    db.commit()
    return {"status": "success", "message": f"Alert {alert_id} resolved."}
