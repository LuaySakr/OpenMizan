"""Unit tests for US universe reconciliation across venues, OTC, ticker reuse, and multi-class CIKs."""

from __future__ import annotations

from datetime import date

from openmizan.adapters.us_universe import (
    NASDAQ_TRADER_INTERNAL_RIGHTS,
    UniverseRecord,
    parse_sec_company_tickers_exchange,
    parse_sec_company_tickers_mf,
    reconcile_universe,
)
from openmizan.models import EffectiveDatedSymbol, InstrumentFamily, ListingStatus, SecurityIdentity


def test_us_universe_reconciles_all_venues_otc_reuse_and_missing_filings() -> None:
    as_of = date(2026, 12, 19)
    sec_eq = {
        "fields": ["cik", "name", "ticker", "exchange"],
        "data": [
            [320193, "Apple Inc.", "AAPL", "Nasdaq"],
            [19617, "JPMorgan Chase", "JPM", "NYSE"],
            [100001, "Alpha Small Cap", "SMLL", "NYSE American"],
            [100002, "Arca Issuer", "ARCI", "NYSE Arca"],
            [100003, "Cboe Issuer", "CBEX", "Cboe"],
            [100004, "IEX Issuer", "IEXX", "IEX"],
            [100005, "Penny OTC Co", "PNNY", "OTC"],
            [1652044, "Alphabet Class A", "GOOGL", "Nasdaq"],
            [1652044, "Alphabet Class C", "GOOG", "Nasdaq"],
            [100006, "No Filing Yet Co", "NOFL", "Nasdaq"],
        ],
    }
    sec_mf = {
        "fields": ["cik", "seriesId", "classId", "symbol"],
        "data": [[36405, "S000002848", "C000007808", "VTI"]],
    }
    records = parse_sec_company_tickers_exchange(
        sec_eq,
        as_of=as_of,
        covered_ciks={"0000320193", "0000019617", "0001652044"},
        priced_ids={"us-eq:0000320193:AAPL"},
        penny_symbols={"PNNY"},
    )
    records.extend(parse_sec_company_tickers_mf(sec_mf, as_of=as_of, covered_ciks={"0000036405"}))

    # Add historical delisted issuer reusing ticker SMLL in a prior window
    records.append(
        UniverseRecord(
            identity=SecurityIdentity(
                issuer_id="us-cik:0000999999",
                instrument_id="us-eq:0000999999:SMLL-OLD",
                listing_id="us-lst:XASE:SMLL-OLD",
                cik="0000999999",
                name_en="Old Small Cap (Delisted)",
                mic="XASE",
                exchange_name="NYSE American",
                is_otc=False,
                currency="USD",
                timezone="America/New_York",
                instrument_family=InstrumentFamily.COMMON_EQUITY,
                listing_status=ListingStatus.DELISTED,
                symbols=(
                    EffectiveDatedSymbol(
                        symbol="SMLL",
                        mic="XASE",
                        effective_from=date(2015, 1, 1),
                        effective_to=date(2020, 12, 31),
                    ),
                ),
            ),
            has_filing_coverage=False,
            has_price_coverage=False,
        )
    )

    rep = reconcile_universe(records, as_of=as_of)
    assert rep.total_records == 12
    assert rep.otc_count == 1
    assert rep.exchange_listed_count == 11
    assert rep.delisted_count == 1
    assert "0001652044" in rep.multi_class_ciks
    assert "SMLL" in rep.ticker_reuse_collisions
    assert rep.by_venue["OTCM"].is_otc is True
    assert rep.by_venue["XNAS"].uncovered_missing_filing == 1
    assert rep.by_venue["XNAS"].price_dependent_uncovered == 3
    assert NASDAQ_TRADER_INTERNAL_RIGHTS.public_redistribution_allowed is False
