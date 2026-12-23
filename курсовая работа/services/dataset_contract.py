"""Version 1 file contract between collection and training."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd

from .files import atomic_file

SCHEMA_VERSION = 1


@dataclass(frozen=True)
class DatasetBundle:
    observations: pd.DataFrame
    categories: list[str]
    provenance: dict

    def write(self, path: Path) -> None:
        manifest = {
            "schema_version": SCHEMA_VERSION,
            "categories": self.categories,
            "provenance": self.provenance,
        }
        with atomic_file(path) as staged, ZipFile(staged, "w", ZIP_DEFLATED) as archive:
            archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False))
            with archive.open("dataset.csv", "w") as payload:
                self.observations.to_csv(payload, index=False, encoding="utf-8")

    @classmethod
    def read(cls, path: Path) -> "DatasetBundle":
        with ZipFile(path) as archive:
            manifest = json.loads(archive.read("manifest.json"))
            if manifest.get("schema_version") != SCHEMA_VERSION:
                raise ValueError("Unsupported dataset bundle schema version")
            categories = manifest["categories"]
            if not isinstance(categories, list) or not all(isinstance(name, str) for name in categories):
                raise ValueError("Invalid categorical features in dataset manifest")
            types = {name: "string" for name in ["secid", "isin", "shortname", *categories]}
            missing = {name: [""] for name in [
                "coupon_percent", "years_to_maturity", "log_prev_month_value", "key_rate",
                "ytm_percent", "value_rub", *categories,
            ]}
            with archive.open("dataset.csv") as payload:
                frame = pd.read_csv(payload, parse_dates=["date"], dtype=types,
                                    float_precision="round_trip", keep_default_na=False, na_values=missing)
        provenance = manifest["provenance"]
        if len(frame) != provenance["n_observations"]:
            raise ValueError("Dataset row count differs from the collector's manifest")
        return cls(frame, categories, provenance)
