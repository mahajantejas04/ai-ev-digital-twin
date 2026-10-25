"""
Unit tests for Battery Equivalent Circuit Model & Physics Simulation
"""

import pytest
from app.digital_twin.battery_model import BatteryPhysicsModel

def test_initial_battery_state():
    model = BatteryPhysicsModel(
        vehicle_id="TEST-001",
        nominal_capacity_kwh=75.0,
        nominal_voltage_v=400.0,
        initial_soh=98.0,
        initial_soc=80.0
    )
    assert model.vehicle_id == "TEST-001"
    assert model.soh == 98.0
    assert model.soc == 80.0
    assert model.pack_voltage > 350.0 and model.pack_voltage < 420.0
    assert model.internal_resistance_mohm > 40.0

def test_discharge_step():
    model = BatteryPhysicsModel(
        vehicle_id="TEST-002",
        initial_soh=95.0,
        initial_soc=80.0
    )
    initial_soc = model.soc
    # Discharge at 30 kW for 10 seconds
    res = model.step(dt_seconds=10.0, target_power_kw=-30.0, vehicle_status="En Route")
    assert res["soc"] < initial_soc
    assert res["current"] < 0.0  # Discharge current
    assert res["speed_kmh"] > 0.0
    assert res["voltage"] < 420.0

def test_charge_step():
    model = BatteryPhysicsModel(
        vehicle_id="TEST-003",
        initial_soh=92.0,
        initial_soc=40.0
    )
    initial_soc = model.soc
    # Charge at 50 kW for 10 seconds
    res = model.step(dt_seconds=10.0, target_power_kw=50.0, vehicle_status="Fast Charging")
    assert res["soc"] > initial_soc
    assert res["current"] > 0.0  # Charge current
    assert res["speed_kmh"] == 0.0

def test_thermal_dynamics_and_cooling():
    model = BatteryPhysicsModel(
        vehicle_id="TEST-004",
        initial_soh=90.0,
        ambient_temp_c=25.0
    )
    # Heavy continuous discharge to trigger cooling
    for _ in range(50):
        res = model.step(dt_seconds=10.0, target_power_kw=-60.0, vehicle_status="En Route")

    assert res["temperature"] > 25.0
    # Active cooling should activate above 32°C
    if res["temperature"] > 32.0:
        assert res["cooling_active"] is True

def test_thermal_anomaly_scenario():
    model = BatteryPhysicsModel(vehicle_id="TEST-005")
    model.set_scenario("THERMAL_ANOMALY")
    assert model.cooling_failure is True

    # Under cooling failure, temperature should rise faster without active cooling
    for _ in range(30):
        res = model.step(dt_seconds=10.0, target_power_kw=-50.0, vehicle_status="En Route")
    assert res["cooling_active"] is False

def test_voltage_sag_scenario():
    model = BatteryPhysicsModel(vehicle_id="TEST-006")
    model.set_scenario("VOLTAGE_SAG_ANOMALY")
    assert model.resistance_spike_factor > 2.0
    assert model.internal_resistance_mohm > 100.0
