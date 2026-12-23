"""PNG charts generated from the chronological holdout."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd


def plotting_style():
    plt.rcParams.update({"figure.dpi": 130, "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False})


def _actual_vs_predicted(result, folder):
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.scatter(result.actual_ytm, result.predicted_ytm, s=12, alpha=0.55)
    smallest = min(result.actual_ytm.min(), result.predicted_ytm.min())
    largest = max(result.actual_ytm.max(), result.predicted_ytm.max())
    ax.plot([smallest, largest], [smallest, largest], linestyle="--", linewidth=1.5)
    ax.set(title="Real vs predicted YTM — test months", xlabel="Actual YTM, % p.a.", ylabel="Forest prediction, % p.a.")
    fig.tight_layout()
    fig.savefig(folder / "01_actual_vs_predicted.png")
    plt.close(fig)


def _residual_scatter(result, residuals, folder):
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.scatter(result.predicted_ytm, residuals, s=12, alpha=0.55)
    ax.axhline(0, color="gray", linestyle="--")
    ax.set(title="Prediction residuals — test months", xlabel="Predicted YTM, % p.a.", ylabel="Actual - predicted, p.p.")
    fig.tight_layout()
    fig.savefig(folder / "02_residuals.png")
    plt.close(fig)


def _model_mae(scores, folder):
    labels = ["Linear Regression", "Random Forest"]
    values = [scores["linear_regression"]["mae_pp"], scores["random_forest"]["mae_pp"]]
    fig, ax = plt.subplots(figsize=(8, 4.6))
    bars = ax.barh(labels, values)
    ax.bar_label(bars, fmt="%.3f")
    ax.invert_yaxis()
    ax.set(title="MAE on chronological holdout (lower is better)", xlabel="MAE, percentage points")
    fig.tight_layout()
    fig.savefig(folder / "03_models_mae.png")
    plt.close(fig)


def _feature_importance(importance, folder):
    imp = pd.Series(importance).sort_values().tail(18)
    fig, ax = plt.subplots(figsize=(8, max(4.5, len(imp) * 0.35)))
    ax.barh(imp.index, imp.values)
    ax.set(title="Random Forest impurity-based feature importance", xlabel="Relative importance (not causal)")
    fig.tight_layout()
    fig.savefig(folder / "04_feature_importance.png")
    plt.close(fig)


def _residual_histogram(residuals, folder):
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.hist(residuals, bins=25)
    ax.set(title="Distribution of residuals (test set)", xlabel="Actual - predicted, p.p.", ylabel="Number of observations")
    fig.tight_layout()
    fig.savefig(folder / "05_residual_histogram.png")
    plt.close(fig)


def save_charts(result: pd.DataFrame, scores: dict, importance: dict, folder: Path) -> None:
    plotting_style()
    folder.mkdir(parents=True, exist_ok=True)
    residuals = result.actual_ytm - result.predicted_ytm
    _actual_vs_predicted(result, folder)
    _residual_scatter(result, residuals, folder)
    _model_mae(scores, folder)
    _feature_importance(importance, folder)
    _residual_histogram(residuals, folder)
