"""Adapter from a fitted scikit-learn forest to the version 1 JSON contract."""
from __future__ import annotations

import numpy as np

def export_forest(pipeline, numeric: list[str], categoric: list[str],
                  train_until: str) -> dict:
    prep = pipeline.named_steps["preprocessor"]
    forest = pipeline.named_steps["regressor"]
    num_imp = prep.named_transformers_["num"].named_steps["imputer"]
    numeric_fills = [float(v) for v in num_imp.statistics_]
    if len(numeric_fills) != len(numeric) or not np.isfinite(numeric_fills).all():
        raise ValueError("Invalid learned numeric imputation parameters")
    categories = []
    transform_names = numeric[:]
    if categoric:
        cat_transformer = prep.named_transformers_["cat"]
        onehot = cat_transformer.named_steps["onehot"]
        for name, classes in zip(categoric, onehot.categories_):
            cc = [str(x) for x in classes.tolist()]
            categories.append({"feature": name, "missing_value": "__missing__", "categories": cc})
            transform_names.extend([f"{name}={c}" for c in cc])
    trees = []
    for estimator in forest.estimators_:
        tr = estimator.tree_
        trees.append({
            "feature": tr.feature.astype(int).tolist(),
            "threshold": tr.threshold.astype(float).tolist(),
            "left": tr.children_left.astype(int).tolist(),
            "right": tr.children_right.astype(int).tolist(),
            "value": tr.value[:, 0, 0].astype(float).tolist()
        })
    return {
        "schema_version": 1,
        "model_type": "RandomForestRegressor",
        "target": "ytm_percent",
        "target_unit": "percent_per_year",
        "train_until": train_until,
        "n_estimators": len(trees),
        "raw_features": {"numeric": numeric, "categorical": categoric},
        "preprocessing": {
            "numeric": [{"feature": x, "impute": v} for x, v in zip(numeric, numeric_fills)],
            "categorical": categories,
            "transformed_feature_order": transform_names,
            "numeric_tree_input_dtype": "float32"
        },
        "trees": trees
    }


