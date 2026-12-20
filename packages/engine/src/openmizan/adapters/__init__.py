"""Adapter exports."""

from openmizan.adapters.corrections import EvidenceCorrection, load_corrections_dir
from openmizan.adapters.http_client import DEFAULT_MAX_BYTES, SafeHttpClient
from openmizan.adapters.market_data import (
    FIXTURE_PRICE_RIGHTS,
    MANUAL_PRICE_RIGHTS,
    ManualPriceAdapter,
    RightsGatedMarketDataAdapter,
    build_market_cap_fact,
)
from openmizan.adapters.sec_edgar import (
    SEC_PUBLIC_DOMAIN_RIGHTS,
    SecEdgarAdapter,
    build_edgar_filing_url,
    derive_discrete_quarters,
    extract_facts_from_companyfacts,
    locate_keyword_cues,
    normalize_cik,
    parse_submissions_identity,
)

__all__ = [
    "DEFAULT_MAX_BYTES",
    "FIXTURE_PRICE_RIGHTS",
    "MANUAL_PRICE_RIGHTS",
    "SEC_PUBLIC_DOMAIN_RIGHTS",
    "EvidenceCorrection",
    "ManualPriceAdapter",
    "RightsGatedMarketDataAdapter",
    "SafeHttpClient",
    "SecEdgarAdapter",
    "build_edgar_filing_url",
    "build_market_cap_fact",
    "derive_discrete_quarters",
    "extract_facts_from_companyfacts",
    "load_corrections_dir",
    "locate_keyword_cues",
    "normalize_cik",
    "parse_submissions_identity",
]
