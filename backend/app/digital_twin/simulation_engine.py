"""
Simulation Engine
=================
Executes the continuous virtual fleet simulation loop, driving physics,
updating Digital Twin states, running ML evaluations, and logging telemetry.
Supports Start, Pause, Reset, Speed Scaling (1x, 2x, 5x, 10x), and Scenario Switching.
"""

import time
import threading
import datetime
from typing import Dict, Any
from app.digital_twin.twin_manager import get_twin_manager
from app.db.database import SessionLocal
from app.db.models import TelemetryRecord, MaintenanceAlert

class SimulationEngine:
    def __init__(self):
        self.lock = threading.Lock()
        self.is_running = False
        self.speed_multiplier = 1.0  # 1x, 2x, 5x, 10x
        self.active_scenario = "NORMAL"
        self.elapsed_sim_seconds = 0.0

        self.twin_manager = get_twin_manager()
        self._thread = None
        self._stop_event = threading.Event()

        # Database flush counter
        self._ticks_since_db_flush = 0

    def start(self):
        with self.lock:
            if not self.is_running:
                self.is_running = True
                self._stop_event.clear()
                self._thread = threading.Thread(target=self._run_loop, daemon=True)
                self._thread.start()

    def pause(self):
        with self.lock:
            self.is_running = False
            self._stop_event.set()

    def reset(self):
        with self.lock:
            self.pause()
            self.elapsed_sim_seconds = 0.0
            self.active_scenario = "NORMAL"
            self.twin_manager.reset_fleet()

    def set_speed(self, speed: float):
        with self.lock:
            self.speed_multiplier = max(0.5, min(20.0, float(speed)))

    def set_scenario(self, scenario_name: str):
        with self.lock:
            self.active_scenario = scenario_name
            self.twin_manager.set_fleet_scenario(scenario_name)

    def step_once(self, dt_seconds: float = 1.0):
        """
        Manually advances simulation by dt_seconds.
        """
        with self.lock:
            self.elapsed_sim_seconds += dt_seconds
            self.twin_manager.tick(dt_seconds, self.elapsed_sim_seconds)
            self._check_and_flush_db(force=False)

    def get_status(self) -> Dict[str, Any]:
        with self.lock:
            return {
                "is_running": self.is_running,
                "speed_multiplier": self.speed_multiplier,
                "active_scenario": self.active_scenario,
                "elapsed_sim_seconds": round(self.elapsed_sim_seconds, 1),
                "simulated_time_formatted": self._format_time(self.elapsed_sim_seconds)
            }

    def _format_time(self, seconds: float) -> str:
        mins, secs = divmod(int(seconds), 60)
        hours, mins = divmod(mins, 60)
        return f"{hours:02d}:{mins:02d}:{secs:02d}"

    def _run_loop(self):
        """
        Background loop executing 1 tick per second scaled by speed_multiplier.
        """
        tick_interval = 0.5  # Real-time wall clock tick cadence (500ms)

        while not self._stop_event.is_set():
            start_wall_time = time.time()

            with self.lock:
                dt_sim = tick_interval * self.speed_multiplier
                self.elapsed_sim_seconds += dt_sim
                self.twin_manager.tick(dt_sim, self.elapsed_sim_seconds)
                self._ticks_since_db_flush += 1

                if self._ticks_since_db_flush >= 10:  # Commit every ~5-10 ticks
                    self._check_and_flush_db(force=True)
                    self._ticks_since_db_flush = 0

            elapsed_wall = time.time() - start_wall_time
            sleep_time = max(0.05, tick_interval - elapsed_wall)
            time.sleep(sleep_time)

    def _check_and_flush_db(self, force: bool = False):
        """
        Persists state snapshot to SQLite database asynchronously without blocking UI.
        """
        try:
            db = SessionLocal()
            timestamp_now = datetime.datetime.utcnow()

            for v_id, twin in self.twin_manager.twins.items():
                ml_eval = self.twin_manager.latest_ml_cache.get(v_id)
                if not ml_eval:
                    continue

                rec_info = ml_eval.get("maintenance_recommendation", {})
                risk_level = rec_info.get("risk_level", "Healthy")

                # If vehicle is in Warning or Maintenance Required, create/update alert
                if risk_level != "Healthy":
                    # Check if an unresolved alert exists for this vehicle
                    existing_alert = db.query(MaintenanceAlert).filter(
                        MaintenanceAlert.vehicle_id == v_id,
                        MaintenanceAlert.resolved == False
                    ).first()

                    if not existing_alert:
                        alert = MaintenanceAlert(
                            vehicle_id=v_id,
                            timestamp=timestamp_now,
                            risk_level=risk_level,
                            urgency=rec_info.get("urgency", "Medium"),
                            alert_reason="; ".join(rec_info.get("reasons", [])),
                            recommended_action=rec_info.get("recommended_action", "Schedule check."),
                            confidence=rec_info.get("confidence", 0.9),
                            resolved=False
                        )
                        db.add(alert)

            db.commit()
            db.close()
        except Exception as e:
            # Avoid crashing simulation thread on db flush issues
            pass

# Global singleton SimulationEngine
_simulation_engine_instance = None

def get_simulation_engine() -> SimulationEngine:
    global _simulation_engine_instance
    if _simulation_engine_instance is None:
        _simulation_engine_instance = SimulationEngine()
    return _simulation_engine_instance
