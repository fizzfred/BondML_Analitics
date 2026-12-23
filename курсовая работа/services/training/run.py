"""Manage the output lifecycle of a training run."""
from __future__ import annotations

from collections.abc import Callable
import logging
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from uuid import uuid4

from services.dataset_contract import DatasetBundle
from services.json_files import write_json
from services.logging_config import configure_logging

from .bootstrap import train_and_export


LOG = logging.getLogger(__name__)


def publish_staged(staged: Path, output: Path) -> None:
    for source in sorted(staged.rglob("*")):
        if source.is_file():
            destination = output / source.relative_to(staged)
            destination.parent.mkdir(parents=True, exist_ok=True)
            source.replace(destination)


def run_training(output: Path, load_dataset: Callable[[], DatasetBundle], *,
                 log_level: str = "INFO", log_file: Path | None = None) -> int:
    output.mkdir(parents=True, exist_ok=True)
    configure_logging(log_level, log_file or output / "run.log")
    lock = output / ".run.lock"
    try:
        lock.mkdir()
    except FileExistsError:
        LOG.error("Another run owns %s", lock)
        return 1

    status_file = output / "STATUS.json"
    run_id = uuid4().hex
    started = perf_counter()
    try:
        LOG.info("Run %s started. Output: %s", run_id, output)
        write_json(status_file, {"status": "running", "run_id": run_id})
        bundle = load_dataset()
        frame = bundle.observations
        LOG.info("Dataset ready for training: %d rows", len(frame))
        with TemporaryDirectory(prefix=".staged-", dir=output) as temp:
            staged = Path(temp)
            frame.to_csv(staged / "dataset.csv", index=False)
            metrics, n_latest = train_and_export(frame, bundle.categories, bundle.provenance, staged)
            publish_staged(staged, output)
        write_json(status_file, {
            "status": "trained_on_real_data", "run_id": run_id, "dataset_rows": len(frame),
            "latest_bonds": n_latest, "source": "MOEX ISS and Bank of Russia",
        })
        LOG.info("Run %s completed in %.2fs. Output: %s", run_id, perf_counter() - started, output)
        LOG.info("Model metrics: %s", metrics["metrics"])
        return 0
    except Exception as exc:
        LOG.error("Run %s failed: %s", run_id, exc)
        LOG.debug("Training error", exc_info=True)
        write_json(status_file, {
            "status": "failed_without_fake_data", "run_id": run_id, "error": str(exc),
            "instructions": "Read run.log and check the dataset and its sources. No invented market data used.",
        })
        return 1
    finally:
        lock.rmdir()
