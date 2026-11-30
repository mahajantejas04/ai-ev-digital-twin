"""
Dataset loading and feature pipeline for Battery Prognostics.
Strict battery-wise splitting ensures zero data leakage across cycles.
"""

import os
import pandas as pd
import numpy as np
from typing import Tuple, Dict, Any, List

FEATURE_COLUMNS = [
    "cycle_index",
    "internal_resistance_mohm",
    "discharge_duration_s",
    "voltage_mean",
    "voltage_max",
    "voltage_min",
    "temp_max",
    "temp_mean",
    "energy_wh"
]

TARGET_REGRESSION = "soh_percent"
TARGET_CLASSIFICATION = "degradation_label"

CLASS_NAMES = ["Healthy", "Inspection Recommended", "Maintenance Required"]

def get_data_filepath() -> str:
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base_dir, "data", "nasa_battery_cycles.csv")

def load_battery_dataset(csv_path: str = None) -> pd.DataFrame:
    if csv_path is None:
        csv_path = get_data_filepath()
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"Battery dataset not found at {csv_path}. Run prepare_data.py first.")
    df = pd.read_csv(csv_path)
    return df

def get_battery_splits(df: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """
    Split data by battery cell ID to avoid leakage across cycles:
    Supports both CALCE cells (CS2 series) and NASA cells:
    - CALCE: Train: CS2_35, CS2_37 | Val: CS2_36 | Test: CS2_38
    - NASA: Train: B0005, B0007, B0025, B0027, B0029 | Val: B0006, B0026 | Test: B0018, B0028, B0030
    """
    unique_cells = df["battery_id"].unique().tolist()
    if any(c.startswith("CS2") for c in unique_cells):
        train_df = df[df["battery_id"].isin(["CS2_35", "CS2_37"])].copy()
        val_df = df[df["battery_id"].isin(["CS2_36"])].copy()
        test_df = df[df["battery_id"].isin(["CS2_38"])].copy()
    else:
        train_df = df[df["battery_id"].isin(["B0005", "B0007", "B0025", "B0027", "B0029"])].copy()
        val_df = df[df["battery_id"].isin(["B0006", "B0026"])].copy()
        test_df = df[df["battery_id"].isin(["B0018", "B0028", "B0030"])].copy()

    return {
        "train": train_df,
        "val": val_df,
        "test": test_df
    }

def prepare_xy(
    df: pd.DataFrame
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Returns X (features), y_reg (SOH percent), y_cls (degradation label 0/1/2)
    """
    X = df[FEATURE_COLUMNS].values
    y_reg = df[TARGET_REGRESSION].values
    y_cls = df[TARGET_CLASSIFICATION].values
    return X, y_reg, y_cls
