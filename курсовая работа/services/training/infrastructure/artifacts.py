"""Write the browser and research artifacts after validation."""
from __future__ import annotations

from pathlib import Path

from services.json_files import write_json

from ..application.train import TrainingResult
from .charts import save_charts


def write_training_result(result: TrainingResult, output: Path) -> None:
    write_json(output / "model.json", result.model)
    write_json(output / "bonds.json", result.catalog)
    write_json(output / "metrics.json", result.metrics)
    write_json(output / "parity_cases.json", result.parity_cases)
    result.predictions.to_csv(output / "test_predictions.csv", index=False)
    save_charts(result.predictions, result.metrics["metrics"], result.metrics["feature_importance"], output / "charts")
