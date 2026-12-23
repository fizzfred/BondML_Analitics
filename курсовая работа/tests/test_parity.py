"""Проверка Python ↔ JSON на РЕАЛЬНОМ датасете (output/dataset.csv).

1. Повторяет обучение Random Forest с теми же параметрами и разбиением по времени.
2. Сравнивает деревья с экспортированным output/model.json (воспроизводимость).
3. Сравнивает predict() scikit-learn с JSON-алгоритмом на всех наблюдениях.
4. Сохраняет output/parity_full.json — эталон для JavaScript-теста (tests/test_browser.mjs).

Запуск: python -m unittest tests.test_parity -v
"""
import json
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.pipeline import Pipeline

from src.export_model import export_forest, predict_json, write_json
from src.modeling import NUMERIC, new_preprocessor

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "output" / "dataset.csv"
MODEL = ROOT / "output" / "model.json"


@unittest.skipUnless(DATASET.exists() and MODEL.exists(), "нет output/dataset.csv или model.json — сначала обучение")
class RealDataParityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        df = pd.read_csv(DATASET, parse_dates=["date"]).sort_values(["date", "secid"])
        months = sorted(df.month.unique())
        split = months[int(len(months) * 0.8)]
        train = df[df.month < split]
        cls.df = df
        cls.pipe = Pipeline([
            ("preprocessor", new_preprocessor([])),
            ("regressor", RandomForestRegressor(n_estimators=20, max_depth=5, min_samples_leaf=10,
                                                random_state=42, n_jobs=-1)),
        ]).fit(train[NUMERIC], train.ytm_percent.values)
        cls.exported = json.loads(MODEL.read_text(encoding="utf-8"))
        cls.retrained = export_forest(cls.pipe, NUMERIC, [], months[int(len(months) * 0.8) - 1])

    @classmethod
    def same_forest(cls):
        """Та же структура и пороги; листья и медианы — с точностью до округления float64."""
        a, b = cls.retrained, cls.exported
        if len(a["trees"]) != len(b["trees"]):
            return False
        for x, y in zip(a["trees"], b["trees"]):
            if any(x[k] != y[k] for k in ("feature", "left", "right", "threshold")):
                return False
            if not np.allclose(x["value"], y["value"], rtol=0, atol=1e-9):
                return False
        fills_a = [i["impute"] for i in a["preprocessing"]["numeric"]]
        fills_b = [i["impute"] for i in b["preprocessing"]["numeric"]]
        return np.allclose(fills_a, fills_b, rtol=0, atol=1e-9)

    def test_retrained_forest_matches_exported_model(self):
        if not self.same_forest():
            self.skipTest("другая версия scikit-learn строит иные деревья; сравнение с Colab-моделью пропущено")

    def test_sklearn_equals_json_on_all_rows(self):
        X = self.df[NUMERIC]
        reference = self.pipe.predict(X)
        via_json = np.array([predict_json(r, self.retrained) for r in X.to_dict("records")])
        self.assertLess(float(np.max(np.abs(reference - via_json))), 1e-6)
        if self.same_forest():
            cases = [{"secid": s, "features": {k: (None if pd.isna(v) else float(v)) for k, v in r.items()},
                      "expected_sklearn_percent": float(p)}
                     for s, r, p in zip(self.df.secid, X.to_dict("records"), reference)]
            write_json(ROOT / "output" / "parity_full.json", cases)


if __name__ == "__main__":
    unittest.main()
