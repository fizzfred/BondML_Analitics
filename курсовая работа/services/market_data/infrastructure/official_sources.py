"""Public-source downloaders. No invented market observations or silent fallback data."""
from __future__ import annotations

import re
import time
import logging
from datetime import datetime
from typing import Optional

import pandas as pd
import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

LOG = logging.getLogger(__name__)
MOEX = "https://iss.moex.com/iss"
CBR_URL = "https://www.cbr.ru/hd_base/KeyRate/"


def make_session() -> requests.Session:
    session = requests.Session()
    session.headers.update({"User-Agent": "BondML-StudentResearch/1.0 (educational; public ISS endpoints)", "Accept": "application/json,text/html"})
    retry = Retry(total=4, connect=4, read=4, backoff_factor=1.0,
                  status_forcelist=[429, 500, 502, 503, 504],
                  respect_retry_after_header=True)
    adapter = HTTPAdapter(max_retries=retry, pool_connections=8, pool_maxsize=8)
    session.mount("https://", adapter)
    return session


def _get_iss(session: requests.Session, path: str, params: dict) -> dict:
    url = f"{MOEX}/{path.lstrip('/')}"
    try:
        response = session.get(url, params=params, timeout=(12, 45))
        response.raise_for_status()
        obj = response.json()
        if not isinstance(obj, dict):
            raise ValueError(f"MOEX returned unexpected JSON at {response.url}")
        return obj
    except (requests.RequestException, ValueError) as exc:
        raise RuntimeError(f"MOEX ISS request failed: {url}; {exc}") from exc


def iss_pages(session, path: str, block: str, params: Optional[dict] = None,
              max_pages: int = 80, pause: float = 0.12) -> pd.DataFrame:
    """Fetch with start=0,100,... until empty page. Doesn't assume a particular page size."""
    params = dict(params or {})
    params.update({"iss.only": block, "iss.meta": "off"})
    records, columns = [], None
    seen_first = set()
    offset = 0
    for page in range(max_pages):
        params["start"] = offset
        obj = _get_iss(session, path, params)
        content = obj.get(block)
        if not isinstance(content, dict) or "columns" not in content or "data" not in content:
            raise RuntimeError(f"MOEX missing block {block!r} in {path} (page {page})")
        if columns is None:
            columns = content["columns"]
        elif columns != content["columns"]:
            raise RuntimeError(f"MOEX changed the schema while paginating {path}")
        rows = content["data"]
        if not rows:
            break
        marker = tuple(str(v) for v in rows[0])
        if marker in seen_first:
            raise RuntimeError(f"Repeated MOEX ISS page for {path}; pagination not supported")
        seen_first.add(marker)
        records.extend(rows)
        offset += len(rows)
        if pause:
            time.sleep(pause)
    else:
        raise RuntimeError(f"MOEX pagination cap exceeded: {path} (max_pages={max_pages})")
    return pd.DataFrame.from_records(records, columns=columns or [])


def load_moex_registry(session: requests.Session) -> pd.DataFrame:
    path = "engines/stock/markets/bonds/boards/TQCB/securities.json"
    response = _get_iss(
        session,
        path,
        {
            "iss.only": "securities",
            "iss.meta": "off"
        }
    )

    block = response["securities"]

    table = pd.DataFrame(
        block["data"],
        columns=block["columns"]
    )

    required = {"SECID", "MATDATE", "COUPONPERCENT"}
    missing = required - set(table.columns)
    if missing:
        raise RuntimeError(f"MOEX securities lacks required fields: {sorted(missing)}; available: {table.columns.tolist()}")
    if table.empty:
        raise RuntimeError("MOEX returned zero corporate bonds (TQCB)")
    LOG.info("MOEX registry: %d entries", len(table))
    LOG.debug("MOEX registry columns: %s", ", ".join(table.columns))
    return table


def load_bond_history(session: requests.Session, secid: str, start: str, end: str) -> pd.DataFrame:
    path = f"history/engines/stock/markets/bonds/boards/TQCB/securities/{secid}.json"
    return iss_pages(session, path, "history", {"from": start, "till": end}, max_pages=120)


def parse_cbr_html(html: str) -> pd.DataFrame:
    """Parse the official table with DD.MM.YYYY and a single interest-rate column."""
    soup = BeautifulSoup(html, "html.parser")
    found = []
    for table in soup.find_all("table"):
        result = []
        for tr in table.find_all("tr"):
            cols = [c.get_text(" ", strip=True).replace("\xa0", " ") for c in tr.find_all(["td", "th"], recursive=False)]
            if len(cols) < 2:
                continue
            date_str = cols[0].strip()
            if not re.fullmatch(r"\d{2}\.\d{2}\.\d{4}", date_str):
                continue
            rate_str = cols[1].strip().replace(" ", "").replace("%", "").replace(",", ".")
            if not re.fullmatch(r"\d+(?:\.\d+)?", rate_str):
                continue
            date = pd.to_datetime(date_str, format="%d.%m.%Y", errors="coerce")
            rate = float(rate_str)
            if pd.notna(date) and 0 <= rate < 100:
                result.append({"effective_date": date, "key_rate": rate})
        if len(result) > len(found):
            found = result
    if not found:
        raise ValueError("Couldn't find the key-rate history table on CBR HTML page. Check its markup / CSV fallback.")
    frame = pd.DataFrame(found).drop_duplicates("effective_date").sort_values("effective_date")
    return frame.reset_index(drop=True)


def load_key_rate(session: requests.Session, start: str, end: str,
                  csv_fallback: Optional[str] = None) -> pd.DataFrame:
    """Return date from which the rate applied, and % p.a. No guessed values."""
    # Start slightly before first bond observation for correct as-of matches.
    start_str = pd.Timestamp(start).strftime("%d.%m.%Y")
    end_str = pd.Timestamp(end).strftime("%d.%m.%Y")
    try:
        response = session.get(CBR_URL, params={"UniDbQuery.Posted": "True",
                                                "UniDbQuery.From": start_str,
                                                "UniDbQuery.To": end_str}, timeout=(12, 45))
        response.raise_for_status()
        frame = parse_cbr_html(response.text)
        if frame["effective_date"].min() > pd.Timestamp(start) + pd.Timedelta(days=15):
            raise RuntimeError("CBR rate series doesn't start near beginning of requested period")
        LOG.info("CBR rates: %s dated records (%s to %s)", len(frame),
                 frame.effective_date.min().date(), frame.effective_date.max().date())
        return frame
    except (requests.RequestException, ValueError, RuntimeError) as exc:
        if not csv_fallback:
            raise RuntimeError(
                "CBR key-rate data not available; check www.cbr.ru or provide a real "
                "data/cbr_key_rate.csv with columns effective_date,key_rate. "
                f"Details: {exc}") from exc
        LOG.warning("CBR download failed (%s). Using user-supplied CSV %s", exc, csv_fallback)
        rates = pd.read_csv(csv_fallback)
        for name in ("effective_date", "key_rate"):
            if name not in rates.columns:
                raise ValueError(f"CSV fallback missing column {name}")
        rates["effective_date"] = pd.to_datetime(rates["effective_date"], errors="coerce")
        rates["key_rate"] = pd.to_numeric(rates["key_rate"], errors="coerce")
        rates = rates.dropna(subset=["effective_date", "key_rate"]).sort_values("effective_date")
        if rates.empty or rates["effective_date"].min() > pd.Timestamp(start) + pd.Timedelta(days=15):
            raise RuntimeError("Fallback CSV has no valid rate history for requested period")
        return rates.reset_index(drop=True)
