"""Inference for an exported forest."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

def encode_single(record: dict, model: dict) -> list[float]:
    inputs = []
    for item in model["preprocessing"]["numeric"]:
        name = item["feature"]
        value = record.get(name)
        if value is None or value == "" or pd.isna(value):
            value = item["impute"]
        value = float(value)
        if not math.isfinite(value):
            value = float(item["impute"])
        # sklearn tree .predict receives float32, even if preprocessing produces float64.
        inputs.append(float(np.float32(value)))
    for item in model["preprocessing"]["categorical"]:
        value = record.get(item["feature"])
        value = item["missing_value"] if value is None or pd.isna(value) or str(value).strip() == "" else str(value)
        inputs.extend([1.0 if value == category else 0.0 for category in item["categories"]])
    if len(inputs) != len(model["preprocessing"]["transformed_feature_order"]):
        raise AssertionError("Feature vector length mismatch")
    return inputs


def _predict_tree(tree: dict, inputs: list[float]) -> float:
    node = 0
    for _ in range(len(tree["feature"]) + 1):
        feature = tree["feature"][node]
        if feature < 0:
            return float(tree["value"][node])
        branch = "left" if inputs[feature] <= tree["threshold"][node] else "right"
        node = int(tree[branch][node])
        if node < 0:
            raise ValueError("Broken exported tree")
    raise ValueError("Tree traversal didn't terminate")


def predict_json(record: dict, model: dict) -> float:
    inputs = encode_single(record, model)
    return math.fsum(_predict_tree(tree, inputs) for tree in model["trees"]) / len(model["trees"])
