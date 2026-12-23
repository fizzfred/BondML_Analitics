"""scikit-learn training adapter using the existing experimental settings."""
from __future__ import annotations

import math

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from ..application.train import FittedModels
from ..domain.training_set import NUMERIC, TemporalSplit
from .forest_export import export_forest


def new_preprocessor(categoric):
    transformers = [("num", Pipeline([("imputer", SimpleImputer(strategy="median"))]), NUMERIC)]
    if categoric:
        transformers.append(("cat", Pipeline([
            ("imputer", SimpleImputer(strategy="constant", fill_value="__missing__")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False))
        ]), categoric))
    return ColumnTransformer(transformers, remainder="drop", sparse_threshold=0)


def scores(y, pred):
    return {"mae_pp": round(float(mean_absolute_error(y, pred)), 6),
            "rmse_pp": round(math.sqrt(float(mean_squared_error(y, pred))), 6),
            "r2": round(float(r2_score(y, pred)), 6)}


class SklearnModels:
    def fit(self, split: TemporalSplit, categories: list[str]) -> FittedModels:
        inputs = NUMERIC + categories
        train_x, train_y = split.train[inputs], split.train.ytm_percent.values
        test_x, test_y = split.test[inputs], split.test.ytm_percent.values
        linear = self._pipeline(categories, LinearRegression())
        forest = self._pipeline(categories, RandomForestRegressor(
            n_estimators=20, max_depth=5, min_samples_leaf=10, random_state=42, n_jobs=-1
        ))
        linear.fit(train_x, train_y)
        forest.fit(train_x, train_y)
        forest_predictions = forest.predict(test_x)
        metrics = {
            "linear_regression": scores(test_y, linear.predict(test_x)),
            "random_forest": scores(test_y, forest_predictions),
        }
        model = export_forest(forest, NUMERIC, categories, train_until=split.train_through)
        feature_order = model["preprocessing"]["transformed_feature_order"]
        weights = forest.named_steps["regressor"].feature_importances_
        importance = dict(zip(feature_order, [round(float(weight), 8) for weight in weights]))
        return FittedModels(model, forest_predictions, metrics, importance)

    @staticmethod
    def _pipeline(categories: list[str], regressor) -> Pipeline:
        return Pipeline([("preprocessor", new_preprocessor(categories)), ("regressor", regressor)])
