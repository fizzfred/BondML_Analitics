"""Compatibility functions for callers of the former market-data module."""
from __future__ import annotations

from pathlib import Path

from services.market_data.bootstrap import collect_market_data
from services.market_data.domain.observations import extract_monthly, select_candidates
from services.market_data.domain.period import ObservationPeriod
from services.market_data.infrastructure.metadata import add_optional_metadata


def build_dataset(out_dir: Path, months: int = 18, max_bonds: int = 90,
                  candidate_limit: int = 240, end_date: str | None = None):
    period = ObservationPeriod.completed(months, end_date)
    result = collect_market_data(period, max_bonds, candidate_limit, out_dir / "raw",
                                 out_dir.parent / "data", out_dir / "download_errors.csv")
    result.observations.to_csv(out_dir / "dataset.csv", index=False)
    return result.observations, result.categories, result.provenance
