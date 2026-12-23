"""Load verified sector and point-in-time rating inputs from CSV."""
from __future__ import annotations

from pathlib import Path

import pandas as pd


def _with_sectors(frame: pd.DataFrame, path: Path) -> pd.DataFrame:
    sectors = pd.read_csv(path, dtype={"secid": "string", "sector": "string"})
    if not {"secid", "sector"}.issubset(sectors.columns):
        raise ValueError("issuer_sectors.csv requires secid,sector")
    if sectors.secid.duplicated().any():
        raise ValueError("issuer_sectors.csv has multiple sectors for a secid")
    return frame.merge(sectors[["secid", "sector"]], on="secid", how="left", validate="many_to_one")


def _with_ratings(frame: pd.DataFrame, path: Path) -> pd.DataFrame:
    ratings = pd.read_csv(path, dtype={"secid": "string", "rating": "string"})
    if not {"secid", "effective_date", "rating"}.issubset(ratings.columns):
        raise ValueError("ratings_history.csv requires secid,effective_date,rating")
    frame = frame.assign(secid=frame.secid.astype(str))
    ratings["secid"] = ratings.secid.astype(str)
    ratings["effective_date"] = pd.to_datetime(ratings.effective_date, errors="coerce")
    ratings = ratings.dropna(subset=["effective_date", "rating"])
    if ratings.duplicated(["secid", "effective_date"]).any():
        raise ValueError("Duplicate rating at same effective_date for one secid")
    merged = pd.merge_asof(frame.sort_values("date"), ratings.sort_values("effective_date"),
                           by="secid", left_on="date", right_on="effective_date", direction="backward")
    return merged.drop(columns=["effective_date"])


def _has_coverage(values: pd.Series) -> bool:
    return values.notna().mean() >= 0.40 and values.nunique() >= 2


def add_optional_metadata(df: pd.DataFrame, data_dir: Path) -> tuple[pd.DataFrame, list[str], list[str]]:
    categories, notes = [], []
    sources = (
        ("sector", "issuer_sectors.csv", _with_sectors,
         "Sector omitted: official point-in-time issuer sector mapping not obtained",
         "Sectors omitted: insufficient coverage or no variation",
         "Sector assigned from user-verified file; assumed stable across observation period"),
        ("rating", "ratings_history.csv", _with_ratings,
         "Rating omitted: historical release-dated issuer/issue ratings not collected",
         "Ratings omitted: insufficient historical point-in-time coverage",
         "Historical ratings joined with effective_date <= observation date"),
    )
    for feature, filename, join, absent, insufficient, included in sources:
        path = data_dir / filename
        if not path.is_file():
            notes.append(absent)
            continue
        df = join(df, path)
        if _has_coverage(df[feature]):
            categories.append(feature)
            notes.append(included)
        else:
            df = df.drop(columns=[feature])
            notes.append(insufficient)
    return df, categories, notes


class CsvIssueMetadata:
    def __init__(self, data_dir: Path):
        self._data_dir = data_dir

    def enrich(self, frame: pd.DataFrame) -> tuple[pd.DataFrame, list[str], list[str]]:
        return add_optional_metadata(frame, self._data_dir)
