"""Logging options shared by the BondML commands."""
from __future__ import annotations

import argparse
import logging
from pathlib import Path
import sys

LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"


def add_logging_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--log-level", choices=LEVELS, default="INFO", help="Logging level (default: INFO)")
    parser.add_argument("--log-file", type=Path, help="Override the log file path")


def configure_logging(level: str, log_file: Path | None = None) -> None:
    handlers = [logging.StreamHandler(sys.stdout)]
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
    logging.basicConfig(level=level, format=FORMAT, handlers=handlers, force=True)
