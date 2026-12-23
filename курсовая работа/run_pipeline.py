"""Run collection and training locally in one command."""
from __future__ import annotations

import argparse
from pathlib import Path

from services.logging_config import add_logging_arguments
from services.market_data.cli import add_collection_arguments, validate_collection_arguments


def main() -> int:
    parser = argparse.ArgumentParser(description="BondML: collect MOEX/CBR, train CPU models, export browser-ready JSON")
    add_collection_arguments(parser)
    parser.add_argument("--output", type=Path, default=Path("output"))
    add_logging_arguments(parser)
    args = parser.parse_args()
    validate_collection_arguments(parser, args)
    from services.dataset_contract import DatasetBundle
    from services.market_data.bootstrap import collect_market_data
    from services.market_data.domain.period import ObservationPeriod
    from services.training.run import run_training

    output = args.output.resolve()

    def load_dataset() -> DatasetBundle:
        period = ObservationPeriod.completed(args.months, args.end_date)
        result = collect_market_data(period, args.max_bonds, args.candidate_limit, output / "raw",
                                     output.parent / "data", output / "download_errors.csv")
        return DatasetBundle(result.observations, result.categories, result.provenance)

    return run_training(output, load_dataset, log_level=args.log_level, log_file=args.log_file)


if __name__ == "__main__":
    raise SystemExit(main())
