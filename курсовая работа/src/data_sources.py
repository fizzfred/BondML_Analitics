"""Compatibility imports for the former flat market-data module."""
from services.market_data.infrastructure.official_sources import (
    CBR_URL, MOEX, iss_pages, load_bond_history, load_key_rate, load_moex_registry, make_session, parse_cbr_html,
)
