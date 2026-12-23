"""Standalone market-data worker."""
from __future__ import annotations

import argparse
import logging
from pathlib import Path

from services.logging_config import add_logging_arguments, configure_logging

LOG = logging.getLogger("bondml.collection")


def add_collection_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--months", type=int, default=18, help="Past completed months (12–24)")
    parser.add_argument("--max-bonds", type=int, default=90, help="Maximum eligible issues")
    parser.add_argument("--candidate-limit", type=int, default=240, help="Maximum histories to check")
    parser.add_argument("--end-date", help="YYYY-MM-DD, last calendar day of a completed month")


def validate_collection_arguments(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    if not 12 <= args.months <= 24 or args.max_bonds < 40 or args.candidate_limit < args.max_bonds:
        parser.error("Use months in [12,24], max-bonds >= 40 and candidate-limit >= max-bonds")


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect an observation panel from MOEX and CBR")
    add_collection_arguments(parser)
    parser.add_argument("--bundle", type=Path, default=Path("exchange/dataset.zip"))
    parser.add_argument("--raw-dir", type=Path, default=Path("output/raw"))
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    add_logging_arguments(parser)
    args = parser.parse_args()
    validate_collection_arguments(parser, args)
    configure_logging(args.log_level, args.log_file or args.raw_dir / "collect.log")
    from services.dataset_contract import DatasetBundle
    from .bootstrap import collect_market_data
    from .domain.period import ObservationPeriod

    try:
        LOG.info("Collecting market data into %s", args.bundle)
        period = ObservationPeriod.completed(args.months, args.end_date)
        result = collect_market_data(period, args.max_bonds, args.candidate_limit, args.raw_dir,
                                     args.data_dir, args.raw_dir / "download_errors.csv")
        DatasetBundle(result.observations, result.categories, result.provenance).write(args.bundle)
    except Exception as exc:
        LOG.error("Market data collection failed: %s", exc)
        LOG.debug("Collection traceback", exc_info=True)
        return 1
    LOG.info("Dataset ready at %s (%d observations)", args.bundle, len(result.observations))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
