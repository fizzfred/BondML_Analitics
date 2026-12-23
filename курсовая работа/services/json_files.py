"""JSON serialization for pipeline artifacts."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from .files import atomic_file


def as_safe_json(obj):
    if isinstance(obj, dict):
        return {str(k): as_safe_json(v) for k, v in obj.items()}
    if isinstance(obj, (tuple, list, np.ndarray)):
        return [as_safe_json(v) for v in obj]
    if isinstance(obj, (np.int64, np.int32, np.int16, np.int8)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        return None if not math.isfinite(float(obj)) else float(obj)
    if isinstance(obj, (pd.Timestamp,)):
        return obj.strftime("%Y-%m-%d")
    if isinstance(obj, np.bool_):
        return bool(obj)
    if pd.isna(obj):
        return None
    return obj


def write_json(path: Path, payload: dict | list):
    with atomic_file(path) as staged:
        staged.write_text(json.dumps(as_safe_json(payload), ensure_ascii=False,
                                     indent=2, allow_nan=False), encoding="utf-8")
