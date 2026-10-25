"""
SQLAlchemy ORM Data Models for Fleet, Telemetry, and Maintenance Alerts
"""

import datetime
from sqlalchemy import (
    Column,
    String,
    Float,
    Integer,
    Boolean,
    DateTime,
    ForeignKey,
    Text
)
from sqlalchemy.orm import relationship
from app.db.database import Base

class Vehicle(Base):
    __tablename__ = "vehicles"

    id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    model_type = Column(String, nullable=False)  # e.g., Sedan, SUV, Commercial Van
    battery_chemistry = Column(String, nullable=False)  # e.g., Li-ion NMC, Li-ion LFP
    nominal_capacity_kwh = Column(Float, nullable=False)
    nominal_voltage_v = Column(Float, nullable=False)
    max_charge_power_kw = Column(Float, nullable=False)
    cooling_type = Column(String, nullable=False)
    commission_date = Column(String, nullable=False)
    current_status = Column(String, default="Parked")
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    telemetry_records = relationship("TelemetryRecord", back_populates="vehicle", cascade="all, delete-orphan")
    alerts = relationship("MaintenanceAlert", back_populates="vehicle", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "model_type": self.model_type,
            "battery_chemistry": self.battery_chemistry,
            "nominal_capacity_kwh": self.nominal_capacity_kwh,
            "nominal_voltage_v": self.nominal_voltage_v,
            "max_charge_power_kw": self.max_charge_power_kw,
            "cooling_type": self.cooling_type,
            "commission_date": self.commission_date,
            "current_status": self.current_status,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }

class TelemetryRecord(Base):
    __tablename__ = "telemetry_records"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    vehicle_id = Column(String, ForeignKey("vehicles.id"), nullable=False, index=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow, index=True)
    simulated_time_s = Column(Float, default=0.0)

    # Physical / Simulated Ground Truth Measurements
    soc = Column(Float, nullable=False)  # State of Charge (%)
    soh = Column(Float, nullable=False)  # Physical State of Health (%)
    voltage = Column(Float, nullable=False)  # Pack Terminal Voltage (V)
    current = Column(Float, nullable=False)  # Pack Current (A, negative=discharge)
    temperature = Column(Float, nullable=False)  # Pack Temp (°C)
    internal_resistance_mohm = Column(Float, nullable=False)  # mOhm
    available_capacity_kwh = Column(Float, nullable=False)  # Usable kWh
    cycle_count = Column(Integer, nullable=False)
    speed_kmh = Column(Float, default=0.0)
    is_simulated = Column(Boolean, default=True)

    # ML Predictions (strictly separated from ground truth measurements)
    ml_predicted_soh = Column(Float, nullable=True)
    ml_degradation_class = Column(String, nullable=True)  # Healthy, Inspection Recommended, Maintenance Required
    is_anomaly = Column(Boolean, default=False)
    anomaly_score = Column(Float, nullable=True)

    vehicle = relationship("Vehicle", back_populates="telemetry_records")

    def to_dict(self):
        return {
            "id": self.id,
            "vehicle_id": self.vehicle_id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "simulated_time_s": self.simulated_time_s,
            "soc": round(self.soc, 2),
            "soh": round(self.soh, 2),
            "voltage": round(self.voltage, 2),
            "current": round(self.current, 2),
            "temperature": round(self.temperature, 2),
            "internal_resistance_mohm": round(self.internal_resistance_mohm, 2),
            "available_capacity_kwh": round(self.available_capacity_kwh, 2),
            "cycle_count": self.cycle_count,
            "speed_kmh": round(self.speed_kmh, 1),
            "is_simulated": self.is_simulated,
            "ml_predicted_soh": round(self.ml_predicted_soh, 2) if self.ml_predicted_soh is not None else None,
            "ml_degradation_class": self.ml_degradation_class,
            "is_anomaly": self.is_anomaly,
            "anomaly_score": round(self.anomaly_score, 4) if self.anomaly_score is not None else None
        }

class MaintenanceAlert(Base):
    __tablename__ = "maintenance_alerts"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    vehicle_id = Column(String, ForeignKey("vehicles.id"), nullable=False, index=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow, index=True)
    risk_level = Column(String, nullable=False)  # Healthy, Inspection Recommended, Maintenance Required
    urgency = Column(String, nullable=False)  # Low, Medium, High, Immediate
    alert_reason = Column(Text, nullable=False)
    recommended_action = Column(Text, nullable=False)
    confidence = Column(Float, default=0.9)
    resolved = Column(Boolean, default=False)

    vehicle = relationship("Vehicle", back_populates="alerts")

    def to_dict(self):
        return {
            "id": self.id,
            "vehicle_id": self.vehicle_id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "risk_level": self.risk_level,
            "urgency": self.urgency,
            "alert_reason": self.alert_reason,
            "recommended_action": self.recommended_action,
            "confidence": round(self.confidence, 3),
            "resolved": self.resolved
        }
