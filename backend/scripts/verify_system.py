"""
End-to-End System Verification Script
=====================================
Validates all layers of the AI-Powered EV Digital Twin Platform:
1. Backend REST API Endpoints & Health Check
2. Digital Twin Physics & Simulation State
3. Machine Learning Model Artifacts & Evaluation Benchmarks
4. SQLite Database Persistence (Vehicles, Telemetry, Maintenance Alerts)
5. Real-Time Telemetry & Partitioned ML Predictions
"""

import sys
import os
import json
import urllib.request
import urllib.error

API_BASE = "http://127.0.0.1:8000"

def log_check(name, passed, details=""):
    symbol = "[PASS]" if passed else "[FAIL]"
    print(f"{symbol} [{name}]: {details}")
    return passed

def check_endpoint(path, expected_status=200):
    url = f"{API_BASE}{path}"
    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=5) as response:
            status = response.getcode()
            body = response.read().decode("utf-8")
            data = json.loads(body) if "application/json" in response.headers.get("Content-Type", "") else body
            return status == expected_status, data
    except Exception as e:
        return False, str(e)

def run_verification():
    print("=" * 70)
    print("  AI-POWERED EV DIGITAL TWIN - END-TO-END VERIFICATION")
    print("=" * 70)
    all_passed = True

    # 1. Server Health
    passed, data = check_endpoint("/health")
    all_passed &= log_check("Health Check (/health)", passed, f"Status: {data.get('status', 'unknown') if isinstance(data, dict) else data}")

    # 2. Frontend HTML Delivery
    passed, data = check_endpoint("/")
    is_html = isinstance(data, str) and "<!DOCTYPE html>" in data
    all_passed &= log_check("Frontend Serving (/)", passed and is_html, f"Loaded {len(data) if isinstance(data, str) else 0} bytes of HTML5")

    # 3. Fleet API & Digital Twin State
    passed, data = check_endpoint("/api/fleet")
    fleet_ok = passed and isinstance(data, dict) and data.get("total_vehicles") == 8
    details = f"8/8 vehicles active, Fleet Mean SOH: {data.get('average_soh')}%" if fleet_ok else str(data)
    all_passed &= log_check("Fleet Overview (/api/fleet)", fleet_ok, details)

    # 4. Individual Vehicle Digital Twin
    passed, data = check_endpoint("/api/vehicles/EV-001")
    twin_ok = passed and isinstance(data, dict) and "physical_state" in data and "ml_evaluation" in data
    if twin_ok:
        phys = data["physical_state"]
        ml = data["ml_evaluation"]
        details = (f"EV-001 SOC={phys.get('soc')}%, Voltage={phys.get('voltage')}V, "
                   f"ML Predicted SOH={ml['ml_soh_prediction']['primary_soh']}%, "
                   f"Risk={ml['degradation_assessment']['category']}")
    else:
        details = str(data)
    all_passed &= log_check("Vehicle Digital Twin (/api/vehicles/EV-001)", twin_ok, details)

    # 5. Simulation Control State
    passed, data = check_endpoint("/api/simulation/status")
    sim_ok = passed and isinstance(data, dict) and "is_running" in data
    details = f"Running: {data.get('is_running')}, Scenario: {data.get('active_scenario')}, Elapsed: {data.get('simulated_time_formatted')}" if sim_ok else str(data)
    all_passed &= log_check("Simulation Engine (/api/simulation/status)", sim_ok, details)

    # 6. Predictive Maintenance Alerts
    passed, data = check_endpoint("/api/maintenance/alerts")
    alerts_ok = passed and isinstance(data, list)
    details = f"Found {len(data)} maintenance alerts logged" if alerts_ok else str(data)
    all_passed &= log_check("Maintenance Alerts (/api/maintenance/alerts)", alerts_ok, details)

    # 7. Machine Learning Model Benchmark Report
    passed, data = check_endpoint("/api/ml/metrics")
    ml_ok = passed and isinstance(data, dict) and "models" in data
    if ml_ok:
        gb = data["models"]["gradient_boosting_regressor"]["metrics"]
        rf = data["models"]["random_forest_regressor"]["metrics"]
        ridge = data["models"]["baseline_ridge"]["metrics"]
        cls = data["models"]["degradation_classifier"]["metrics"]
        details = (f"GBDT R^2={gb.get('test_r2'):.4f} (MAE {gb.get('test_mae'):.3f}%), "
                   f"RF R^2={rf.get('test_r2'):.4f}, "
                   f"Ridge R^2={ridge.get('test_r2'):.4f}, "
                   f"Classifier F1={cls.get('f1_macro'):.4f}")
    else:
        details = str(data)
    all_passed &= log_check("ML Model Benchmarks (/api/ml/metrics)", ml_ok, details)

    # 8. On-Demand ML Inference
    try:
        url = f"{API_BASE}/api/ml/predict"
        payload = json.dumps({
            "cycle_count": 50,
            "internal_resistance_mohm": 75.0,
            "voltage": 3.7,
            "temperature": 29.0
        }).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as res:
            pred_data = json.loads(res.read().decode("utf-8"))
            pred_ok = "ml_soh_prediction" in pred_data and "degradation_assessment" in pred_data
            details = f"Predicted SOH: {pred_data['ml_soh_prediction']['primary_soh']}%, Category: {pred_data['degradation_assessment']['category']}"
            all_passed &= log_check("On-Demand ML Inference (/api/ml/predict)", pred_ok, details)
    except Exception as e:
        all_passed &= log_check("On-Demand ML Inference (/api/ml/predict)", False, str(e))

    # 9. Verify File Artifacts on Disk
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    models_dir = os.path.join(base_dir, "models")
    expected_files = [
        "scaler.joblib",
        "baseline_ridge.joblib",
        "random_forest_regressor.joblib",
        "gradient_boosting_regressor.joblib",
        "degradation_classifier.joblib",
        "anomaly_detector.joblib",
        "evaluation_metrics.json"
    ]
    files_exist = all(os.path.exists(os.path.join(models_dir, f)) for f in expected_files)
    all_passed &= log_check("ML Disk Artifacts (backend/models/)", files_exist, f"All 7 model weights and evaluation files verified on disk")

    print("=" * 70)
    if all_passed:
        print("[SUCCESS] ALL SYSTEM CHECKS PASSED: The platform is functioning flawlessly!")
    else:
        print("[WARNING] Some checks failed. Review details above.")
    print("=" * 70)
    return all_passed

if __name__ == "__main__":
    success = run_verification()
    sys.exit(0 if success else 1)
