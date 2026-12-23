"""Completed calendar months and the lookback window for liquidity and rates."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class ObservationPeriod:
    first: pd.Timestamp
    end: pd.Timestamp

    @classmethod
    def completed(cls, months: int, end_date: str | None = None) -> "ObservationPeriod":
        today = pd.Timestamp.today().normalize()
        end = pd.Timestamp(end_date).normalize() if end_date is not None else today.replace(day=1) - pd.Timedelta(days=1)
        if end != end + pd.offsets.MonthEnd(0):
            raise ValueError("end_date must be the LAST calendar day of a completed month")
        if end >= today:
            raise ValueError("end_date must be before today's date (completed month only)")
        first = (end.to_period("M") - (months - 1)).to_timestamp()
        return cls(first, end)

    @property
    def history_start(self) -> pd.Timestamp:
        return (self.first.to_period("M") - 1).to_timestamp()

    @property
    def rate_start(self) -> pd.Timestamp:
        return self.history_start - pd.Timedelta(days=30)
