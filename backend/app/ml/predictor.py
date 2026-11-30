"""
ML Predictor & Maintenance Recommendation Service
=================================================
Loads ALL pre-trained models and executes:
  Regression   : Ridge, KNN, Decision Tree, SVR, Random Forest, Gradient Boosting, MLP Neural Net
  Classification: Random Forest (primary), Logistic Regression, Naive Bayes, SVM
  Unsupervised  : Isolation Forest anomaly detection
  Techniques    : PCA transformation, Ensemble voting

Automatically maps pack-level voltages (350–600V) to cell-level (2.7–4.2V)
consistent with NASA PCoE cell benchmark data.
"""

import os
import json
import joblib
import numpy as np
from typing import Dict, Any, Optional

from app.ml.dataset import FEATURE_COLUMNS, CLASS_NAMES


class MLPredictor:
    def __init__(self, models_dir: Optional[str] = None):
        if models_dir is None:
            backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            models_dir  = os.path.join(backend_dir, "models")

        self.models_dir         = models_dir
        self.evaluation_metrics = {}

        # ── Scaling ──────────────────────────────────────────────────────
        self.scaler = None

        # ── Regression models ────────────────────────────────────────────
        self.ridge_model            = None   # Unit II/III — linear baseline
        self.knn_regressor          = None   # Unit III
        self.decision_tree_reg      = None   # Unit V
        self.svr_regressor          = None   # Unit IV
        self.rf_regressor           = None   # Unit V — ensemble (bagging)
        self.gb_regressor           = None   # Unit V — ensemble (boosting)
        self.mlp_regressor          = None   # Unit III — neural network

        # ── Classification models ─────────────────────────────────────────
        self.degradation_classifier = None   # Unit V  — primary (RF)
        self.logistic_cls           = None   # Unit III
        self.naive_bayes_cls        = None   # Unit IV
        self.svm_cls                = None   # Unit IV

        # ── Unsupervised / other ──────────────────────────────────────────
        self.anomaly_detector       = None   # Unit VI — Isolation Forest
        self.pca_transformer        = None   # Unit V  — dimensionality reduction

        self._load_models()

    # ─────────────────────────── Model loading ────────────────────────────

    def _load_one(self, filename: str):
        """Load a single joblib model; return None silently if missing."""
        path = os.path.join(self.models_dir, filename)
        try:
            return joblib.load(path)
        except Exception:
            return None

    def _load_models(self):
        # Scaling
        self.scaler = self._load_one("scaler.joblib")

        # Regression
        self.ridge_model            = self._load_one("baseline_ridge.joblib")
        self.knn_regressor          = self._load_one("knn_regressor.joblib")
        self.decision_tree_reg      = self._load_one("decision_tree_regressor.joblib")
        self.svr_regressor          = self._load_one("svr_regressor.joblib")
        self.rf_regressor           = self._load_one("random_forest_regressor.joblib")
        self.gb_regressor           = self._load_one("gradient_boosting_regressor.joblib")
        self.mlp_regressor          = self._load_one("mlp_regressor.joblib")

        # Classification
        self.degradation_classifier = self._load_one("degradation_classifier.joblib")
        self.logistic_cls           = self._load_one("logistic_regression_classifier.joblib")
        self.naive_bayes_cls        = self._load_one("naive_bayes_classifier.joblib")
        self.svm_cls                = self._load_one("svm_classifier.joblib")

        # Unsupervised
        self.anomaly_detector       = self._load_one("anomaly_detector.joblib")
        self.pca_transformer        = self._load_one("pca_transformer.joblib")

        # Evaluation metrics
        metrics_path = os.path.join(self.models_dir, "evaluation_metrics.json")
        if os.path.exists(metrics_path):
            with open(metrics_path, "r") as f:
                self.evaluation_metrics = json.load(f)

        loaded = [name for name, attr in [
            ("scaler", self.scaler), ("ridge", self.ridge_model),
            ("knn", self.knn_regressor), ("dt", self.decision_tree_reg),
            ("svr", self.svr_regressor), ("rf", self.rf_regressor),
            ("gbdt", self.gb_regressor), ("mlp", self.mlp_regressor),
            ("rf_cls", self.degradation_classifier), ("lr_cls", self.logistic_cls),
            ("nb_cls", self.naive_bayes_cls), ("svm_cls", self.svm_cls),
            ("iso_forest", self.anomaly_detector), ("pca", self.pca_transformer),
        ] if attr is not None]
        print(f"MLPredictor: loaded {len(loaded)} artifacts → {loaded}")

    # ─────────────────────────── Feature extraction ───────────────────────

    def extract_feature_vector(self, telemetry: Dict[str, Any]) -> np.ndarray:
        """
        Extracts the 9-feature vector from a telemetry dict.
        Auto-converts pack-level voltages (>20V) to cell-level.
        """
        cycle_idx = float(telemetry.get("cycle_count", 50))
        r_int     = float(telemetry.get("internal_resistance_mohm", 75.0))
        dur       = float(telemetry.get("discharge_duration_s", 3200.0))

        raw_v_mean = telemetry.get("voltage_mean") or telemetry.get("voltage") or 3.65
        if raw_v_mean > 20.0:   # pack voltage → cell voltage
            v_mean = raw_v_mean / 96.0
            raw_vmax = telemetry.get("voltage_max") or 400.0
            raw_vmin = telemetry.get("voltage_min") or 260.0
            v_max = (raw_vmax / 96.0) if raw_vmax > 20.0 else raw_vmax
            v_min = (raw_vmin / 96.0) if raw_vmin > 20.0 else raw_vmin
        else:
            v_mean = raw_v_mean
            v_max  = float(telemetry.get("voltage_max") or 4.18)
            v_min  = float(telemetry.get("voltage_min") or 2.7)

        t_max  = float(telemetry.get("temp_max")  or telemetry.get("temperature") or 28.0)
        t_mean = float(telemetry.get("temp_mean") or telemetry.get("temperature") or 26.0)

        raw_e = float(telemetry.get("energy_wh") or 6.2)
        e_wh  = 6.2 if raw_e > 100.0 else raw_e   # guard against pack-level Wh

        return np.array([cycle_idx, r_int, dur,
                         v_mean, v_max, v_min,
                         t_max, t_mean, e_wh], dtype=float).reshape(1, -1)

    # ─────────────────────────── Prediction pipeline ─────────────────────

    def predict(self, telemetry: Dict[str, Any]) -> Dict[str, Any]:
        """
        Runs the full ML inference pipeline on vehicle telemetry.
        Returns SOH predictions from all regression models,
        risk classifications from all classifiers, anomaly score, and PCA coordinates.
        """
        # Fallback if core models not loaded
        if not self.gb_regressor and not self.rf_regressor:
            return self._fallback(telemetry)

        X     = self.extract_feature_vector(telemetry)
        X_sc  = self.scaler.transform(X) if self.scaler else X

        # ── Regression — SOH predictions ─────────────────────────────────
        def _reg(model, use_scaled=True):
            if model is None:
                return None
            try:
                raw = float(model.predict(X_sc if use_scaled else X)[0])
                return round(max(40.0, min(100.0, raw)), 2)
            except Exception:
                return None

        soh_ridge = _reg(self.ridge_model,       use_scaled=True)
        soh_knn   = _reg(self.knn_regressor,     use_scaled=True)
        soh_dt    = _reg(self.decision_tree_reg,  use_scaled=False)
        soh_svr   = _reg(self.svr_regressor,     use_scaled=True)
        soh_rf    = _reg(self.rf_regressor,      use_scaled=False)
        soh_gb    = _reg(self.gb_regressor,      use_scaled=False)
        soh_mlp   = _reg(self.mlp_regressor,     use_scaled=True)

        # Primary prediction — best performing model (Gradient Boosting)
        primary_soh = soh_gb if soh_gb is not None else (soh_rf or 95.0)

        # Ensemble mean across available models
        all_soh_preds = [s for s in [soh_gb, soh_rf, soh_mlp, soh_knn, soh_svr] if s is not None]
        ensemble_mean = round(float(np.mean(all_soh_preds)), 2) if all_soh_preds else primary_soh

        model_spread = (round(abs(soh_rf - soh_gb), 3)
                        if soh_rf is not None and soh_gb is not None else 0.0)

        # ── Classification — Degradation risk ────────────────────────────
        def _cls(model, use_scaled=True):
            if model is None:
                return None, None
            try:
                Xi    = X_sc if use_scaled else X
                label = int(model.predict(Xi)[0])
                probs = model.predict_proba(Xi)[0] if hasattr(model, "predict_proba") else None
                return CLASS_NAMES[label], probs
            except Exception:
                return None, None

        rf_class,  rf_probs  = _cls(self.degradation_classifier, use_scaled=False)
        lr_class,  _         = _cls(self.logistic_cls,            use_scaled=True)
        nb_class,  _         = _cls(self.naive_bayes_cls,         use_scaled=True)
        svm_class, _         = _cls(self.svm_cls,                 use_scaled=True)

        # Primary classification — RF (most reliable)
        deg_class  = rf_class or "Healthy"
        confidence = round(float(np.max(rf_probs)), 3) if rf_probs is not None else 0.9

        # Ensemble vote across all 4 classifiers
        votes = [c for c in [rf_class, lr_class, nb_class, svm_class] if c]
        if votes:
            from collections import Counter
            ensemble_vote = Counter(votes).most_common(1)[0][0]
        else:
            ensemble_vote = deg_class

        probs_dict = {}
        if rf_probs is not None and len(rf_probs) == 3:
            probs_dict = {
                "Healthy":               round(float(rf_probs[0]), 3),
                "Inspection Recommended":round(float(rf_probs[1]), 3),
                "Maintenance Required":  round(float(rf_probs[2]), 3),
            }

        # ── Anomaly detection ─────────────────────────────────────────────
        iso_pred  = -1
        iso_score = -0.1
        if self.anomaly_detector:
            try:
                iso_pred  = int(self.anomaly_detector.predict(X)[0])
                iso_score = float(self.anomaly_detector.decision_function(X)[0])
            except Exception:
                pass
        # -0.080 threshold separates calibrated operational domain from true electrical/thermal faults
        is_anomaly = (iso_pred == -1) and (iso_score < -0.080)

        # ── PCA coordinates (for 2D visualization) ───────────────────────
        pca_coords = None
        if self.pca_transformer:
            try:
                coords     = self.pca_transformer.transform(X_sc)[0]
                pca_coords = {"pc1": round(float(coords[0]), 4),
                              "pc2": round(float(coords[1]), 4)}
            except Exception:
                pass

        # ── Maintenance recommendations ───────────────────────────────────
        rec = self._generate_recommendations(
            telemetry, primary_soh, deg_class, is_anomaly, iso_score, confidence
        )

        return {
            "ml_soh_prediction": {
                "primary_soh":           primary_soh,
                "ensemble_mean_soh":     ensemble_mean,
                "model_agreement_spread":model_spread,
                # Individual model predictions
                "gradient_boosting_soh": soh_gb,
                "random_forest_soh":     soh_rf,
                "mlp_neural_net_soh":    soh_mlp,
                "knn_soh":               soh_knn,
                "svr_soh":               soh_svr,
                "decision_tree_soh":     soh_dt,
                "baseline_ridge_soh":    soh_ridge,
            },
            "degradation_assessment": {
                "category":       deg_class,
                "confidence":     confidence,
                "probabilities":  probs_dict,
                "classifier_votes": {
                    "random_forest":      rf_class,
                    "logistic_regression":lr_class,
                    "naive_bayes":        nb_class,
                    "svm":                svm_class,
                },
                "ensemble_vote":  ensemble_vote,
            },
            "anomaly_analysis": {
                "is_anomaly":      is_anomaly,
                "anomaly_score":   round(iso_score, 4),
                "anomaly_threshold": -0.06,
            },
            "pca_coordinates": pca_coords,
            "maintenance_recommendation": rec,
        }

    # ─────────────────────────── Maintenance logic ────────────────────────

    def _generate_recommendations(
        self, telemetry, primary_soh, deg_class,
        is_anomaly, anomaly_score, confidence
    ) -> Dict[str, Any]:
        temp   = float(telemetry.get("temperature", 28.0))
        r_int  = float(telemetry.get("internal_resistance_mohm", 70.0))
        cycles = float(telemetry.get("cycle_count", 50))

        reasons    = []
        action     = "Continue regular operational schedule."
        risk_level = "Healthy"
        urgency    = "Low"

        if temp > 45.0:
            reasons.append(f"High battery temperature ({temp:.1f}°C > 45.0°C limit).")
            risk_level, urgency = "Maintenance Required", "Immediate"
            action = "Inspect liquid cooling pump and thermal interface material."
        elif temp > 38.0:
            reasons.append(f"Elevated pack temperature ({temp:.1f}°C).")
            risk_level = risk_level if risk_level == "Maintenance Required" else "Inspection Recommended"
            urgency = urgency if urgency == "Immediate" else "Medium"
            action  = "Check coolant fluid levels and radiator airflow."

        if r_int > 130.0:
            reasons.append(f"Severe internal resistance ({r_int:.1f} mΩ > 130 mΩ).")
            risk_level, urgency = "Maintenance Required", "High"
            action = "Schedule cell impedance balancing and module capacity test."
        elif r_int > 100.0:
            reasons.append(f"Elevated internal resistance ({r_int:.1f} mΩ).")
            if risk_level != "Maintenance Required":
                risk_level, urgency = "Inspection Recommended", "Medium"
                action = "Perform electrochemical impedance spectroscopy (EIS) check."

        if primary_soh < 75.0 or deg_class == "Maintenance Required":
            reasons.append(f"ML ensemble SOH forecast below critical threshold ({primary_soh:.1f}% < 75%).")
            risk_level, urgency = "Maintenance Required", "High"
            action = "Prepare pack module replacement; retire to secondary stationary storage."
        elif primary_soh < 85.0 or deg_class == "Inspection Recommended":
            reasons.append(f"ML ensemble indicates accelerated aging ({primary_soh:.1f}% SOH).")
            if risk_level != "Maintenance Required":
                risk_level, urgency = "Inspection Recommended", "Medium"
                action = "Limit DC fast charging; restrict depth-of-discharge (DoD) to 80%."

        if is_anomaly:
            reasons.append(f"Isolation Forest flagged anomalous behaviour (score: {anomaly_score:.3f}).")
            if risk_level == "Healthy":
                risk_level, urgency = "Inspection Recommended", "Medium"
                action = "Run diagnostic scan on BMS sensor calibration and telemetry bus."

        if not reasons:
            reasons.append("All physical parameters and ML degradation estimates within nominal limits.")

        return {
            "risk_level":        risk_level,
            "urgency":           urgency,
            "reasons":           reasons,
            "recommended_action":action,
            "confidence":        round(confidence, 3),
        }

    def _fallback(self, telemetry: Dict[str, Any]) -> Dict[str, Any]:
        soh = float(telemetry.get("soh", 95.0))
        return {
            "ml_soh_prediction":    {"primary_soh": soh, "ensemble_mean_soh": soh,
                                     "gradient_boosting_soh": None, "random_forest_soh": None,
                                     "mlp_neural_net_soh": None, "knn_soh": None,
                                     "svr_soh": None, "decision_tree_soh": None,
                                     "baseline_ridge_soh": None, "model_agreement_spread": 0.0},
            "degradation_assessment": {"category": "Healthy", "confidence": 0.85,
                                       "probabilities": {}, "classifier_votes": {},
                                       "ensemble_vote": "Healthy"},
            "anomaly_analysis":     {"is_anomaly": False, "anomaly_score": 0.0, "anomaly_threshold": -0.06},
            "pca_coordinates":      None,
            "maintenance_recommendation": {
                "risk_level": "Healthy", "urgency": "Low",
                "reasons": ["Models not yet loaded — run train_models.py first."],
                "recommended_action": "Train ML models to enable full predictive maintenance.",
                "confidence": 0.0,
            },
        }


# ── Global singleton ───────────────────────────────────────────────────────────
_predictor_instance = None

def get_ml_predictor() -> MLPredictor:
    global _predictor_instance
    if _predictor_instance is None:
        _predictor_instance = MLPredictor()
    return _predictor_instance
