"""MOEX and CBR adapter with an on-disk cache scoped to the requested dates."""
from __future__ import annotations

from collections.abc import Callable
import logging
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import requests

from services.files import atomic_file

from .official_sources import load_bond_history, load_key_rate, load_moex_registry

LOG = logging.getLogger(__name__)


class OfficialMarketData:
    def __init__(self, session: requests.Session, raw_dir: Path, data_dir: Path):
        self._session = session
        self._raw_dir = raw_dir
        self._data_dir = data_dir

    def registry(self) -> pd.DataFrame:
        path = self._raw_dir / "moex_registry.csv"
        return self._cached(path, lambda: load_moex_registry(self._session), dtype={"SECID": str, "ISIN": str})

    def history(self, secid: str, start: str, end: str) -> pd.DataFrame:
        path = self._raw_dir / f"history_{start}_{end}" / f"{quote(secid, safe='')}.csv"
        return self._cached(path, lambda: load_bond_history(self._session, secid, start, end))

    def rates(self, start: str, end: str) -> pd.DataFrame:
        path = self._raw_dir / f"cbr_rates_{start}_{end}.csv"
        fallback = self._data_dir / "cbr_key_rate.csv"
        return self._cached(
            path,
            lambda: load_key_rate(self._session, start, end, str(fallback) if fallback.is_file() else None),
            parse_dates=["effective_date"],
        )

    @staticmethod
    def _cached(path: Path, fetch: Callable[[], pd.DataFrame], **read_options) -> pd.DataFrame:
        if path.is_file():
            LOG.debug("Loaded cached market data %s", path)
            return pd.read_csv(path, **read_options)
        frame = fetch()
        if len(frame.columns):
            with atomic_file(path) as staged:
                frame.to_csv(staged, index=False)
        return frame
