"""Collect an eligible observation panel from a market-data source."""
from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Protocol

import pandas as pd

from ..domain.observations import extract_monthly, select_candidates
from ..domain.period import ObservationPeriod

LOG = logging.getLogger(__name__)


class MarketDataSource(Protocol):
    def registry(self) -> pd.DataFrame: ...
    def history(self, secid: str, start: str, end: str) -> pd.DataFrame: ...
    def rates(self, start: str, end: str) -> pd.DataFrame: ...


class IssueMetadata(Protocol):
    def enrich(self, frame: pd.DataFrame) -> tuple[pd.DataFrame, list[str], list[str]]: ...


@dataclass(frozen=True)
class CollectionResult:
    observations: pd.DataFrame
    categories: list[str]
    provenance: dict


def join_key_rates(frame: pd.DataFrame, rates: pd.DataFrame) -> pd.DataFrame:
    rates = rates[["effective_date", "key_rate"]].copy()
    rates["effective_date"] = pd.to_datetime(rates["effective_date"])
    merged = pd.merge_asof(frame.sort_values("date"), rates.sort_values("effective_date"),
                           left_on="date", right_on="effective_date", direction="backward")
    if merged.key_rate.isna().any():
        raise RuntimeError("CBR history has missing as-of rates; cannot train while missing")
    if not merged.key_rate.between(0, 100).all():
        raise RuntimeError("CBR key rates are outside plausible range; inspect source")
    return merged.drop(columns=["effective_date"])


def validate_coverage(frame: pd.DataFrame) -> None:
    n_months = frame.month.nunique()
    n_bonds = frame.secid.nunique()
    if n_bonds < 40 or n_months < 10 or len(frame) < 300:
        raise RuntimeError(f"Insufficient reliable data: {n_bonds} bonds, {n_months} months, {len(frame)} rows. "
                           "Need >=40 bonds, >=10 months and >=300 observations. Inspect history and screening criteria.")


def describe_collection(frame: pd.DataFrame, period: ObservationPeriod, categories: list[str],
                        notes: list[str], error_count: int) -> dict:
    return {
        "source_moex": "https://iss.moex.com/iss/",
        "source_cbr": "https://www.cbr.ru/hd_base/KeyRate/",
        "board": "TQCB",
        "observation_start": period.first.date().isoformat(),
        "observation_end": period.end.date().isoformat(),
        "n_bonds": frame.secid.nunique(),
        "n_months": frame.month.nunique(),
        "n_observations": len(frame),
        "n_download_errors": error_count,
        "target": "ytm_percent",
        "yield_source_counts": frame.yield_source.value_counts().to_dict(),
        "categorical_features": categories,
        "limitations": [
            "Selection uses currently listed TQCB issues (survivorship bias)",
            "Constant historical coupon and offer/face-value filters are proxies, not an audited fixed-coupon certificate",
            "YIELDCLOSE / YIELD may not always match a pure yield-to-maturity measure: check instrument's cash flows",
            "Last traded day in month can differ between securities",
            "Illiquid and extreme-yield observations are excluded by filter",
            "All input features are as-of-observation or lagged; price excluded",
            *notes,
        ],
    }


class DatasetCollector:
    def __init__(self, source: MarketDataSource, metadata: IssueMetadata):
        self._source = source
        self._metadata = metadata

    def collect(self, period: ObservationPeriod, max_bonds: int, candidate_limit: int,
                errors: list[dict[str, str]]) -> CollectionResult:
        end = period.end.date().isoformat()
        LOG.info("Observation period %s -> %s", period.first.date(), end)
        candidates = select_candidates(self._source.registry(), end, candidate_limit)
        rates = self._source.rates(period.rate_start.date().isoformat(), end)
        parts = self._collect_issues(candidates, period, max_bonds, errors)
        if not parts:
            raise RuntimeError("No suitable real observations obtained. Inspect MOEX access, history fields and download_errors.csv")
        panel = join_key_rates(pd.concat(parts, ignore_index=True), rates)
        panel, categories, notes = self._metadata.enrich(panel)
        panel = panel.sort_values(["date", "secid"]).reset_index(drop=True)
        panel["month"] = panel["month"].astype(str)
        validate_coverage(panel)
        LOG.info("Collected %d observations across %d issues and %d months (%d download errors)",
                 len(panel), panel.secid.nunique(), panel.month.nunique(), len(errors))
        provenance = describe_collection(panel, period, categories, notes, len(errors))
        return CollectionResult(panel, categories, provenance)

    def _collect_issues(self, candidates: pd.DataFrame, period: ObservationPeriod, limit: int,
                        errors: list[dict[str, str]]) -> list[pd.DataFrame]:
        first, end = period.first.date().isoformat(), period.end.date().isoformat()
        history_start = period.history_start.date().isoformat()
        parts = []
        for checked, (_, issue) in enumerate(candidates.iterrows(), start=1):
            secid = str(issue["SECID"])
            try:
                history = self._source.history(secid, history_start, end)
                observations = extract_monthly(history, issue, first, end)
                if not observations.empty:
                    parts.append(observations)
            except Exception as exc:
                errors.append({"secid": secid, "error": str(exc)})
                LOG.warning("Could not collect issue %s: %s", secid, exc)
                LOG.debug("Issue %s traceback", secid, exc_info=True)
            if len(parts) == limit:
                break
            if checked % 20 == 0:
                LOG.info("Checked %d/%d; eligible bonds %d/%d; errors %d",
                         checked, len(candidates), len(parts), limit, len(errors))
        return parts
