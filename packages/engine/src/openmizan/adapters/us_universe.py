"""US universe reconciliation across exchanges + OTC, separating CIK from listings and ticker reuse."""

from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict

from openmizan.models.evidence import RightsMetadata
from openmizan.models.identity import (
    EffectiveDatedSymbol,
    InstrumentFamily,
    ListingStatus,
    SecurityIdentity,
)

SEC_UNIVERSE_RIGHTS = RightsMetadata(
    provider="U.S. SEC EDGAR (company_tickers_exchange.json & company_tickers_mf.json)",
    license="U.S. Government Work (17 U.S.C. § 105, Public Domain)",
    delay_seconds=86400,
    attribution="Source: U.S. SEC EDGAR",
    retention_permitted=True,
    public_redistribution_allowed=True,
    is_live=False,
    fixture_only=False,
)

NASDAQ_TRADER_INTERNAL_RIGHTS = RightsMetadata(
    provider="Nasdaq Trader Symbol Directory",
    license="INTERNAL_RECONCILIATION_ONLY (proprietary — no raw public redistribution without license)",
    delay_seconds=86400,
    attribution="Internal reconciliation only",
    retention_permitted=True,
    public_redistribution_allowed=False,
    is_live=False,
    fixture_only=False,
)

EXCHANGE_MIC_MAP: dict[str, tuple[str, str, bool]] = {
    "NASDAQ": ("XNAS", "Nasdaq", False),
    "NASDAQ STOCK MARKET": ("XNAS", "Nasdaq", False),
    "NYSE": ("XNYS", "New York Stock Exchange", False),
    "NYSE AMERICAN": ("XASE", "NYSE American", False),
    "NYSE ARCA": ("ARCX", "NYSE Arca", False),
    "CBOE": ("BATS", "Cboe BZX", False),
    "BATS": ("BATS", "Cboe BZX", False),
    "IEX": ("IEXG", "Investors Exchange", False),
    "OTC": ("OTCM", "OTC Markets", True),
    "OTCM": ("OTCM", "OTC Markets", True),
    "PINK": ("OTCM", "OTC Markets", True),
}


class UniverseRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    identity: SecurityIdentity
    has_filing_coverage: bool
    has_price_coverage: bool
    is_stale: bool = False
    is_unresolved: bool = False
    is_penny_or_small_cap: bool = False


class VenueCoverageCount(BaseModel):
    model_config = ConfigDict(frozen=True)

    mic: str
    is_otc: bool
    total: int
    covered: int
    uncovered_missing_filing: int
    stale: int
    unresolved: int
    price_dependent_uncovered: int
    by_family: dict[str, int]


class UniverseReconciliationReport(BaseModel):
    model_config = ConfigDict(frozen=True)

    as_of: date
    total_records: int
    exchange_listed_count: int
    otc_count: int
    delisted_count: int
    by_venue: dict[str, VenueCoverageCount]
    by_family: dict[str, int]
    ticker_reuse_collisions: tuple[str, ...]
    multi_class_ciks: tuple[str, ...]
    sources_used: tuple[str, ...]


def resolve_mic(raw_exchange: str | None) -> tuple[str, str, bool]:
    key = (raw_exchange or "OTC").strip().upper()
    if key in EXCHANGE_MIC_MAP:
        return EXCHANGE_MIC_MAP[key]
    if "OTC" in key or "PINK" in key:
        return ("OTCM", raw_exchange or "OTC Markets", True)
    if "ARCA" in key:
        return ("ARCX", raw_exchange or "NYSE Arca", False)
    if "AMERICAN" in key or "AMEX" in key:
        return ("XASE", raw_exchange or "NYSE American", False)
    if "CBOE" in key or "BATS" in key:
        return ("BATS", raw_exchange or "Cboe BZX", False)
    if "NASDAQ" in key:
        return ("XNAS", raw_exchange or "Nasdaq", False)
    if "NYSE" in key:
        return ("XNYS", raw_exchange or "NYSE", False)
    return ("OTCM", raw_exchange or "Unclassified / OTC", True)


def parse_sec_company_tickers_exchange(
    payload: dict[str, Any],
    *,
    as_of: date,
    covered_ciks: set[str] | None = None,
    priced_ids: set[str] | None = None,
    stale_ids: set[str] | None = None,
    penny_symbols: set[str] | None = None,
) -> list[UniverseRecord]:
    """Parse SEC company_tickers_exchange.json WITHOUT silently dropping missing-filing tickers."""
    fields: list[str] = list(payload.get("fields", []))
    rows: list[list[Any]] = list(payload.get("data", []))
    idx_cik = fields.index("cik")
    idx_name = fields.index("name")
    idx_ticker = fields.index("ticker")
    idx_exchange = fields.index("exchange")

    records: list[UniverseRecord] = []
    for row in rows:
        cik10 = str(row[idx_cik]).zfill(10)
        name = str(row[idx_name])
        ticker = str(row[idx_ticker]).strip().upper()
        raw_exch = row[idx_exchange]
        mic, exch_name, is_otc = resolve_mic(str(raw_exch) if raw_exch is not None else None)
        inst_id = f"us-eq:{cik10}:{ticker}"
        share_class_id = f"us-cls:{cik10}:{ticker}"
        ident = SecurityIdentity(
            issuer_id=f"us-cik:{cik10}",
            instrument_id=inst_id,
            share_class_id=share_class_id,
            listing_id=f"us-lst:{mic}:{ticker}",
            cik=cik10,
            name_en=name,
            mic=mic,
            exchange_name=exch_name,
            is_otc=is_otc,
            currency="USD",
            timezone="America/New_York",
            instrument_family=InstrumentFamily.COMMON_EQUITY,
            listing_status=ListingStatus.ACTIVE,
            symbols=(EffectiveDatedSymbol(symbol=ticker, mic=mic, effective_from=as_of),),
        )
        records.append(
            UniverseRecord(
                identity=ident,
                has_filing_coverage=(cik10 in (covered_ciks or set())),
                has_price_coverage=(inst_id in (priced_ids or set())),
                is_stale=(inst_id in (stale_ids or set())),
                is_unresolved=(raw_exch is None or not ticker),
                is_penny_or_small_cap=(ticker in (penny_symbols or set())),
            )
        )
    return records


def parse_sec_company_tickers_mf(
    payload: dict[str, Any],
    *,
    as_of: date,
    covered_ciks: set[str] | None = None,
) -> list[UniverseRecord]:
    """Parse SEC company_tickers_mf.json preserving separate CIK, seriesId, classId, and ticker."""
    fields: list[str] = list(payload.get("fields", []))
    rows: list[list[Any]] = list(payload.get("data", []))
    idx_cik = fields.index("cik")
    idx_series = fields.index("seriesId")
    idx_class = fields.index("classId")
    idx_symbol = fields.index("symbol")

    records: list[UniverseRecord] = []
    for row in rows:
        cik10 = str(row[idx_cik]).zfill(10)
        series_id = str(row[idx_series])
        class_id = str(row[idx_class])
        symbol = str(row[idx_symbol]).strip().upper()
        inst_id = f"us-mf:{cik10}:{series_id}:{class_id}"
        ident = SecurityIdentity(
            issuer_id=f"us-cik:{cik10}",
            instrument_id=inst_id,
            share_class_id=class_id,
            listing_id=f"us-lst:ARCX:{symbol or class_id}",
            cik=cik10,
            name_en=f"Fund {series_id} Class {class_id}",
            mic="ARCX",
            exchange_name="NYSE Arca / Fund Registry",
            is_otc=False,
            currency="USD",
            timezone="America/New_York",
            instrument_family=InstrumentFamily.ETF if len(symbol) <= 4 else InstrumentFamily.MUTUAL_FUND,
            listing_status=ListingStatus.ACTIVE,
            symbols=(
                (EffectiveDatedSymbol(symbol=symbol, mic="ARCX", effective_from=as_of),) if symbol else ()
            ),
        )
        records.append(
            UniverseRecord(
                identity=ident,
                has_filing_coverage=(cik10 in (covered_ciks or set())),
                has_price_coverage=False,
            )
        )
    return records


def reconcile_universe(
    records: list[UniverseRecord],
    *,
    as_of: date,
    sources_used: tuple[str, ...] = ("sec:company_tickers_exchange.json", "sec:company_tickers_mf.json"),
) -> UniverseReconciliationReport:
    """Reconcile all records reporting explicit venue, family, OTC, missing-filing, and reuse counts."""
    by_venue_raw: dict[str, list[UniverseRecord]] = {}
    by_family: dict[str, int] = {}
    symbol_to_issuers: dict[str, set[str]] = {}
    cik_to_instruments: dict[str, set[str]] = {}
    otc_count = 0
    exch_count = 0
    delisted_count = 0

    for rec in records:
        ident = rec.identity
        by_venue_raw.setdefault(ident.mic, []).append(rec)
        fam = ident.instrument_family.value
        by_family[fam] = by_family.get(fam, 0) + 1
        if ident.listing_status == ListingStatus.DELISTED:
            delisted_count += 1
        if ident.is_otc:
            otc_count += 1
        else:
            exch_count += 1
        if ident.cik:
            cik_to_instruments.setdefault(ident.cik, set()).add(ident.instrument_id)
        for sym in ident.symbols:
            symbol_to_issuers.setdefault(sym.symbol, set()).add(ident.issuer_id)

    venue_summary: dict[str, VenueCoverageCount] = {}
    for mic in sorted(by_venue_raw.keys()):
        group = by_venue_raw[mic]
        fam_counts: dict[str, int] = {}
        for rec in group:
            f = rec.identity.instrument_family.value
            fam_counts[f] = fam_counts.get(f, 0) + 1
        venue_summary[mic] = VenueCoverageCount(
            mic=mic,
            is_otc=all(r.identity.is_otc for r in group),
            total=len(group),
            covered=sum(1 for r in group if r.has_filing_coverage and not r.is_stale and not r.is_unresolved),
            uncovered_missing_filing=sum(1 for r in group if not r.has_filing_coverage),
            stale=sum(1 for r in group if r.is_stale),
            unresolved=sum(1 for r in group if r.is_unresolved),
            price_dependent_uncovered=sum(1 for r in group if not r.has_price_coverage),
            by_family=dict(sorted(fam_counts.items())),
        )

    ticker_collisions = tuple(sorted(s for s, issuers in symbol_to_issuers.items() if len(issuers) > 1))
    multi_class_ciks = tuple(sorted(c for c, insts in cik_to_instruments.items() if len(insts) > 1))

    return UniverseReconciliationReport(
        as_of=as_of,
        total_records=len(records),
        exchange_listed_count=exch_count,
        otc_count=otc_count,
        delisted_count=delisted_count,
        by_venue=venue_summary,
        by_family=dict(sorted(by_family.items())),
        ticker_reuse_collisions=ticker_collisions,
        multi_class_ciks=multi_class_ciks,
        sources_used=sources_used,
    )
