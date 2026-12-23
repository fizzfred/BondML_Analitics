"""Regression tests for the independently run collector/trainer boundary."""
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

import pandas as pd

from services.dataset_contract import DatasetBundle


class DatasetBundleTest(unittest.TestCase):
    def test_round_trip_preserves_feature_values(self):
        rows = pd.DataFrame({
            "secid": ["001", "002"],
            "isin": ["", "002"],
            "date": pd.to_datetime(["2025-01-31", "2025-02-28"]),
            "rating": ["NA", None],
            "log_prev_month_value": [12.123456789012345, float("nan")],
        })
        rows = rows.astype({name: "string" for name in ("secid", "isin", "rating")})
        bundle = DatasetBundle(rows, ["rating"], {"n_observations": 2})
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dataset.zip"
            bundle.write(path)
            restored = DatasetBundle.read(path)

        self.assertEqual(restored.categories, ["rating"])
        self.assertEqual(restored.provenance, bundle.provenance)
        pd.testing.assert_frame_equal(restored.observations, rows, check_exact=True)

    def test_rejects_an_unsupported_contract(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dataset.zip"
            with ZipFile(path, "w") as archive:
                archive.writestr("manifest.json", json.dumps({"schema_version": 2}))
            with self.assertRaisesRegex(ValueError, "Unsupported dataset bundle schema version"):
                DatasetBundle.read(path)
