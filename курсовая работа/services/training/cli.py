"""Standalone training worker that consumes a market-data bundle."""
from __future__ import annotations

import argparse
from pathlib import Path

from services.logging_config import add_logging_arguments


def main() -> int:
    parser = argparse.ArgumentParser(description="Train CPU models using a collected BondML dataset bundle")
    parser.add_argument("--bundle", type=Path, default=Path("exchange/dataset.zip"))
    parser.add_argument("--output", type=Path, default=Path("output"))
    add_logging_arguments(parser)
    args = parser.parse_args()
    from services.dataset_contract import DatasetBundle
    from .run import run_training

    return run_training(args.output.resolve(), lambda: DatasetBundle.read(args.bundle),
                        log_level=args.log_level, log_file=args.log_file)


if __name__ == "__main__":
    raise SystemExit(main())
