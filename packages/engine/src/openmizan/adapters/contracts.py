"""Adapter protocol contracts keeping US/provider specifics out of the core domain engine."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Protocol

from openmizan.models.evidence import Fact, RightsMetadata, SourceSnapshot
from openmizan.models.identity import SecurityIdentity
from openmizan.models.report import EvaluationReport


class ExchangeAdapter(Protocol):
    """Discovers and normalizes exchange listings (distinguishing OTC vs exchange)."""

    mic: str
    exchange_name: str
    rights: RightsMetadata

    def list_securities(self, as_of: date) -> list[SecurityIdentity]: ...


class RegulatorAdapter(Protocol):
    """Fetches and caches primary regulatory filings and metadata snapshots."""

    jurisdiction: str
    rights: RightsMetadata

    def fetch_submissions(self, entity_id: str) -> SourceSnapshot: ...

    def extract_facts(
        self,
        identity: SecurityIdentity,
        effective_time: datetime,
    ) -> list[Fact]: ...


class TaxonomyAdapter(Protocol):
    """Maps regulator taxonomy concepts (e.g., US-GAAP, IFRS) to canonical domain fact keys."""

    taxonomy_name: str
    mapping_version: str

    def map_concept(self, concept: str) -> str | None: ...


class CalendarAdapter(Protocol):
    """Defines exchange timezone, trading day checks, and fiscal staleness windows."""

    timezone: str

    def is_trading_day(self, day: date) -> bool: ...

    def previous_trading_day(self, day: date) -> date: ...


class CurrencyAdapter(Protocol):
    """Converts dated monetary values with verified rights and attribution."""

    base_currency: str
    rights: RightsMetadata

    def convert(
        self,
        amount: Decimal,
        from_currency: str,
        to_currency: str,
        as_of: date,
    ) -> tuple[Decimal, date, str] | None: ...


class MarketDataAdapter(Protocol):
    """Provides dated security prices with explicit rights, delay, and live/manual labeling."""

    rights: RightsMetadata

    def get_price(self, instrument_id: str, as_of: date) -> tuple[Decimal, str, date] | None: ...


class InstrumentMethodologyAdapter(Protocol):
    """Evaluates an instrument under a specific versioned methodology without blending."""

    ruleset_id: str
    rule_version: str

    def evaluate(
        self,
        identity: SecurityIdentity,
        facts: list[Fact],
        effective_time: datetime,
    ) -> EvaluationReport: ...
