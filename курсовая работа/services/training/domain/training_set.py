"""Input feature rules and the chronological holdout policy."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

NUMERIC = ["years_to_maturity", "coupon_percent", "key_rate", "log_prev_month_value"]


@dataclass(frozen=True)
class TemporalSplit:
    train: pd.DataFrame
    test: pd.DataFrame
    train_through: str
    test_from: str

    @classmethod
    def from_observations(cls, frame: pd.DataFrame) -> "TemporalSplit":
        months = sorted(frame.month.unique())
        if len(months) < 10:
            raise ValueError("Need at least 10 different months for temporal holdout")
        split_at = int(len(months) * 0.8)
        test_from = months[split_at]
        train, test = frame[frame.month < test_from], frame[frame.month >= test_from]
        if len(train) < 100 or len(test) < 50:
            raise ValueError(f"Not enough samples in chronological split: train={len(train)}, test={len(test)}")
        return cls(train, test, months[split_at - 1], test_from)


def prepare_training_set(frame: pd.DataFrame, categories: list[str]) -> pd.DataFrame:
    required = NUMERIC + categories + ["ytm_percent", "month", "date", "secid"]
    if not set(required).issubset(frame.columns):
        raise ValueError("Dataset is missing required training features")
    frame = frame.sort_values(["date", "secid"]).copy()
    for name in categories:
        frame[name] = frame[name].map(lambda value: np.nan if pd.isna(value) else str(value)).astype(object)
    for name in NUMERIC + ["ytm_percent"]:
        frame[name] = pd.to_numeric(frame[name], errors="coerce")
    if frame.ytm_percent.isna().any():
        raise ValueError("Missing target values")
    return frame
