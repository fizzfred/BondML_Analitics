"""Wire training and export adapters."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .application.train import TrainYieldModel
from .infrastructure.artifacts import write_training_result
from .infrastructure.sklearn_models import SklearnModels


def train_and_export(frame: pd.DataFrame, categoric: list[str], metadata: dict, output: Path) -> tuple[dict, int]:
    result = TrainYieldModel(SklearnModels()).execute(frame, categoric, metadata)
    write_training_result(result, output)
    return result.metrics, len(result.catalog["bonds"])
