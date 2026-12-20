"""Market data adapters strictly honoring redistribution rights and manual local price labeling."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from openmizan.models.evidence import Fact, FactLocator, RightsMetadata

MANUAL_PRICE_RIGHTS = RightsMetadata(
    provider="Local User Input",
    license="User-supplied local input (not redistributed as live market data)",
    delay_seconds=0,
    attribution="User-supplied local dated price — not a live market feed",
    retention_permitted=False,
    public_redistribution_allowed=False,
    is_live=False,
    fixture_only=False,
)

FIXTURE_PRICE_RIGHTS = RightsMetadata(
    provider="Offline Test Fixture",
    license="Project-authored synthetic fixture",
    delay_seconds=0,
    attribution="Sample fixture price — NOT a live market price",
    retention_permitted=True,
    public_redistribution_allowed=True,
    is_live=False,
    fixture_only=True,
)


class ManualPriceAdapter:
    """Visibly labeled dated local share price adapter for non-licensed environments."""

    rights = MANUAL_PRICE_RIGHTS

    def __init__(self, prices: dict[str, tuple[Decimal, date]] | None = None) -> None:
        self._prices: dict[str, tuple[Decimal, date]] = dict(prices or {})

    def set_price(self, instrument_id: str, price: Decimal, as_of: date) -> None:
        if price <= Decimal("0"):
            raise ValueError("Manual price must be strictly positive.")
        self._prices[instrument_id] = (price, as_of)

    def get_price(self, instrument_id: str, as_of: date) -> tuple[Decimal, str, date] | None:
        entry = self._prices.get(instrument_id)
        if entry is None:
            return None
        price, price_date = entry
        if price_date > as_of:
            return None
        return price, "USD", price_date


def build_market_cap_fact(
    price: Decimal,
    price_date: date,
    currency: str,
    shares: Decimal,
    shares_fact: Fact,
    *,
    is_manual: bool = True,
    source_is_live: bool = False,
) -> Fact:
    """Compute dated market_cap = price * shares with full provenance and non-live labeling."""
    if price <= Decimal("0") or shares <= Decimal("0"):
        raise ValueError("Price and shares must both be strictly positive.")
    mcap = price * shares
    shares_fmt = f"{shares.normalize():,f}"
    mcap_fmt = f"{mcap.normalize():,f}"
    shares_src = (
        f"{shares_fact.locator.filing_form or 'SEC'} "
        f"{shares_fact.locator.accession or ''} "
        f"(period end {shares_fact.period_end.isoformat()})"
    ).strip()
    label = (
        f"User-supplied local dated price ({price} {currency} on {price_date.isoformat()}) "
        f"* {shares_fmt} shares from {shares_src} = {mcap_fmt} {currency} "
        "-- NOT a live market feed."
        if is_manual
        else (
            f"Dated price ({price} {currency} on {price_date.isoformat()}) "
            f"* {shares_fmt} shares from {shares_src} = {mcap_fmt} {currency}."
        )
    )
    label_ar = (
        f"سعر سهم محلي مؤرَّخ أدخله المستخدم ({price} {currency} بتاريخ {price_date.isoformat()}) "
        f"* {shares_fmt} سهم من {shares_src} = {mcap_fmt} {currency} "
        "— ليس تغذية سوقية حيّة."
        if is_manual
        else (
            f"سعر مؤرَّخ ({price} {currency} بتاريخ {price_date.isoformat()}) "
            f"* {shares_fmt} سهم من {shares_src} = {mcap_fmt} {currency}."
        )
    )
    return Fact(
        fact_key="market_cap",
        value=mcap,
        original_value=f"{price} * {shares}",
        currency=currency,
        unit=currency,
        period_end=price_date,
        filed_date=price_date,
        known_at=datetime(price_date.year, price_date.month, price_date.day, 21, 0, tzinfo=UTC),
        normalization_note=label,
        normalization_note_ar=label_ar,
        parser_version=shares_fact.parser_version,
        locator=FactLocator(
            document_url="local://manual-price-input" if is_manual else shares_fact.locator.document_url,
            accession=shares_fact.locator.accession,
            filing_form="MANUAL_PRICE" if is_manual else shares_fact.locator.filing_form,
            section=label,
            xbrl_concept=shares_fact.locator.xbrl_concept,
            unit=currency,
        ),
        snapshot_sha256=shares_fact.snapshot_sha256,
        is_verified=True,
        source_is_live=source_is_live,
    )


class RightsGatedMarketDataAdapter:
    """Refuses live external price fetches unless an explicit commercial license flag is verified."""

    def __init__(self, provider_name: str, redistribution_license_verified: bool = False) -> None:
        self.provider_name = provider_name
        self.redistribution_license_verified = redistribution_license_verified
        self.rights = RightsMetadata(
            provider=provider_name,
            license="Commercial license required for public redistribution",
            delay_seconds=86400,
            attribution=f"Source: {provider_name}",
            retention_permitted=redistribution_license_verified,
            public_redistribution_allowed=redistribution_license_verified,
            is_live=redistribution_license_verified,
            fixture_only=False,
        )

    def get_price(self, instrument_id: str, as_of: date) -> tuple[Decimal, str, date] | None:
        if not self.redistribution_license_verified:
            raise PermissionError(
                f"Live market data fetch from '{self.provider_name}' blocked: "
                "public redistribution license not verified. Use ManualPriceAdapter locally."
            )
        return None
