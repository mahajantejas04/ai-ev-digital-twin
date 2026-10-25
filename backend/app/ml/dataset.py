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
    - Train: B0005, B0007 (nominal & stable cells)
    - Val: B0006 (faster aging cell)
    - Test: B0018 (deeper discharge cell)
    """
    train_df = df[df["battery_id"].isin(["B0005", "B0007"])].copy()
    val_df = df[df["battery_id"] == "B0006"].copy()
    test_df = df[df["battery_id"] == "B0018"].copy()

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
