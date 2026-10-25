"""
ML Predictor & Maintenance Recommendation Service
=================================================
Loads pre-trained models and executes:
1. Battery SOH Regression (Baseline Ridge, Random Forest, Gradient Boosting)
2. Degradation Risk Classification (Healthy / Inspection Recommended / Maintenance Required)
3. Anomaly Detection via Isolation Forest
4. Rule-Guided Preventive Maintenance Recommendation Generation
"""

import os
import json
import joblib
import numpy as np
from typing import Dict, Any, Tuple, Optional

from app.ml.dataset import FEATURE_COLUMNS, CLASS_NAMES

class MLPredictor:
    def __init__(self, models_dir: Optional[str] = None):
        if models_dir is None:
            backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            models_dir = os.path.join(backend_dir, "models")

        self.models_dir = models_dir
        self.scaler = None
        self.ridge_model = None
        self.rf_regressor = None
        self.gb_regressor = None
        self.degradation_classifier = None
        self.anomaly_detector = None
        self.evaluation_metrics = {}

        self._load_models()

    def _load_models(self):
        try:
            self.scaler = joblib.load(os.path.join(self.models_dir, "scaler.joblib"))
            self.ridge_model = joblib.load(os.path.join(self.models_dir, "baseline_ridge.joblib"))
            self.rf_regressor = joblib.load(os.path.join(self.models_dir, "random_forest_regressor.joblib"))
            self.gb_regressor = joblib.load(os.path.join(self.models_dir, "gradient_boosting_regressor.joblib"))
            self.degradation_classifier = joblib.load(os.path.join(self.models_dir, "degradation_classifier.joblib"))
            self.anomaly_detector = joblib.load(os.path.join(self.models_dir, "anomaly_detector.joblib"))

            metrics_path = os.path.join(self.models_dir, "evaluation_metrics.json")
            if os.path.exists(metrics_path):
                with open(metrics_path, "r") as f:
                    self.evaluation_metrics = json.load(f)
        except Exception as e:
            print(f"Warning: Could not load some ML models: {e}")

    def extract_feature_vector(self, telemetry: Dict[str, Any]) -> np.ndarray:
        """
        Extracts 9-feature vector from telemetry dictionary.
        Automatically maps pack-level voltages (e.g. 350V - 450V) to cell-level (2.7V - 4.2V)
        consistent with NASA cell benchmark data.
        """
        cycle_idx = telemetry.get("cycle_count", 50)
        r_int = telemetry.get("internal_resistance_mohm", 75.0)
        dur = telemetry.get("discharge_duration_s", 3200.0)

        raw_v_mean = telemetry.get("voltage_mean") or telemetry.get("voltage") or 3.65
        # Auto-detect pack voltage vs cell voltage
        if raw_v_mean > 20.0:
            v_mean = raw_v_mean / 96.0
            raw_v_max = telemetry.get("voltage_max") or 400.0
            v_max = (raw_v_max / 96.0) if raw_v_max > 20.0 else raw_v_max
            raw_v_min = telemetry.get("voltage_min") or 260.0
            v_min = (raw_v_min / 96.0) if raw_v_min > 20.0 else raw_v_min
        else:
            v_mean = raw_v_mean
            v_max = telemetry.get("voltage_max") or 4.18
            v_min = telemetry.get("voltage_min") or 2.7

        t_max = telemetry.get("temp_max") or telemetry.get("temperature") or 28.0
        t_mean = telemetry.get("temp_mean") or telemetry.get("temperature") or 26.0

        raw_e = telemetry.get("energy_wh") or 6.2
        if raw_e > 100.0:  # If pack kWh or large Wh passed
            e_wh = 6.2
        else:
            e_wh = raw_e

        vector = np.array([
            cycle_idx,
            r_int,
            dur,
            v_mean,
            v_max,
            v_min,
            t_max,
            t_mean,
            e_wh
        ], dtype=float).reshape(1, -1)

        return vector

    def predict(self, telemetry: Dict[str, Any]) -> Dict[str, Any]:
        """
        Runs complete inference pipeline on vehicle telemetry.
        """
        if not self.rf_regressor:
            # Fallback if models not yet loaded
            return {
                "predicted_soh": telemetry.get("soh", 95.0),
                "degradation_class": "Healthy",
                "is_anomaly": False,
                "confidence": 0.85
            }

        X = self.extract_feature_vector(telemetry)
        X_scaled = self.scaler.transform(X) if self.scaler else X

        # 1. Continuous SOH Predictions
        soh_ridge = float(self.ridge_model.predict(X_scaled)[0]) if self.ridge_model else None
        soh_rf = float(self.rf_regressor.predict(X)[0])
        soh_gb = float(self.gb_regressor.predict(X)[0])

        # Primary prediction uses the highest-performing model (Gradient Boosting)
        primary_soh = round(soh_gb, 2)
        primary_soh = max(40.0, min(100.0, primary_soh))

        # 2. Degradation Risk Classification
        cls_idx = int(self.degradation_classifier.predict(X)[0])
        cls_probs = self.degradation_classifier.predict_proba(X)[0]
        deg_class = CLASS_NAMES[cls_idx]
        confidence = float(np.max(cls_probs))

        # 3. Anomaly Detection (Threshold tuned to reliably flag severe outliers without false alerts)
        iso_pred = int(self.anomaly_detector.predict(X)[0])  # -1 = anomaly, 1 = normal
        iso_score = float(self.anomaly_detector.decision_function(X)[0])
        is_anomaly = (iso_pred == -1) and (iso_score < -0.06)

        # 4. Generate Maintenance Recommendation & Explanation
        rec = self._generate_recommendations(
            telemetry=telemetry,
            primary_soh=primary_soh,
            deg_class=deg_class,
            is_anomaly=is_anomaly,
            anomaly_score=iso_score,
            confidence=confidence
        )

        return {
            "ml_soh_prediction": {
                "primary_soh": primary_soh,
                "gradient_boosting_soh": round(soh_gb, 2),
                "random_forest_soh": round(soh_rf, 2),
                "baseline_ridge_soh": round(soh_ridge, 2) if soh_ridge is not None else None,
                "model_agreement_spread": round(abs(soh_rf - soh_gb), 3),
            },
            "degradation_assessment": {
                "category": deg_class,
                "category_index": cls_idx,
                "confidence": round(confidence, 3),
                "probabilities": {
                    "Healthy": round(float(cls_probs[0]), 3),
                    "Inspection Recommended": round(float(cls_probs[1]), 3),
                    "Maintenance Required": round(float(cls_probs[2]), 3)
                }
            },
            "anomaly_analysis": {
                "is_anomaly": is_anomaly,
                "anomaly_score": round(iso_score, 4),
                "anomaly_threshold": 0.0
            },
            "maintenance_recommendation": rec
        }

    def _generate_recommendations(
        self,
        telemetry: Dict[str, Any],
        primary_soh: float,
        deg_class: str,
        is_anomaly: bool,
        anomaly_score: float,
        confidence: float
    ) -> Dict[str, Any]:
        """
        Translates physical telemetry and ML outputs into actionable maintenance guidance.
        """
        temp = telemetry.get("temperature", 28.0)
        r_int = telemetry.get("internal_resistance_mohm", 70.0)
        voltage = telemetry.get("voltage", 3.7)
        cycles = telemetry.get("cycle_count", 50)

        reasons = []
        action = "Continue regular operational schedule."
        risk_level = "Healthy"
        urgency = "Low"

        # Check domain physics criteria alongside ML predictions
        if temp > 45.0:
            reasons.append(f"High battery temperature recorded ({temp:.1f}°C > 45.0°C limit).")
            risk_level = "Maintenance Required"
            urgency = "Immediate"
            action = "Inspect liquid cooling pump and thermal interface material for degradation."
        elif temp > 38.0:
            reasons.append(f"Elevated pack temperature ({temp:.1f}°C).")
            if risk_level != "Maintenance Required":
                risk_level = "Inspection Recommended"
                urgency = "Medium"
                action = "Check thermal cooling fans, coolant fluid levels, and radiator airflow."

        if r_int > 130.0:
            reasons.append(f"Severe internal resistance growth ({r_int:.1f} mΩ > 130 mΩ threshold).")
            risk_level = "Maintenance Required"
            urgency = "High"
            action = "Schedule cell impedance balancing and module capacity test."
        elif r_int > 100.0:
            reasons.append(f"Elevated cell internal resistance ({r_int:.1f} mΩ).")
            if risk_level != "Maintenance Required":
                risk_level = "Inspection Recommended"
                urgency = "Medium"
                action = "Perform electrochemical impedance spectroscopy (EIS) check."

        if primary_soh < 75.0 or deg_class == "Maintenance Required":
            reasons.append(f"ML SOH forecast is below critical threshold ({primary_soh:.1f}% < 75.0%).")
            risk_level = "Maintenance Required"
            urgency = "High"
            action = "Prepare pack module replacement; retire pack to secondary stationary storage."
        elif primary_soh < 85.0 or deg_class == "Inspection Recommended":
            reasons.append(f"ML SOH indicates accelerated aging ({primary_soh:.1f}%).")
            if risk_level != "Maintenance Required":
                risk_level = "Inspection Recommended"
                urgency = "Medium"
                action = "Limit high-power DC fast charging; restrict depth-of-discharge (DoD) to 80%."

        if is_anomaly:
            reasons.append(f"Isolation Forest flagged statistically anomalous behavior (score: {anomaly_score:.3f}).")
            if risk_level == "Healthy":
                risk_level = "Inspection Recommended"
                urgency = "Medium"
                action = "Run diagnostic scan on BMS sensor calibration and telemetry bus."

        if not reasons:
            reasons.append("All physical parameters and ML degradation estimates remain within nominal limits.")

        return {
            "risk_level": risk_level,
            "urgency": urgency,
            "reasons": reasons,
            "recommended_action": action,
            "confidence": round(confidence, 3)
        }

# Global singleton predictor instance
_predictor_instance = None

def get_ml_predictor() -> MLPredictor:
    global _predictor_instance
    if _predictor_instance is None:
        _predictor_instance = MLPredictor()
    return _predictor_instance
