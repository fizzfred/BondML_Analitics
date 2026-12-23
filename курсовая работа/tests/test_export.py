"""Technical tests use artificial matrices ONLY for algorithm testing, never reported as bond results."""
import unittest
import tempfile
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from src.data_sources import parse_cbr_html
from src.export_model import export_forest, predict_json
from src.prepare_dataset import extract_monthly, add_optional_metadata


class ModelExportTest(unittest.TestCase):
    def test_numeric_and_categorical_json_parity(self):
        rng = np.random.default_rng(42)
        sample = pd.DataFrame({"years_to_maturity": rng.uniform(0.5, 6, 250),
                               "coupon_percent": rng.uniform(6, 18, 250),
                               "key_rate": rng.choice([8.5, 15, 21], 250),
                               "log_prev_month_value": rng.uniform(8, 18, 250),
                               "sector": rng.choice(["industry", "energy"], 250)})
        sample.loc[2, "log_prev_month_value"] = np.nan
        sample.loc[3, "sector"] = np.nan
        response = 10 + sample.years_to_maturity.fillna(2) * 0.4 + (sample.coupon_percent > 12) * 2
        pre = ColumnTransformer([
            ("num", Pipeline([("imputer", SimpleImputer(strategy="median"))]),
             ["years_to_maturity", "coupon_percent", "key_rate", "log_prev_month_value"]),
            ("cat", Pipeline([("imputer", SimpleImputer(strategy="constant", fill_value="__missing__")),
                              ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False))]), ["sector"])
        ])
        pipe = Pipeline([("preprocessor", pre),
                         ("regressor", RandomForestRegressor(n_estimators=20, max_depth=5,
                                                             min_samples_leaf=10, random_state=42))])
        pipe.fit(sample, response)
        exported = export_forest(pipe, ["years_to_maturity", "coupon_percent", "key_rate", "log_prev_month_value"],
                                 ["sector"], "2026-01")
        reference = pipe.predict(sample)
        predictions = [predict_json(rec, exported) for rec in sample.to_dict("records")]
        self.assertTrue(np.allclose(reference, predictions, rtol=0, atol=1e-6))
        # out-of-vocabulary one-hot category should become a zero vector like sklearn
        test = sample.iloc[[0]].copy()
        test["sector"] = "new-sector"
        self.assertAlmostEqual(pipe.predict(test)[0], predict_json(test.iloc[0].to_dict(), exported), places=6)

    def test_cbr_table(self):
        html = "<html><table><tr><th>Дата</th><th>Ставка</th></tr>" \
               "<tr><td>12.11.2025</td><td>16,50</td></tr>" \
               "<tr><td>11.11.2025</td><td>16,50</td></tr></table></html>"
        got = parse_cbr_html(html)
        self.assertEqual(len(got), 2)
        self.assertEqual(got.key_rate.iloc[0], 16.5)

    def test_optional_ratings_are_point_in_time(self):
        months = pd.date_range("2025-01-31", "2025-05-31", freq=pd.offsets.MonthEnd())
        data = pd.DataFrame([{"secid": secid, "date": date} for date in months
                             for secid in ("ISSUE1", "ISSUE2")])
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)
            pd.DataFrame([
                {"secid": "ISSUE1", "effective_date": "2025-01-01", "rating": "AA"},
                {"secid": "ISSUE1", "effective_date": "2025-04-15", "rating": "A"},
                {"secid": "ISSUE2", "effective_date": "2025-01-01", "rating": "BBB"},
            ]).to_csv(path / "ratings_history.csv", index=False)
            pd.DataFrame([{"secid": "ISSUE1", "sector": "energy"},
                          {"secid": "ISSUE2", "sector": "industry"}]).to_csv(
                              path / "issuer_sectors.csv", index=False)
            out, cat, _ = add_optional_metadata(data, path)
            self.assertEqual(set(cat), {"sector", "rating"})
            issue1 = out[out.secid == "ISSUE1"].sort_values("date")
            self.assertEqual(issue1.rating.tolist(), ["AA", "AA", "AA", "A", "A"])

    def test_monthly_is_nonforward_looking(self):
        dates = pd.date_range("2025-01-02", "2025-12-30", freq="B")
        synthetic = pd.DataFrame({"TRADEDATE": dates.strftime("%Y-%m-%d"),
                                  "YIELDCLOSE": 15, "COUPONPERCENT": 10,
                                  "VALUE": 1000, "NUMTRADES": 2})
        sec = pd.Series({"SECID": "TESTONLY", "MATDATE": "2029-01-01",
                         "SHORTNAME": "Synthetic unit test", "ISIN": "SYNTHETIC"})
        frame = extract_monthly(synthetic, sec, "2025-01-01", "2025-12-31")
        self.assertEqual(len(frame), 12)
        self.assertTrue(np.isnan(frame.iloc[0].log_prev_month_value))
        self.assertGreater(frame.iloc[1].log_prev_month_value, 0)


if __name__ == "__main__":
    unittest.main()
