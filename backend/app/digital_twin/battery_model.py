"""
Battery Physics Model (Equivalent Circuit Model & Thermal-Degradation Dynamics)
================================================================================
Implements:
1. Open-Circuit Voltage OCV(SOC) based on Li-ion electrochemistry.
2. Thevenin-type Equivalent Circuit Model (ECM) with internal resistance and polarization.
3. Thermal heat transfer: Joule heating (I^2 * R), ambient convection, and active cooling.
4. Degradation kinetics: Arrhenius aging factor, SEI thickening, internal resistance growth.
5. Operational scenarios: Normal, Accelerated Aging, Thermal Runaway Risk, Voltage Sag, Sensor Drift.
"""

import math
import numpy as np
from typing import Dict, Any

class BatteryPhysicsModel:
    def __init__(
        self,
        vehicle_id: str,
        nominal_capacity_kwh: float = 75.0,
        nominal_voltage_v: float = 400.0,
        battery_chemistry: str = "Li-ion NMC",
        cooling_type: str = "Active Liquid Glycol Loop",
        initial_soh: float = 98.0,
        initial_soc: float = 85.0,
        initial_cycle_count: int = 15,
        ambient_temp_c: float = 24.0
    ):
        self.vehicle_id = vehicle_id
        self.nominal_capacity_kwh = nominal_capacity_kwh
        self.nominal_voltage_v = nominal_voltage_v
        self.battery_chemistry = battery_chemistry
        self.cooling_type = cooling_type

        # Pack architecture approximation (96 series cells for 400V system)
        self.num_series_cells = 96
        self.nominal_cell_voltage = self.nominal_voltage_v / self.num_series_cells  # ~4.16V max, 3.7V nom
        # Nominal pack Ah = (kWh * 1000) / nominal_voltage
        self.nominal_capacity_ah = (self.nominal_capacity_kwh * 1000.0) / self.nominal_voltage_v

        # Physical States
        self.soh = float(initial_soh)  # State of Health (%)
        self.soc = float(initial_soc)  # State of Charge (%)
        self.cycle_count = int(initial_cycle_count)
        self.temperature = float(ambient_temp_c)
        self.ambient_temp = float(ambient_temp_c)

        # Baseline internal resistance for the pack (milli-ohms)
        # Typically 40-70 mOhm for a modern 400V 75kWh EV pack
        self.r0_mohm = 48.0
        # Fault / Anomaly Injection Flags
        self.scenario = "NORMAL"
        self.cooling_failure = False
        self.resistance_spike_factor = 1.0
        self.sensor_drift_amp = 0.0

        self.internal_resistance_mohm = self._calculate_resistance()

        # Operational Dynamics
        self.pack_voltage = self._calculate_ocv(self.soc)
        self.pack_current = 0.0  # Amperes (negative = discharge, positive = charge)
        self.speed_kmh = 0.0
        self.polarization_voltage = 0.0

        # Thermal properties
        self.thermal_mass_j_per_c = 450000.0  # Heat capacity of ~400kg battery pack
        self.convective_coeff_w_per_c = 45.0  # Passive heat loss to ambient
        self.cooling_power_w = 4000.0  # Active chiller / cooling loop capacity (4 kW)
        self.cooling_active = False

    def _calculate_resistance(self) -> float:
        """
        Internal resistance grows as SOH degrades:
        R(SOH) = R0 * (1 + 1.6 * ((100 - SOH)/100)^1.2) * spike_factor
        """
        soh_deficit = max(0.0, 100.0 - self.soh) / 100.0
        degradation_growth = 1.0 + 1.8 * (soh_deficit ** 1.25)
        return self.r0_mohm * degradation_growth * self.resistance_spike_factor

    def _calculate_cell_ocv(self, soc_fraction: float) -> float:
        """
        Open-Circuit Voltage curve for Lithium-ion NMC cell (3.0V - 4.2V range).
        Empirical polynomial-logarithmic electrochemical formula.
        """
        soc = max(0.001, min(0.999, soc_fraction))
        # OCV empirical approximation
        ocv = 3.42 + 0.58 * soc + 0.18 * (soc ** 2) - 0.12 * (soc ** 3)
        # Logarithmic tails at very low and very high SOC
        ocv += 0.025 * math.log(soc) - 0.015 * math.log(1.0 - soc)
        return max(2.8, min(4.25, ocv))

    def _calculate_ocv(self, soc_percent: float) -> float:
        cell_ocv = self._calculate_cell_ocv(soc_percent / 100.0)
        return cell_ocv * self.num_series_cells

    def set_scenario(self, scenario: str):
        """
        Configure simulation scenario:
        - NORMAL
        - ACCELERATED_DEGRADATION
        - THERMAL_ANOMALY
        - VOLTAGE_SAG_ANOMALY
        - SENSOR_DRIFT_ANOMALY
        """
        self.scenario = scenario
        if scenario == "THERMAL_ANOMALY":
            self.cooling_failure = True
            self.resistance_spike_factor = 1.15
            self.sensor_drift_amp = 0.0
        elif scenario == "VOLTAGE_SAG_ANOMALY":
            self.cooling_failure = False
            self.resistance_spike_factor = 2.45  # Sudden internal resistance degradation
            self.sensor_drift_amp = 0.0
        elif scenario == "SENSOR_DRIFT_ANOMALY":
            self.cooling_failure = False
            self.resistance_spike_factor = 1.0
            self.sensor_drift_amp = 22.5  # Artificial sensor bias
        elif scenario == "ACCELERATED_DEGRADATION":
            self.cooling_failure = False
            self.resistance_spike_factor = 1.3
            self.sensor_drift_amp = 0.0
        else:
            # NORMAL
            self.cooling_failure = False
            self.resistance_spike_factor = 1.0
            self.sensor_drift_amp = 0.0

        # Immediately recalculate resistance with updated factor
        self.internal_resistance_mohm = self._calculate_resistance()

    def step(self, dt_seconds: float, target_power_kw: float, vehicle_status: str) -> Dict[str, Any]:
        """
        Executes one physics integration step:
        - target_power_kw: negative for driving consumption, positive for charging, 0 for idle/parked.
        - dt_seconds: time step in seconds.
        """
        # 1. Update Internal Resistance
        self.internal_resistance_mohm = self._calculate_resistance()
        r_pack_ohms = self.internal_resistance_mohm / 1000.0

        # 2. Determine Current from Power Demand: P = V * I
        ocv = self._calculate_ocv(self.soc)
        power_watts = target_power_kw * 1000.0

        if power_watts < 0:
            # Discharging: Load consumes power P_load = |power_watts| > 0
            # V_term = OCV - I_load * R => P_load = (OCV - I_load * R) * I_load
            # R * I_load^2 - OCV * I_load + P_load = 0
            p_load = abs(power_watts)
            disc = (ocv ** 2) - 4.0 * r_pack_ohms * p_load
            if disc >= 0:
                i_load = (ocv - math.sqrt(disc)) / (2.0 * r_pack_ohms)
            else:
                i_load = p_load / max(250.0, ocv)
            self.pack_current = -abs(i_load)  # Negative convention for discharge
        elif power_watts > 0:
            # Charging: Charger delivers power into battery
            # V_term = OCV + I_charge * R => P_charge = (OCV + I_charge * R) * I_charge
            # R * I_charge^2 + OCV * I_charge - P_charge = 0
            disc = (ocv ** 2) + 4.0 * r_pack_ohms * power_watts
            i_charge = (math.sqrt(disc) - ocv) / (2.0 * r_pack_ohms)
            self.pack_current = abs(i_charge)  # Positive convention for charge
        else:
            self.pack_current = 0.0

        # Apply speed mapping for visualization
        if target_power_kw < -2.0:
            # Driving
            power_magnitude = abs(target_power_kw)
            self.speed_kmh = min(130.0, 25.0 + (power_magnitude / 40.0) * 80.0)
        elif target_power_kw > 5.0:
            # Charging
            self.speed_kmh = 0.0
        else:
            self.speed_kmh = 0.0

        # 3. Terminal Pack Voltage under Load (Equivalent Circuit Model)
        # V_term = OCV - I * R - V_pol
        tau_pol = 25.0  # Polarization relaxation time constant in seconds
        r_pol_ohms = r_pack_ohms * 0.35
        # dV_pol / dt = (I * R_pol - V_pol) / tau
        d_vpol = ((self.pack_current * r_pol_ohms) - self.polarization_voltage) * (dt_seconds / tau_pol)
        self.polarization_voltage += d_vpol

        self.pack_voltage = ocv - (self.pack_current * r_pack_ohms) - self.polarization_voltage
        # Physical bounds for 96s pack
        self.pack_voltage = max(260.0, min(425.0, self.pack_voltage))

        # 4. Coulomb Counting Integration (SOC update)
        usable_capacity_ah = self.nominal_capacity_ah * (self.soh / 100.0)
        # Current in Amperes * dt in seconds => Ah = (I * dt) / 3600
        # Positive current charges the battery, negative discharges
        delta_ah = (self.pack_current * dt_seconds) / 3600.0
        delta_soc = (delta_ah / max(1.0, usable_capacity_ah)) * 100.0
        self.soc = max(2.0, min(100.0, self.soc + delta_soc))

        # 5. Thermal Heat Balance
        # Joule heating: Q_gen = I^2 * R
        joule_heat_w = (self.pack_current ** 2) * r_pack_ohms
        # Ambient dissipation: Q_loss = h * A * (T - T_amb)
        ambient_loss_w = self.convective_coeff_w_per_c * (self.temperature - self.ambient_temp)

        # Active Cooling Loop Logic
        if not self.cooling_failure and self.temperature > 32.0:
            self.cooling_active = True
            # Proportional chiller activation
            cooling_effort = min(1.0, (self.temperature - 32.0) / 8.0)
            active_cooling_w = self.cooling_power_w * cooling_effort
        else:
            self.cooling_active = False
            active_cooling_w = 0.0

        net_heat_w = joule_heat_w - ambient_loss_w - active_cooling_w
        delta_temp = (net_heat_w * dt_seconds) / self.thermal_mass_j_per_c
        self.temperature = max(-10.0, min(75.0, self.temperature + delta_temp))

        # 6. Degradation Kinetics (SOH & Cycle Count)
        # Cycle throughput counting
        cycle_increment = abs(delta_ah) / (2.0 * usable_capacity_ah)
        # Update fractional cycle accumulation
        if not hasattr(self, "_fractional_cycles"):
            self._fractional_cycles = 0.0
        self._fractional_cycles += cycle_increment
        if self._fractional_cycles >= 1.0:
            self.cycle_count += int(self._fractional_cycles)
            self._fractional_cycles -= int(self._fractional_cycles)

        # Arrhenius thermal acceleration factor for aging:
        # High temps accelerate SEI layer growth and electrolyte decomposition
        t_kelvin = 273.15 + self.temperature
        arrhenius_factor = math.exp((45000.0 / 8.314) * ((1.0 / 298.15) - (1.0 / t_kelvin)))
        # Bounded thermal aging factor
        arrhenius_factor = max(0.5, min(8.0, arrhenius_factor))

        # Base degradation rate per full cycle equivalent
        base_fade_per_cycle = 0.0035  # ~0.35% per 100 cycles under nominal conditions
        if self.scenario == "ACCELERATED_DEGRADATION":
            base_fade_per_cycle *= 3.8

        soh_loss = cycle_increment * base_fade_per_cycle * arrhenius_factor * 100.0
        self.soh = max(35.0, self.soh - soh_loss)

        # Current available energy capacity in kWh
        available_capacity_kwh = self.nominal_capacity_kwh * (self.soh / 100.0) * (self.soc / 100.0)

        # Measured telemetry with optional sensor drift
        measured_current = self.pack_current + self.sensor_drift_amp
        measured_temp = self.temperature + (0.8 if self.cooling_failure else 0.0)

        return {
            "soc": round(self.soc, 2),
            "soh": round(self.soh, 2),
            "voltage": round(self.pack_voltage, 2),
            "current": round(measured_current, 2),
            "raw_physics_current": round(self.pack_current, 2),
            "temperature": round(measured_temp, 2),
            "internal_resistance_mohm": round(self.internal_resistance_mohm, 2),
            "available_capacity_kwh": round(available_capacity_kwh, 2),
            "cycle_count": self.cycle_count,
            "speed_kmh": round(self.speed_kmh, 1),
            "cooling_active": self.cooling_active,
            "scenario": self.scenario
        }
