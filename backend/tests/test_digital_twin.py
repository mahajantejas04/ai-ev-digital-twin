"""
Unit tests for Digital Twin Manager and Fleet State Synchronization
"""

import pytest
from app.digital_twin.twin_manager import get_twin_manager

@pytest.fixture
def twin_manager():
    tm = get_twin_manager()
    tm.reset_fleet()
    return tm

def test_fleet_initialization(twin_manager):
    summary = twin_manager.get_fleet_summary()
    assert summary["total_vehicles"] == 8
    assert summary["healthy_count"] >= 4
    assert len(summary["fleet"]) == 8

def test_vehicle_state_retrieval(twin_manager):
    v_state = twin_manager.get_vehicle_state("EV-001")
    assert v_state is not None
    assert v_state["vehicle"]["id"] == "EV-001"
    assert "physical_state" in v_state
    assert "soc" in v_state["physical_state"]
    assert "soh" in v_state["physical_state"]

def test_simulation_tick_progression(twin_manager):
    v_before = twin_manager.get_vehicle_state("EV-001")
    twin_manager.set_vehicle_status("EV-001", "En Route", target_power_kw=-30.0)

    # Tick 5 steps
    for i in range(5):
        twin_manager.tick(dt_seconds=2.0, simulated_time_s=float((i + 1) * 2))

    v_after = twin_manager.get_vehicle_state("EV-001")
    assert len(v_after["recent_history"]) >= 5
    # SOC should have decreased due to driving
    assert v_after["physical_state"]["soc"] < v_before["physical_state"]["soc"]

def test_status_update(twin_manager):
    twin_manager.set_vehicle_status("EV-002", "Fast Charging")
    v_state = twin_manager.get_vehicle_state("EV-002")
    assert v_state["vehicle"]["current_status"] == "Fast Charging"
