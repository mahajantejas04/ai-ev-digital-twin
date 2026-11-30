"""
Digital Twin State Manager
==========================
Maintains in-memory thread-safe state containers for every EV in the fleet.
Separates real-time physical simulation telemetry from ML inferences.
"""

import collections
import datetime
import threading
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from app.db.database import SessionLocal
from app.db.models import Vehicle, TelemetryRecord, MaintenanceAlert
from app.db.seed_data import INITIAL_FLEET
from app.digital_twin.battery_model import BatteryPhysicsModel
from app.ml.predictor import get_ml_predictor

class DigitalTwinManager:
    def __init__(self):
        self.lock = threading.RLock()
        self.twins: Dict[str, BatteryPhysicsModel] = {}
        self.specs: Dict[str, Dict[str, Any]] = {}
        self.statuses: Dict[str, str] = {}
        self.target_powers: Dict[str, float] = {}

        # In-memory circular telemetry history buffer (last 80 points per vehicle)
        self.history_buffer: Dict[str, collections.deque] = collections.defaultdict(lambda: collections.deque(maxlen=80))

        # Recent ML evaluations cache
        self.latest_ml_cache: Dict[str, Dict[str, Any]] = {}

        self.predictor = get_ml_predictor()
        self._initialize_twins()

    def _initialize_twins(self):
        with self.lock:
            for spec in INITIAL_FLEET:
                v_id = spec["id"]
                self.specs[v_id] = spec
                self.statuses[v_id] = spec["current_status"]
                self.target_powers[v_id] = spec["target_power_kw"]

                model = BatteryPhysicsModel(
                    vehicle_id=v_id,
                    nominal_capacity_kwh=spec["nominal_capacity_kwh"],
                    nominal_voltage_v=spec["nominal_voltage_v"],
                    battery_chemistry=spec["battery_chemistry"],
                    cooling_type=spec["cooling_type"],
                    initial_soh=spec["initial_soh"],
                    initial_soc=spec["initial_soc"],
                    initial_cycle_count=spec["cycle_count"],
                    ambient_temp_c=24.0
                )
                self.twins[v_id] = model
                self.latest_ml_cache[v_id] = self._evaluate_ml_for_twin(v_id, model)

    def _evaluate_ml_for_twin(self, v_id: str, twin: BatteryPhysicsModel) -> Dict[str, Any]:
        telemetry_for_ml = {
            "cycle_count": twin.cycle_count,
            "internal_resistance_mohm": twin.internal_resistance_mohm,
            "voltage": twin.pack_voltage,
            "voltage_mean": twin.pack_voltage,
            "voltage_max": twin.nominal_cell_voltage * twin.num_series_cells * 1.02,
            "voltage_min": 2.7 * twin.num_series_cells,
            "temperature": twin.temperature,
            "temp_max": twin.temperature + (3.0 if twin.cooling_active else 0.5),
            "temp_mean": twin.temperature,
            "energy_wh": (twin.pack_voltage * 2.0),
            "soh": twin.soh
        }
        return self.predictor.predict(telemetry_for_ml)


    def reset_fleet(self):
        """
        Resets all vehicle digital twins back to their initial baseline states.
        """
        with self.lock:
            self.twins.clear()
            self.history_buffer.clear()
            self.latest_ml_cache.clear()
            self._initialize_twins()

    def set_vehicle_status(self, vehicle_id: str, status: str, target_power_kw: Optional[float] = None):
        with self.lock:
            if vehicle_id in self.statuses:
                self.statuses[vehicle_id] = status
                if target_power_kw is not None:
                    self.target_powers[vehicle_id] = target_power_kw
                else:
                    # Default powers by status
                    if status == "Parked" or status == "Idle":
                        self.target_powers[vehicle_id] = 0.0
                    elif status == "En Route":
                        self.target_powers[vehicle_id] = -25.0
                    elif status == "Fast Charging":
                        self.target_powers[vehicle_id] = 120.0
                    elif status == "Slow Charging":
                        self.target_powers[vehicle_id] = 22.0
                    elif status == "Maintenance Required":
                        self.target_powers[vehicle_id] = 0.0

    def set_fleet_scenario(self, scenario: str):
        """
        Applies scenario across all or target vehicles:
        - NORMAL: resets all to normal
        - ACCELERATED_DEGRADATION: sets all to accelerated aging
        - THERMAL_ANOMALY: injects cooling failure into EV-002 and EV-007
        - VOLTAGE_SAG_ANOMALY: injects resistance spike into EV-004 and EV-006
        - SENSOR_DRIFT_ANOMALY: injects sensor drift into EV-003
        """
        with self.lock:
            for v_id, twin in self.twins.items():
                if scenario == "THERMAL_ANOMALY":
                    if v_id in ["EV-002", "EV-007"]:
                        twin.set_scenario("THERMAL_ANOMALY")
                    else:
                        twin.set_scenario("NORMAL")
                elif scenario == "VOLTAGE_SAG_ANOMALY":
                    if v_id in ["EV-004", "EV-006"]:
                        twin.set_scenario("VOLTAGE_SAG_ANOMALY")
                    else:
                        twin.set_scenario("NORMAL")
                elif scenario == "SENSOR_DRIFT_ANOMALY":
                    if v_id in ["EV-003", "EV-008"]:
                        twin.set_scenario("SENSOR_DRIFT_ANOMALY")
                    else:
                        twin.set_scenario("NORMAL")
                else:
                    twin.set_scenario(scenario)

    def tick(self, dt_seconds: float, simulated_time_s: float):
        """
        Steps each twin by dt_seconds, queries ML predictions, and buffers history.
        """
        with self.lock:
            timestamp_now = datetime.datetime.utcnow()

            for v_id, twin in self.twins.items():
                power = self.target_powers.get(v_id, 0.0)
                status = self.statuses.get(v_id, "Parked")

                # Step physical state
                physics_telemetry = twin.step(dt_seconds, power, status)

                # ML Inference pipeline
                telemetry_for_ml = {
                    "cycle_count": physics_telemetry["cycle_count"],
                    "internal_resistance_mohm": physics_telemetry["internal_resistance_mohm"],
                    "voltage": physics_telemetry["voltage"],
                    "voltage_mean": physics_telemetry["voltage"],
                    "voltage_max": twin.nominal_cell_voltage * twin.num_series_cells * 1.02,
                    "voltage_min": 2.7 * twin.num_series_cells,
                    "temperature": physics_telemetry["temperature"],
                    "temp_max": physics_telemetry["temperature"] + (3.0 if physics_telemetry["cooling_active"] else 0.5),
                    "temp_mean": physics_telemetry["temperature"],
                    "energy_wh": (physics_telemetry["voltage"] * 2.0),
                    "soh": physics_telemetry["soh"]
                }

                ml_eval = self.predictor.predict(telemetry_for_ml)
                self.latest_ml_cache[v_id] = ml_eval

                # Combined record entry
                entry = {
                    "vehicle_id": v_id,
                    "timestamp": timestamp_now.isoformat(),
                    "simulated_time_s": simulated_time_s,
                    # Physical ground truth
                    "soc": physics_telemetry["soc"],
                    "soh": physics_telemetry["soh"],
                    "voltage": physics_telemetry["voltage"],
                    "current": physics_telemetry["current"],
                    "temperature": physics_telemetry["temperature"],
                    "internal_resistance_mohm": physics_telemetry["internal_resistance_mohm"],
                    "available_capacity_kwh": physics_telemetry["available_capacity_kwh"],
                    "cycle_count": physics_telemetry["cycle_count"],
                    "speed_kmh": physics_telemetry["speed_kmh"],
                    "cooling_active": physics_telemetry["cooling_active"],
                    "scenario": physics_telemetry["scenario"],
                    # ML predictions (clearly partitioned)
                    "ml_predicted_soh": ml_eval["ml_soh_prediction"]["primary_soh"],
                    "ml_degradation_class": ml_eval["degradation_assessment"]["category"],
                    "ml_confidence": ml_eval["degradation_assessment"]["confidence"],
                    "is_anomaly": ml_eval["anomaly_analysis"]["is_anomaly"],
                    "anomaly_score": ml_eval["anomaly_analysis"]["anomaly_score"],
                    "recommendation": ml_eval["maintenance_recommendation"]
                }

                self.history_buffer[v_id].append(entry)

    def get_vehicle_state(self, vehicle_id: str) -> Optional[Dict[str, Any]]:
        with self.lock:
            if vehicle_id not in self.twins:
                return None

            twin = self.twins[vehicle_id]
            spec = self.specs[vehicle_id]
            status = self.statuses[vehicle_id]
            history = list(self.history_buffer[vehicle_id])
            ml_eval = self.latest_ml_cache.get(vehicle_id)
            if not ml_eval:
                ml_eval = self._evaluate_ml_for_twin(vehicle_id, twin)
                self.latest_ml_cache[vehicle_id] = ml_eval

            latest_telemetry = history[-1] if history else {
                "soc": twin.soc,
                "soh": twin.soh,
                "voltage": twin.pack_voltage,
                "current": twin.pack_current,
                "temperature": twin.temperature,
                "internal_resistance_mohm": twin.internal_resistance_mohm,
                "available_capacity_kwh": twin.nominal_capacity_kwh * (twin.soh / 100.0) * (twin.soc / 100.0),
                "cycle_count": twin.cycle_count,
                "speed_kmh": twin.speed_kmh,
                "cooling_active": twin.cooling_active,
                "scenario": twin.scenario
            }

            return {
                "vehicle": {
                    "id": spec["id"],
                    "name": spec["name"],
                    "model_type": spec["model_type"],
                    "battery_chemistry": spec["battery_chemistry"],
                    "nominal_capacity_kwh": spec["nominal_capacity_kwh"],
                    "nominal_voltage_v": spec["nominal_voltage_v"],
                    "max_charge_power_kw": spec["max_charge_power_kw"],
                    "cooling_type": spec["cooling_type"],
                    "commission_date": spec["commission_date"],
                    "current_status": status,
                    "target_power_kw": self.target_powers.get(vehicle_id, 0.0)
                },
                "physical_state": latest_telemetry,
                "ml_evaluation": ml_eval,
                "recent_history": history[-30:] if history else []
            }

    def get_fleet_summary(self) -> Dict[str, Any]:
        with self.lock:
            fleet_list = []
            healthy_count = 0
            warning_count = 0
            maintenance_count = 0
            total_soh = 0.0

            for v_id in sorted(self.twins.keys()):
                twin = self.twins[v_id]
                spec = self.specs[v_id]
                status = self.statuses[v_id]
                ml_eval = self.latest_ml_cache.get(v_id)

                deg_class = ml_eval["degradation_assessment"]["category"] if ml_eval else "Healthy"
                is_anomaly = ml_eval["anomaly_analysis"]["is_anomaly"] if ml_eval else False
                pred_soh = ml_eval["ml_soh_prediction"]["primary_soh"] if ml_eval else twin.soh

                if deg_class == "Maintenance Required" or twin.soh < 75.0 or twin.temperature > 48.0:
                    category = "Maintenance Required"
                    maintenance_count += 1
                elif deg_class == "Inspection Recommended" or is_anomaly or twin.soh < 85.0 or twin.temperature > 38.0:
                    category = "Inspection Recommended"
                    warning_count += 1
                else:
                    category = "Healthy"
                    healthy_count += 1

                total_soh += twin.soh

                fleet_list.append({
                    "id": v_id,
                    "name": spec["name"],
                    "model_type": spec["model_type"],
                    "battery_chemistry": spec["battery_chemistry"],
                    "nominal_capacity_kwh": spec["nominal_capacity_kwh"],
                    "soc": round(twin.soc, 2),
                    "soh": round(twin.soh, 2),
                    "predicted_soh": round(pred_soh, 2),
                    "voltage": round(twin.pack_voltage, 2),
                    "current": round(twin.pack_current, 2),
                    "temperature": round(twin.temperature, 2),
                    "internal_resistance_mohm": round(twin.internal_resistance_mohm, 2),
                    "cycle_count": twin.cycle_count,
                    "speed_kmh": round(twin.speed_kmh, 1),
                    "status": status,
                    "health_category": category,
                    "is_anomaly": is_anomaly,
                    "scenario": twin.scenario
                })

            avg_soh = round(total_soh / max(1, len(self.twins)), 2)

            return {
                "total_vehicles": len(self.twins),
                "healthy_count": healthy_count,
                "warning_count": warning_count,
                "maintenance_count": maintenance_count,
                "average_soh": avg_soh,
                "fleet": fleet_list
            }

# Global singleton DigitalTwinManager
_twin_manager_instance = None

def get_twin_manager() -> DigitalTwinManager:
    global _twin_manager_instance
    if _twin_manager_instance is None:
        _twin_manager_instance = DigitalTwinManager()
    return _twin_manager_instance
