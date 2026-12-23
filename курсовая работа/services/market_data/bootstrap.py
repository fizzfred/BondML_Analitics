"""Wire the collector to the official sources and local CSV inputs."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from services.files import atomic_file

from .application.collection import CollectionResult, DatasetCollector
from .domain.period import ObservationPeriod
from .infrastructure.market_source import OfficialMarketData
from .infrastructure.metadata import CsvIssueMetadata
from .infrastructure.official_sources import make_session


def collect_market_data(period: ObservationPeriod, max_bonds: int, candidate_limit: int,
                        raw_dir: Path, data_dir: Path, errors_file: Path) -> CollectionResult:
    errors: list[dict[str, str]] = []
    try:
        with make_session() as session:
            source = OfficialMarketData(session, raw_dir, data_dir)
            return DatasetCollector(source, CsvIssueMetadata(data_dir)).collect(
                period, max_bonds, candidate_limit, errors
            )
    finally:
        if errors:
            with atomic_file(errors_file) as staged:
                pd.DataFrame(errors).to_csv(staged, index=False)
        else:
            errors_file.unlink(missing_ok=True)
