"""
Initial Seed Data for EV Fleet and Historical Telemetry
Ensures the platform is immediately populated with realistic vehicle specs and history,
even on fresh ephemeral cloud deployments without persistent disks.
"""

import datetime
from sqlalchemy.orm import Session
from app.db.models import Vehicle, TelemetryRecord, MaintenanceAlert
from app.ml.predictor import get_ml_predictor

INITIAL_FLEET = [
    {
        "id": "EV-001",
        "name": "CyberPulse GT",
        "model_type": "Performance Sedan",
        "battery_chemistry": "Li-ion NMC (Nickel Manganese Cobalt)",
        "nominal_capacity_kwh": 75.0,
        "nominal_voltage_v": 400.0,
        "max_charge_power_kw": 150.0,
        "cooling_type": "Active Liquid Glycol Loop",
        "commission_date": "2024-03-15",
        "current_status": "En Route",
        "initial_soh": 98.5,
        "initial_soc": 82.0,
        "cycle_count": 25,
        "target_power_kw": -22.5
    },
    {
        "id": "EV-002",
        "name": "AeroVanguard 7",
        "model_type": "Long-Range SUV",
        "battery_chemistry": "Li-ion NMC (Nickel Manganese Cobalt)",
        "nominal_capacity_kwh": 88.0,
        "nominal_voltage_v": 400.0,
        "max_charge_power_kw": 180.0,
        "cooling_type": "Active Liquid Glycol Loop",
        "commission_date": "2023-11-20",
        "current_status": "Fast Charging",
        "initial_soh": 94.2,
        "initial_soc": 65.0,
        "cycle_count": 98,
        "target_power_kw": 85.0
    },
    {
        "id": "EV-003",
        "name": "VoltTransit Van",
        "model_type": "Commercial Cargo Van",
        "battery_chemistry": "Li-ion LFP (Lithium Iron Phosphate)",
        "nominal_capacity_kwh": 65.0,
        "nominal_voltage_v": 380.0,
        "max_charge_power_kw": 100.0,
        "cooling_type": "Active Liquid Glycol Loop",
        "commission_date": "2023-06-10",
        "current_status": "En Route",
        "initial_soh": 87.4,
        "initial_soc": 45.0,
        "cycle_count": 240,
        "target_power_kw": -18.0
    },
    {
        "id": "EV-004",
        "name": "Nexus Urban E1",
        "model_type": "Compact Hatchback",
        "battery_chemistry": "Li-ion NMC (Nickel Manganese Cobalt)",
        "nominal_capacity_kwh": 52.0,
        "nominal_voltage_v": 350.0,
        "max_charge_power_kw": 75.0,
        "cooling_type": "Forced Air Cooling",
        "commission_date": "2022-09-01",
        "current_status": "Idle",
        "initial_soh": 81.8,
        "initial_soc": 52.0,
        "cycle_count": 310,
        "target_power_kw": -1.2
    },
    {
        "id": "EV-005",
        "name": "Apex Fleet Cruiser",
        "model_type": "Executive Sedan",
        "battery_chemistry": "Li-ion NMC (Nickel Manganese Cobalt)",
        "nominal_capacity_kwh": 82.0,
        "nominal_voltage_v": 400.0,
        "max_charge_power_kw": 160.0,
        "cooling_type": "Active Liquid Glycol Loop",
        "commission_date": "2024-01-18",
        "current_status": "Parked",
        "initial_soh": 96.1,
        "initial_soc": 90.0,
        "cycle_count": 45,
        "target_power_kw": 0.0
    },
    {
        "id": "EV-006",
        "name": "TerraCargo Hauler",
        "model_type": "Heavy Utility Vehicle",
        "battery_chemistry": "Li-ion LFP (Lithium Iron Phosphate)",
        "nominal_capacity_kwh": 110.0,
        "nominal_voltage_v": 600.0,
        "max_charge_power_kw": 250.0,
        "cooling_type": "Active Dual-Loop Chiller",
        "commission_date": "2022-04-12",
        "current_status": "En Route",
        "initial_soh": 78.5,
        "initial_soc": 38.0,
        "cycle_count": 490,
        "target_power_kw": -42.0
    },
    {
        "id": "EV-007",
        "name": "Hyperion Sprint",
        "model_type": "Performance Coupe",
        "battery_chemistry": "Li-ion NMC (Nickel Manganese Cobalt)",
        "nominal_capacity_kwh": 70.0,
        "nominal_voltage_v": 450.0,
        "max_charge_power_kw": 200.0,
        "cooling_type": "Active Liquid Glycol Loop",
        "commission_date": "2021-10-05",
        "current_status": "Maintenance Required",
        "initial_soh": 73.2,
        "initial_soc": 28.0,
        "cycle_count": 580,
        "target_power_kw": 0.0
    },
    {
        "id": "EV-008",
        "name": "Solstice Shuttle",
        "model_type": "Airport Passenger Shuttle",
        "battery_chemistry": "Li-ion LFP (Lithium Iron Phosphate)",
        "nominal_capacity_kwh": 80.0,
        "nominal_voltage_v": 400.0,
        "max_charge_power_kw": 120.0,
        "cooling_type": "Active Liquid Glycol Loop",
        "commission_date": "2023-08-30",
        "current_status": "Slow Charging",
        "initial_soh": 89.6,
        "initial_soc": 74.0,
        "cycle_count": 180,
        "target_power_kw": 22.0
    }
]

def seed_database_if_empty(db: Session):
    """
    Checks if vehicles table is populated; if not, seeds initial fleet,
    synthetic history, and initial maintenance alerts.
    """
    existing = db.query(Vehicle).first()
    if existing:
        return

    print("Seeding initial fleet and Digital Twin history...")
    predictor = get_ml_predictor()
    now = datetime.datetime.utcnow()

    for spec in INITIAL_FLEET:
        vehicle = Vehicle(
            id=spec["id"],
            name=spec["name"],
            model_type=spec["model_type"],
            battery_chemistry=spec["battery_chemistry"],
            nominal_capacity_kwh=spec["nominal_capacity_kwh"],
            nominal_voltage_v=spec["nominal_voltage_v"],
            max_charge_power_kw=spec["max_charge_power_kw"],
            cooling_type=spec["cooling_type"],
            commission_date=spec["commission_date"],
            current_status=spec["current_status"],
            created_at=now
        )
        db.add(vehicle)

        # Generate realistic historical telemetry points (e.g. 20 points spanning past 2 hours)
        base_soh = spec["initial_soh"]
        base_soc = spec["initial_soc"]
        base_cycles = spec["cycle_count"]

        for i in range(20, 0, -1):
            record_time = now - datetime.timedelta(minutes=i * 6)
            progress = (20 - i) / 20.0

            # Slightly vary historical SOC & temperature
            step_soc = max(10.0, min(100.0, base_soc + (progress * 5.0) - 2.5))
            step_temp = 25.0 + (100.0 - base_soh) * 0.35 + (progress * 2.0)
            step_r_mohm = 48.0 * (1.0 + 1.8 * (((100.0 - base_soh) / 100.0) ** 1.25))

            v_cell = 3.65 + (step_soc / 100.0) * 0.45
            voltage = v_cell * (spec["nominal_voltage_v"] / 3.7)
            current = spec["target_power_kw"] * 1000.0 / voltage

            telemetry_data = {
                "cycle_count": base_cycles,
                "internal_resistance_mohm": step_r_mohm,
                "voltage": voltage,
                "voltage_mean": voltage,
                "temperature": step_temp,
                "temp_max": step_temp + 3.0,
                "temp_mean": step_temp,
                "energy_wh": (voltage * 2.0),
                "soh": base_soh
            }

            ml_eval = predictor.predict(telemetry_data)

            record = TelemetryRecord(
                vehicle_id=spec["id"],
                timestamp=record_time,
                simulated_time_s=float((20 - i) * 360),
                soc=step_soc,
                soh=base_soh,
                voltage=voltage,
                current=current,
                temperature=step_temp,
                internal_resistance_mohm=step_r_mohm,
                available_capacity_kwh=spec["nominal_capacity_kwh"] * (base_soh / 100.0) * (step_soc / 100.0),
                cycle_count=base_cycles,
                speed_kmh=45.0 if spec["current_status"] == "En Route" else 0.0,
                is_simulated=True,
                ml_predicted_soh=ml_eval["ml_soh_prediction"]["primary_soh"],
                ml_degradation_class=ml_eval["degradation_assessment"]["category"],
                is_anomaly=ml_eval["anomaly_analysis"]["is_anomaly"],
                anomaly_score=ml_eval["anomaly_analysis"]["anomaly_score"]
            )
            db.add(record)

            # Generate initial alert for degraded vehicles (e.g. EV-006, EV-007)
            if i == 1:
                rec_info = ml_eval["maintenance_recommendation"]
                if rec_info["risk_level"] != "Healthy":
                    alert = MaintenanceAlert(
                        vehicle_id=spec["id"],
                        timestamp=record_time,
                        risk_level=rec_info["risk_level"],
                        urgency=rec_info["urgency"],
                        alert_reason="; ".join(rec_info["reasons"]),
                        recommended_action=rec_info["recommended_action"],
                        confidence=rec_info["confidence"],
                        resolved=False
                    )
                    db.add(alert)

    db.commit()
    print("Database seeding completed successfully.")
