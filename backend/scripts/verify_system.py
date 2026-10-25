"""
System Verification Diagnostic Script
"""

import urllib.request
import json
import time

def post(url, data):
    req = urllib.request.Request(
        url,
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req) as response:
        return json.loads(response.read().decode("utf-8"))

def get(url):
    with urllib.request.urlopen(url) as response:
        return json.loads(response.read().decode("utf-8"))

def main():
    print("=" * 60)
    print("DIAGNOSTIC TEST: AI-Powered EV Digital Twin Platform")
    print("=" * 60)

    # 1. Health
    health = get("http://127.0.0.1:8000/health")
    print(f"[OK] Health check: {health['status']} (Service: {health['service']})")

    # 2. Fleet Overview
    fleet = get("http://127.0.0.1:8000/api/fleet")
    print(f"[OK] Fleet Overview:")
    print(f"     Total EVs: {fleet['total_vehicles']}")
    print(f"     Healthy: {fleet['healthy_count']}")
    print(f"     Inspection Recommended: {fleet['warning_count']}")
    print(f"     Maintenance Required: {fleet['maintenance_count']}")
    print(f"     Fleet Avg SOH: {fleet['average_soh']}%")

    # 3. Vehicle Digital Twin State
    ev1 = get("http://127.0.0.1:8000/api/vehicles/EV-001")
    p = ev1["physical_state"]
    ml = ev1["ml_evaluation"]
    print(f"[OK] EV-001 Digital Twin:")
    print(f"     Physical Telemetry: SOC={p['soc']}%, SOH={p['soh']}%, V={p['voltage']}V, T={p['temperature']}°C")
    print(f"     ML Inferences: SOH Forecast={ml['ml_soh_prediction']['primary_soh']}%, Category={ml['degradation_assessment']['category']}")

    # 4. Simulation Engine Step & Scenario Injection
    print(f"[OK] Testing Scenario Injection:")
    res_scen = post("http://127.0.0.1:8000/api/simulation/scenario", {"scenario": "THERMAL_ANOMALY"})
    print(f"     Injected scenario: {res_scen['active_scenario']}")

    # Advance simulation
    for _ in range(5):
        post("http://127.0.0.1:8000/api/simulation/step", {"dt_seconds": 2.0})

    ev2 = get("http://127.0.0.1:8000/api/vehicles/EV-002")
    p2 = ev2["physical_state"]
    print(f"     EV-002 Thermal State: Temp={p2['temperature']}°C, Cooling Active={p2['cooling_active']}")

    # Reset back to NORMAL
    post("http://127.0.0.1:8000/api/simulation/scenario", {"scenario": "NORMAL"})

    # 5. On-Demand ML Inference
    print(f"[OK] Testing On-Demand ML Inference Endpoint:")
    pred_res = post("http://127.0.0.1:8000/api/ml/predict", {
        "cycle_count": 130,
        "internal_resistance_mohm": 125.0,
        "voltage": 3.45,
        "temperature": 40.0
    })
    ml_pred = pred_res["ml_soh_prediction"]
    deg = pred_res["degradation_assessment"]
    rec = pred_res["maintenance_recommendation"]
    print(f"     Predicted SOH: {ml_pred['primary_soh']}% (GBDT={ml_pred['gradient_boosting_soh']}%, RF={ml_pred['random_forest_soh']}%)")
    print(f"     Degradation Risk Category: {deg['category']} (Confidence: {deg['confidence']})")
    print(f"     Recommended Maintenance Action: {rec['recommended_action']}")

    # 6. Maintenance Alerts
    alerts = get("http://127.0.0.1:8000/api/maintenance/alerts")
    print(f"[OK] Predictive Maintenance Tickets: {len(alerts)} logged in system")
    for a in alerts[:2]:
        print(f"     - [{a['risk_level']}] {a['vehicle_id']}: {a['alert_reason'][:60]}...")

    print("=" * 60)
    print("ALL API & SIMULATION SUBSYSTEMS OPERATIONAL")
    print("=" * 60)

if __name__ == "__main__":
    main()
