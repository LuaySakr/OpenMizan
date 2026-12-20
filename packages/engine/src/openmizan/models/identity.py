"""Stable security identity, effective-dated symbols, and corporate action models."""

from __future__ import annotations

from datetime import date
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class InstrumentFamily(StrEnum):
    COMMON_EQUITY = "COMMON_EQUITY"
    PREFERRED_SHARE = "PREFERRED_SHARE"
    ADR = "ADR"
    REIT = "REIT"
    ETF = "ETF"
    MUTUAL_FUND = "MUTUAL_FUND"
    CLOSED_END_FUND = "CLOSED_END_FUND"
    CONVENTIONAL_BOND = "CONVENTIONAL_BOND"
    SUKUK = "SUKUK"
    ETN = "ETN"
    OPTION = "OPTION"
    FUTURE = "FUTURE"
    WARRANT = "WARRANT"
    RIGHT = "RIGHT"
    UNIT = "UNIT"
    LEVERAGED_INVERSE_ETF = "LEVERAGED_INVERSE_ETF"
    OTHER_EXCHANGE_TRADED = "OTHER_EXCHANGE_TRADED"


class CorporateActionType(StrEnum):
    SPLIT = "SPLIT"
    REVERSE_SPLIT = "REVERSE_SPLIT"
    TICKER_CHANGE = "TICKER_CHANGE"
    DELISTING = "DELISTING"
    MERGER = "MERGER"
    SPINOFF = "SPINOFF"


class ListingStatus(StrEnum):
    ACTIVE = "ACTIVE"
    DELISTED = "DELISTED"
    SUSPENDED = "SUSPENDED"
    PENDING = "PENDING"


class EffectiveDatedSymbol(BaseModel):
    model_config = ConfigDict(frozen=True)

    symbol: str = Field(min_length=1)
    mic: str = Field(min_length=4, max_length=4)
    effective_from: date
    effective_to: date | None = None

    def is_active_on(self, as_of: date) -> bool:
        if as_of < self.effective_from:
            return False
        return self.effective_to is None or as_of <= self.effective_to


class CorporateAction(BaseModel):
    model_config = ConfigDict(frozen=True)

    action_id: str
    action_type: CorporateActionType
    effective_date: date
    ratio: str | None = None
    description: str


class SecurityIdentity(BaseModel):
    model_config = ConfigDict(frozen=True)

    issuer_id: str = Field(description="Stable issuer ID (e.g., us-cik:0000320193)")
    instrument_id: str = Field(description="Stable instrument ID independent of ticker reuse")
    share_class_id: str | None = None
    listing_id: str = Field(description="Stable venue-level listing ID")
    cik: str | None = None
    name_en: str
    name_ar: str | None = None
    mic: str = Field(min_length=4, max_length=4)
    exchange_name: str
    is_otc: bool = False
    currency: str = Field(min_length=3, max_length=3)
    timezone: str
    instrument_family: InstrumentFamily = InstrumentFamily.COMMON_EQUITY
    listing_status: ListingStatus = ListingStatus.ACTIVE
    symbols: tuple[EffectiveDatedSymbol, ...] = ()
    corporate_actions: tuple[CorporateAction, ...] = ()
    sic_code: str | None = None
    country_of_incorporation: str | None = None
    sic_description: str | None = None
    fiscal_year_end: str | None = None
    entity_type: str | None = None
    sec_filings_url: str | None = None
    latest_annual_filing_url: str | None = None
    latest_annual_filing_date: date | None = None

    def active_symbol(self, as_of: date) -> str | None:
        for entry in self.symbols:
            if entry.is_active_on(as_of):
                return entry.symbol
        return None
