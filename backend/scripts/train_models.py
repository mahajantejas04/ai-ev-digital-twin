"""
ML Model Training and Benchmark Evaluation Script
=================================================
Trains and compares SOH regression models (Baseline Ridge vs Random Forest vs Gradient Boosting),
trains degradation risk classifier (Healthy vs Inspection Recommended vs Maintenance Required),
and fits unsupervised Isolation Forest anomaly detector.

Enforces zero-data-leakage battery-wise splitting (Train: B0005, B0007; Val: B0006; Test: B0018).
Saves models to backend/models/ and generates evaluation_metrics.json.
"""

import os
import sys
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor, RandomForestClassifier, IsolationForest
from sklearn.metrics import (
    mean_absolute_error,
    root_mean_squared_error,
    r2_score,
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix
)

# Add parent directory to sys.path to import app modules
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.dirname(CURRENT_DIR)
sys.path.insert(0, BACKEND_DIR)

from app.ml.dataset import (
    FEATURE_COLUMNS,
    CLASS_NAMES,
    load_battery_dataset,
    get_battery_splits,
    prepare_xy
)

def train_and_evaluate():
    models_dir = os.path.join(BACKEND_DIR, "models")
    os.makedirs(models_dir, exist_ok=True)

    df = load_battery_dataset()
    splits = get_battery_splits(df)

    train_df = splits["train"]
    val_df = splits["val"]
    test_df = splits["test"]

    print(f"Data split: Train (B0005, B0007)={len(train_df)} cycles, Val (B0006)={len(val_df)} cycles, Test (B0018)={len(test_df)} cycles")

    X_train, y_reg_train, y_cls_train = prepare_xy(train_df)
    X_val, y_reg_val, y_cls_val = prepare_xy(val_df)
    X_test, y_reg_test, y_cls_test = prepare_xy(test_df)

    # 1. Feature Scaler (Fitted strictly on train split)
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_val_scaled = scaler.transform(X_val)
    X_test_scaled = scaler.transform(X_test)

    # ==========================================
    # Model 1: Baseline Linear Ridge Regression
    # ==========================================
    baseline_ridge = Ridge(alpha=1.0)
    baseline_ridge.fit(X_train_scaled, y_reg_train)

    y_pred_ridge_val = baseline_ridge.predict(X_val_scaled)
    y_pred_ridge_test = baseline_ridge.predict(X_test_scaled)

    metrics_ridge = {
        "val_mae": float(mean_absolute_error(y_reg_val, y_pred_ridge_val)),
        "val_rmse": float(root_mean_squared_error(y_reg_val, y_pred_ridge_val)),
        "val_r2": float(r2_score(y_reg_val, y_pred_ridge_val)),
        "test_mae": float(mean_absolute_error(y_reg_test, y_pred_ridge_test)),
        "test_rmse": float(root_mean_squared_error(y_reg_test, y_pred_ridge_test)),
        "test_r2": float(r2_score(y_reg_test, y_pred_ridge_test)),
    }

    # ==========================================
    # Model 2: Random Forest Regressor
    # ==========================================
    rf_reg = RandomForestRegressor(n_estimators=100, max_depth=10, min_samples_split=4, random_state=42)
    rf_reg.fit(X_train, y_reg_train)  # Tree models don't require scaling

    y_pred_rf_val = rf_reg.predict(X_val)
    y_pred_rf_test = rf_reg.predict(X_test)

    metrics_rf = {
        "val_mae": float(mean_absolute_error(y_reg_val, y_pred_rf_val)),
        "val_rmse": float(root_mean_squared_error(y_reg_val, y_pred_rf_val)),
        "val_r2": float(r2_score(y_reg_val, y_pred_rf_val)),
        "test_mae": float(mean_absolute_error(y_reg_test, y_pred_rf_test)),
        "test_rmse": float(root_mean_squared_error(y_reg_test, y_pred_rf_test)),
        "test_r2": float(r2_score(y_reg_test, y_pred_rf_test)),
        "feature_importances": {feat: float(imp) for feat, imp in zip(FEATURE_COLUMNS, rf_reg.feature_importances_)}
    }

    # ==========================================
    # Model 3: Gradient Boosting Regressor
    # ==========================================
    gb_reg = GradientBoostingRegressor(n_estimators=120, learning_rate=0.07, max_depth=4, random_state=42)
    gb_reg.fit(X_train, y_reg_train)

    y_pred_gb_val = gb_reg.predict(X_val)
    y_pred_gb_test = gb_reg.predict(X_test)

    metrics_gb = {
        "val_mae": float(mean_absolute_error(y_reg_val, y_pred_gb_val)),
        "val_rmse": float(root_mean_squared_error(y_reg_val, y_pred_gb_val)),
        "val_r2": float(r2_score(y_reg_val, y_pred_gb_val)),
        "test_mae": float(mean_absolute_error(y_reg_test, y_pred_gb_test)),
        "test_rmse": float(root_mean_squared_error(y_reg_test, y_pred_gb_test)),
        "test_r2": float(r2_score(y_reg_test, y_pred_gb_test)),
        "feature_importances": {feat: float(imp) for feat, imp in zip(FEATURE_COLUMNS, gb_reg.feature_importances_)}
    }

    # ==========================================
    # Model 4: Degradation Classification Model
    # ==========================================
    rf_cls = RandomForestClassifier(n_estimators=100, max_depth=8, min_samples_split=4, random_state=42)
    rf_cls.fit(X_train, y_cls_train)

    y_pred_cls_test = rf_cls.predict(X_test)
    y_prob_cls_test = rf_cls.predict_proba(X_test)

    cm = confusion_matrix(y_cls_test, y_pred_cls_test, labels=[0, 1, 2])

    metrics_cls = {
        "accuracy": float(accuracy_score(y_cls_test, y_pred_cls_test)),
        "precision_macro": float(precision_score(y_cls_test, y_pred_cls_test, average="macro", zero_division=0)),
        "recall_macro": float(recall_score(y_cls_test, y_pred_cls_test, average="macro", zero_division=0)),
        "f1_macro": float(f1_score(y_cls_test, y_pred_cls_test, average="macro", zero_division=0)),
        "precision_weighted": float(precision_score(y_cls_test, y_pred_cls_test, average="weighted", zero_division=0)),
        "recall_weighted": float(recall_score(y_cls_test, y_pred_cls_test, average="weighted", zero_division=0)),
        "f1_weighted": float(f1_score(y_cls_test, y_pred_cls_test, average="weighted", zero_division=0)),
        "confusion_matrix": cm.tolist(),
        "class_names": CLASS_NAMES
    }

    # ==========================================
    # Model 5: Anomaly Detection Model
    # ==========================================
    # Trained on normal operation features (low cycle, normal resistance & temp)
    normal_train = train_df[train_df["soh_percent"] >= 80.0]
    X_normal = normal_train[FEATURE_COLUMNS].values

    iso_forest = IsolationForest(n_estimators=100, contamination=0.05, random_state=42)
    iso_forest.fit(X_normal)

    # Test anomaly scores on test set
    anomaly_preds = iso_forest.predict(X_test)  # -1 for anomaly, 1 for normal
    anomaly_scores = iso_forest.decision_function(X_test)
    anomaly_rate = float(np.mean(anomaly_preds == -1))

    metrics_anomaly = {
        "model_type": "Isolation Forest",
        "contamination_param": 0.05,
        "test_detected_anomaly_rate": round(anomaly_rate, 4),
        "mean_anomaly_score": float(np.mean(anomaly_scores)),
        "min_anomaly_score": float(np.min(anomaly_scores)),
    }

    # ==========================================
    # Test Curves for UI Visualization
    # ==========================================
    # Record test set reference vs predicted points (cycle vs actual SOH vs predicted SOH)
    test_curve_data = []
    for cycle, actual, pred_rf, pred_gb, pred_ridge in zip(
        test_df["cycle_index"].values,
        y_reg_test,
        y_pred_rf_test,
        y_pred_gb_test,
        y_pred_ridge_test
    ):
        test_curve_data.append({
            "cycle": int(cycle),
            "actual_soh": round(float(actual), 2),
            "rf_predicted_soh": round(float(pred_rf), 2),
            "gb_predicted_soh": round(float(pred_gb), 2),
            "ridge_predicted_soh": round(float(pred_ridge), 2)
        })

    # ==========================================
    # Save Model Artifacts
    # ==========================================
    joblib.dump(scaler, os.path.join(models_dir, "scaler.joblib"))
    joblib.dump(baseline_ridge, os.path.join(models_dir, "baseline_ridge.joblib"))
    joblib.dump(rf_reg, os.path.join(models_dir, "random_forest_regressor.joblib"))
    joblib.dump(gb_reg, os.path.join(models_dir, "gradient_boosting_regressor.joblib"))
    joblib.dump(rf_cls, os.path.join(models_dir, "degradation_classifier.joblib"))
    joblib.dump(iso_forest, os.path.join(models_dir, "anomaly_detector.joblib"))

    evaluation_report = {
        "dataset": "NASA PCoE Battery Aging Dataset",
        "train_cells": ["B0005", "B0007"],
        "val_cell": "B0006",
        "test_cell": "B0018",
        "models": {
            "baseline_ridge": {
                "name": "Linear Ridge Regression (Baseline)",
                "type": "Regression",
                "metrics": metrics_ridge
            },
            "random_forest_regressor": {
                "name": "Random Forest Regressor",
                "type": "Regression",
                "metrics": metrics_rf
            },
            "gradient_boosting_regressor": {
                "name": "Gradient Boosting Regressor",
                "type": "Regression",
                "metrics": metrics_gb
            },
            "degradation_classifier": {
                "name": "Random Forest Degradation Risk Classifier",
                "type": "Classification",
                "metrics": metrics_cls
            },
            "anomaly_detector": {
                "name": "Isolation Forest Anomaly Detector",
                "type": "Unsupervised Outlier Detection",
                "metrics": metrics_anomaly
            }
        },
        "feature_columns": FEATURE_COLUMNS,
        "test_curve_sample": test_curve_data[:50]  # First 50 cycles for front-end charts
    }

    eval_path = os.path.join(models_dir, "evaluation_metrics.json")
    with open(eval_path, "w") as f:
        json.dump(evaluation_report, f, indent=2)

    print("\n--- Model Benchmark Summary (Evaluated on Held-out Cell B0018) ---")
    print(f"1. Baseline Ridge Regressor:   MAE={metrics_ridge['test_mae']:.3f}%, RMSE={metrics_ridge['test_rmse']:.3f}%, R2={metrics_ridge['test_r2']:.4f}")
    print(f"2. Random Forest Regressor:    MAE={metrics_rf['test_mae']:.3f}%, RMSE={metrics_rf['test_rmse']:.3f}%, R2={metrics_rf['test_r2']:.4f}")
    print(f"3. Gradient Boosting Regressor: MAE={metrics_gb['test_mae']:.3f}%, RMSE={metrics_gb['test_rmse']:.3f}%, R2={metrics_gb['test_r2']:.4f}")
    print(f"4. Risk Classifier F1-score:   Macro F1={metrics_cls['f1_macro']:.4f}, Accuracy={metrics_cls['accuracy']*100:.1f}%")
    print(f"5. Anomaly Detection Rate:     {anomaly_rate * 100:.1f}% on test aging cell")
    print(f"\nAll models and evaluation report saved successfully to: {models_dir}")

if __name__ == "__main__":
    train_and_evaluate()
