"""Train and verify the forest before producing publication artifacts."""
from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Protocol

import numpy as np
import pandas as pd

from ..domain.forest import predict_json
from ..domain.training_set import NUMERIC, TemporalSplit, prepare_training_set

LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class FittedModels:
    model: dict
    predictions: np.ndarray
    metrics: dict
    importance: dict


class ModelTrainer(Protocol):
    def fit(self, split: TemporalSplit, categories: list[str]) -> FittedModels: ...


@dataclass(frozen=True)
class TrainingResult:
    model: dict
    catalog: dict
    metrics: dict
    predictions: pd.DataFrame
    parity_cases: list[dict]


def verify_parity(records: list[dict], fitted: FittedModels) -> float:
    predictions = np.asarray([predict_json(record, fitted.model) for record in records])
    largest_diff = float(np.max(np.abs(fitted.predictions - predictions)))
    if not np.allclose(fitted.predictions, predictions, rtol=0, atol=1e-6):
        raise AssertionError(f"Exported JSON predictions differ from sklearn: max deviation={largest_diff}")
    LOG.info("Export parity checked on %d real holdout rows, max abs difference %.2e",
             len(predictions), largest_diff)
    return largest_diff


def build_catalog(frame: pd.DataFrame, categories: list[str], model: dict) -> dict:
    latest_month = frame.month.max()
    latest = frame[frame.month == latest_month].sort_values("secid")
    bonds = []
    for _, row in latest.iterrows():
        features = {name: None if pd.isna(row[name]) else float(row[name]) for name in NUMERIC}
        features.update({name: None if pd.isna(row[name]) else str(row[name]) for name in categories})
        bonds.append({
            "secid": str(row.secid), "isin": row["isin"], "name": row["shortname"],
            "as_of": str(row.date.date()), "maturity_date": str(row.matdate),
            "market_ytm_percent": float(row.ytm_percent),
            "model_ytm_percent": predict_json(features, model), "features": features,
        })
    return {"schema_version": 1, "as_of_month": latest_month, "data_status": "real_moex_history", "bonds": bonds}


def build_metrics(split: TemporalSplit, fitted: FittedModels, provenance: dict,
                  inputs: list[str], latest_bonds: int, parity_error: float) -> dict:
    return {
        "schema_version": 1, "data_status": "real_moex_history",
        "observation_start": provenance["observation_start"],
        "observation_end": provenance["observation_end"],
        "train_through_month": split.train_through, "test_from_month": split.test_from,
        "train_rows": len(split.train), "test_rows": len(split.test),
        "total_bonds": provenance["n_bonds"], "total_months": provenance["n_months"],
        "latest_month_bonds": latest_bonds, "feature_names": inputs,
        "metrics": fitted.metrics, "feature_importance": fitted.importance,
        "json_parity_max_abs_diff_pp": parity_error, "provenance": provenance,
        "interpretation": "Cross-sectional estimate of expected observed YTM, not future realized return, fair price, or probability of default",
    }


class TrainYieldModel:
    def __init__(self, trainer: ModelTrainer):
        self._trainer = trainer

    def execute(self, observations: pd.DataFrame, categories: list[str], provenance: dict) -> TrainingResult:
        frame = prepare_training_set(observations, categories)
        split = TemporalSplit.from_observations(frame)
        LOG.info("Temporal split: %d training rows through %s, %d test rows from %s",
                 len(split.train), split.train_through, len(split.test), split.test_from)
        fitted = self._trainer.fit(split, categories)
        for name, scores in fitted.metrics.items():
            LOG.info("%s on REAL held-out rows: %s", name, scores)

        inputs = NUMERIC + categories
        records = split.test[inputs].to_dict("records")
        parity_error = verify_parity(records, fitted)
        catalog = build_catalog(frame, categories, fitted.model)
        metrics = build_metrics(split, fitted, provenance, inputs, len(catalog["bonds"]), parity_error)
        predictions = split.test[["date", "month", "secid", "ytm_percent"]].rename(columns={"ytm_percent": "actual_ytm"})
        predictions["predicted_ytm"] = fitted.predictions
        parity_cases = [{"features": record, "expected_sklearn_percent": float(pred)}
                        for record, pred in zip(records[:20], fitted.predictions[:20])]
        return TrainingResult(fitted.model, catalog, metrics, predictions, parity_cases)
