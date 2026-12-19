"""International non-US adapter demonstration fixture (UK LSE / IFRS / GBP).

CLEARLY TAGGED DEMONSTRATION_FIXTURE_ONLY — does NOT claim live UK market coverage.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import ClassVar

from openmizan.adapters.contracts import (
    CalendarAdapter,
    CurrencyAdapter,
    ExchangeAdapter,
    InstrumentMethodologyAdapter,
    MarketDataAdapter,
    RegulatorAdapter,
    TaxonomyAdapter,
)
from openmizan.models.evidence import Fact, FactLocator, RightsMetadata, SourceSnapshot
from openmizan.models.identity import EffectiveDatedSymbol, InstrumentFamily, SecurityIdentity
from openmizan.models.report import EvaluationReport
from openmizan.rules.aaoifi_ss21 import evaluate_aaoifi_ss21
from openmizan.versions import PARSER_VERSION

FIXTURE_PATH = (
    Path(__file__).resolve().parents[5] / "data" / "fixtures" / "intl_uk_lse" / "uk_lse_fixture.json"
)


def load_uk_fixture_manifest() -> dict[str, str]:
    """Load the UK LSE / IFRS / GBP demonstration fixture manifest."""
    raw = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("uk_lse_fixture.json must contain a JSON object.")
    return {str(k): str(v) for k, v in raw.items()}


UK_FIXTURE_RIGHTS = RightsMetadata(
    provider="OpenMizan Non-US Demonstration Fixture (UK LSE / IFRS)",
    license="DEMONSTRATION_FIXTURE_ONLY",
    delay_seconds=0,
    attribution="DEMONSTRATION_FIXTURE_ONLY — no live UK coverage claimed",
    retention_permitted=True,
    public_redistribution_allowed=True,
    is_live=False,
    fixture_only=True,
)


class UkLseExchangeAdapter:
    mic = "XLON"
    exchange_name = "London Stock Exchange (Demo Fixture)"
    rights = UK_FIXTURE_RIGHTS

    def list_securities(self, as_of: date) -> list[SecurityIdentity]:
        manifest = load_uk_fixture_manifest()
        return [
            SecurityIdentity(
                issuer_id=manifest["issuer_id"],
                instrument_id=manifest["instrument_id"],
                listing_id=f"uk-lst:{manifest['mic']}:{manifest['symbol']}",
                cik=None,
                name_en="Demo UK Holdings plc (Fixture)",
                mic=manifest["mic"],
                exchange_name="London Stock Exchange (Demo Fixture)",
                is_otc=False,
                currency=manifest["currency"],
                timezone=manifest["timezone"],
                instrument_family=InstrumentFamily.COMMON_EQUITY,
                symbols=(
                    EffectiveDatedSymbol(
                        symbol=manifest["symbol"],
                        mic=manifest["mic"],
                        effective_from=date(2020, 1, 1),
                    ),
                ),
                country_of_incorporation="GB",
            )
        ]


class IfrsTaxonomyAdapter:
    taxonomy_name = "ifrs-full"
    mapping_version = "ifrs-demo-2026.1"

    _MAP: ClassVar[dict[str, str]] = {
        "Borrowings": "interest_bearing_debt",
        "Revenue": "total_income",
        "CashAndCashEquivalents": "cash_and_equivalents_unverified_split",
        "FinanceIncome": "interest_income",
    }

    def map_concept(self, concept: str) -> str | None:
        return self._MAP.get(concept)


class UkCalendarAdapter:
    timezone = "Europe/London"

    def is_trading_day(self, day: date) -> bool:
        return day.weekday() < 5

    def previous_trading_day(self, day: date) -> date:
        cur = day
        while not self.is_trading_day(cur):
            cur -= timedelta(days=1)
        return cur


class UkGbpCurrencyAdapter:
    base_currency = "GBP"
    rights = UK_FIXTURE_RIGHTS

    def convert(
        self,
        amount: Decimal,
        from_currency: str,
        to_currency: str,
        as_of: date,
    ) -> tuple[Decimal, date, str] | None:
        if from_currency.upper() == to_currency.upper():
            return amount, as_of, self.rights.attribution
        if from_currency.upper() == "GBP" and to_currency.upper() == "USD":
            return amount * Decimal("1.25"), as_of, self.rights.attribution
        return None


class UkFixtureMarketDataAdapter:
    rights = UK_FIXTURE_RIGHTS

    def get_price(self, instrument_id: str, as_of: date) -> tuple[Decimal, str, date] | None:
        if instrument_id == "uk-xlon:GB000DEMO001":
            return Decimal("10.00"), "GBP", as_of
        return None


class UkFcaRegulatorAdapter:
    jurisdiction = "GB"
    rights = UK_FIXTURE_RIGHTS

    def fetch_submissions(self, entity_id: str) -> SourceSnapshot:
        return SourceSnapshot(
            snapshot_id=f"uk-demo-{entity_id}",
            url=f"https://example.invalid/uk-demo/{entity_id}",
            fetched_at=datetime(2026, 12, 19, 0, 0),
            sha256="d" * 64,
            byte_length=0,
            rights=self.rights,
        )

    def extract_facts(
        self,
        identity: SecurityIdentity,
        effective_time: datetime,
    ) -> list[Fact]:
        loc = FactLocator(
            document_url="https://example.invalid/uk-demo/annual-report",
            filing_form="UK_AR_DEMO_FIXTURE",
            xbrl_concept="ifrs-full:Borrowings",
        )
        return [
            Fact(
                fact_key="interest_bearing_debt",
                value=Decimal("20000000"),
                currency="GBP",
                period_end=date(2026, 6, 30),
                filed_date=date(2026, 9, 15),
                known_at=effective_time,
                parser_version=PARSER_VERSION,
                locator=loc,
                snapshot_sha256="d" * 64,
                is_verified=True,
                source_is_live=False,
            ),
            Fact(
                fact_key="market_cap",
                value=Decimal("100000000"),
                currency="GBP",
                period_end=date(2026, 12, 18),
                filed_date=date(2026, 12, 18),
                known_at=effective_time,
                parser_version=PARSER_VERSION,
                locator=loc,
                snapshot_sha256="d" * 64,
                is_verified=True,
                source_is_live=False,
            ),
        ]


class Ss21MethodologyAdapter:
    ruleset_id = "aaoifi-ss21"
    rule_version = "aaoifi-ss21-2026.1"

    def evaluate(
        self,
        identity: SecurityIdentity,
        facts: list[Fact],
        effective_time: datetime,
    ) -> EvaluationReport:
        return evaluate_aaoifi_ss21(
            identity,
            facts,
            effective_time,
            data_origin="DEMONSTRATION_FIXTURE_ONLY",
        )


def assert_uk_adapters_conform_to_protocols() -> None:
    """Statically (mypy --strict) and at runtime verify all 7 adapter protocol contracts."""
    _exchange: ExchangeAdapter = UkLseExchangeAdapter()
    _regulator: RegulatorAdapter = UkFcaRegulatorAdapter()
    _taxonomy: TaxonomyAdapter = IfrsTaxonomyAdapter()
    _calendar: CalendarAdapter = UkCalendarAdapter()
    _currency: CurrencyAdapter = UkGbpCurrencyAdapter()
    _market: MarketDataAdapter = UkFixtureMarketDataAdapter()
    _methodology: InstrumentMethodologyAdapter = Ss21MethodologyAdapter()
    assert _exchange.mic == "XLON"
    assert _regulator.jurisdiction == "GB"
    assert _taxonomy.taxonomy_name == "ifrs-full"
    assert _calendar.timezone == "Europe/London"
    assert _currency.base_currency == "GBP"
    assert _market.rights.fixture_only is True
    assert _methodology.ruleset_id == "aaoifi-ss21"
