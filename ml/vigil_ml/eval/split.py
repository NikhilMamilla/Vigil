"""Chronological split by IST calendar day: days 0-59 train, 60-74 validation, 75 onward test."""

import numpy as np
import pandas as pd

from ..features import IST_OFFSET, to_epoch

TRAIN_DAYS, VALID_END = 60, 75


def day_index(timestamps: pd.Series) -> np.ndarray:
    """Days since the first IST calendar day in the data."""
    days = (to_epoch(timestamps) + IST_OFFSET) // 86_400
    return days - days.min()


def split_labels(timestamps: pd.Series) -> np.ndarray:
    d = day_index(timestamps)
    return np.where(d < TRAIN_DAYS, "train", np.where(d < VALID_END, "valid", "test"))


MODEL_SPLITS = ((0, "train"), (60, "early_stop"), (67, "calibration"), (75, "test"))


def model_split_labels(timestamps: pd.Series) -> np.ndarray:
    """Model training split by IST day: 0-59 train, 60-66 early stopping, 67-74 calibration, 75+ test."""
    d = day_index(timestamps)
    starts = np.array([s for s, _ in MODEL_SPLITS])
    names = np.array([n for _, n in MODEL_SPLITS])
    return names[np.searchsorted(starts, d, side="right") - 1]
