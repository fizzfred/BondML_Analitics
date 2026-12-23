"""Eligibility and point-in-time rules for monthly corporate bond observations."""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

LOG = logging.getLogger(__name__)


def _numeric(x):
    return pd.to_numeric(x, errors="coerce")


def _valid_text(s):
    return s.notna() & ~s.astype(str).str.strip().str.lower().isin(["", "none", "nan", "null", "nat", "-", "0000-00-00", "0001-01-01"])


def select_candidates(registry: pd.DataFrame, end_date: str, candidate_limit: int) -> pd.DataFrame:
    r = registry.copy()
    r["COUPONPERCENT"] = _numeric(r["COUPONPERCENT"])
    r["MATDATE"] = pd.to_datetime(r["MATDATE"], errors="coerce")
    r = r.loc[r["MATDATE"] > pd.Timestamp(end_date) + pd.Timedelta(days=180)]
    r = r.loc[r["COUPONPERCENT"].between(2, 45, inclusive="both")]
    for col in ("FACEUNIT", "CURRENCYID"):
        if col in r:
            r = r.loc[r[col].astype(str).str.upper().isin(["SUR", "RUB", "RUR", "", "NAN", "NONE"])]
    for col in ("OFFERDATE", "BUYBACKDATE"):
        if col in r:
            r = r.loc[~_valid_text(r[col])]
    for col in ("ISQUALIFIEDINVESTORS",):
        if col in r:
            r = r.loc[~r[col].astype(str).str.lower().isin(["true", "1", "yes", "y"])]
    if "SECNAME" in r:
        names = r["SECNAME"].fillna("").astype(str).str.lower()
        r = r.loc[~names.str.contains(r"флоат|плавающ|переменн|float", regex=True)]
    if "ISSUESIZE" in r:
        r["_sort_size"] = _numeric(r["ISSUESIZE"]).fillna(0)
        r = r.sort_values("_sort_size", ascending=False)
    r = r.drop_duplicates("SECID").head(candidate_limit).reset_index(drop=True)
    if len(r) == 0:
        raise RuntimeError("No eligible TQCB securities found after restrictions. Inspect MOEX fields / filters.")
    LOG.info("Candidates after screening: %d. This is NOT a guarantee of fixed coupon / no amortization.", len(r))
    return r


def _identify_yield(history: pd.DataFrame) -> str | None:
    return next((name for name in ("YIELDCLOSE", "YIELD")
                 if name in history and _numeric(history[name]).notna().any()), None)


def _trading_rows(history: pd.DataFrame) -> pd.DataFrame:
    h = history.copy()
    h["date"] = pd.to_datetime(h["TRADEDATE"], errors="coerce")
    h["value_rub"] = _numeric(h["VALUE"])
    if "NUMTRADES" in h:
        h = h[_numeric(h["NUMTRADES"]).fillna(0) >= 1]
    h = h[(h["value_rub"] > 0) & h["date"].notna()].copy()
    h["month"] = h["date"].dt.to_period("M")
    return h


def _eligible_yields(h: pd.DataFrame, yield_field: str) -> pd.DataFrame:
    h["ytm_percent"] = _numeric(h[yield_field])
    h["coupon_percent"] = _numeric(h["COUPONPERCENT"])
    h = h[h["ytm_percent"].between(0.1, 80) & h["coupon_percent"].between(0.1, 45)].copy()
    for col in ("BUYBACKDATE", "OFFERDATE"):
        if col in h:
            h = h.loc[~_valid_text(h[col])].copy()
    if h.empty:
        return pd.DataFrame()
    return h


def _has_stable_terms(h: pd.DataFrame) -> bool:
    coupons = h["coupon_percent"]
    if coupons.max() - coupons.min() > 0.02:
        return False
    if "FACEVALUE" in h:
        face = _numeric(h["FACEVALUE"]).dropna()
        return len(face) <= 1 or face.max() - face.min() <= 0.01
    return True


def _observation_dates(h: pd.DataFrame, monthly_volume: pd.Series,
                       maturity: pd.Timestamp, first: str, last: str) -> pd.DataFrame:
    h = h.sort_values("date").groupby("month", as_index=False).tail(1).sort_values("month").copy()
    # Lag by one calendar month, not merely previous available observation month.
    prior_month = h["month"] - 1
    h["prev_month_value"] = prior_month.map(monthly_volume)
    h["log_prev_month_value"] = np.log1p(h["prev_month_value"])
    h["years_to_maturity"] = (maturity - h["date"]).dt.days / 365.25
    h = h[(h["date"] >= pd.Timestamp(first)) & (h["date"] <= pd.Timestamp(last)) &
          (h["years_to_maturity"] > 0.25)].copy()
    return h


def extract_monthly(history: pd.DataFrame, sec: pd.Series, first: str, last: str,
                    min_months: int = 8) -> pd.DataFrame:
    """Use the last eligible daily yield and previous calendar month's traded value."""
    required = {"TRADEDATE", "COUPONPERCENT", "VALUE"}
    if history.empty or not required.issubset(history.columns):
        return pd.DataFrame()
    yield_field = _identify_yield(history)
    if yield_field is None:
        return pd.DataFrame()
    trades = _trading_rows(history)
    # Include trading rows without a valid yield in previous-month liquidity.
    monthly_volume = trades.groupby("month")["value_rub"].sum().sort_index()
    yields = _eligible_yields(trades, yield_field)
    if yields.empty or not _has_stable_terms(yields):
        return pd.DataFrame()
    maturity = pd.Timestamp(sec["MATDATE"])
    h = _observation_dates(yields, monthly_volume, maturity, first, last)
    if len(h) < min_months:
        return pd.DataFrame()
    h["secid"] = str(sec["SECID"])
    h["shortname"] = str(sec.get("SHORTNAME") or sec.get("SECNAME") or sec.SECID)
    h["isin"] = str(sec.get("ISIN") or "")
    h["matdate"] = maturity.strftime("%Y-%m-%d")
    h["yield_source"] = yield_field
    columns = ["secid", "isin", "shortname", "date", "month", "matdate", "coupon_percent",
               "years_to_maturity", "log_prev_month_value", "ytm_percent", "yield_source", "value_rub"]
    return h[columns]


