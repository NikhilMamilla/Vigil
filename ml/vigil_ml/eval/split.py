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
