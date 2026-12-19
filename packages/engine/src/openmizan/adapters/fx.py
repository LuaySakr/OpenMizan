"""Public-domain FX adapters (Federal Reserve H.10 and ECB eurofxref) using exact Decimal math."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from defusedxml import ElementTree as DefusedET

from openmizan.models.evidence import RightsMetadata

FED_H10_RIGHTS = RightsMetadata(
    provider="Board of Governors of the Federal Reserve System (H.10)",
    license="U.S. Government Work (17 U.S.C. § 105, Public Domain)",
    delay_seconds=86400,
    attribution="Source: Federal Reserve H.10 Foreign Exchange Rates",
    retention_permitted=True,
    public_redistribution_allowed=True,
    is_live=False,
    fixture_only=False,
)

ECB_EUROFXREF_RIGHTS = RightsMetadata(
    provider="European Central Bank (eurofxref)",
    license="ESCB Policy of Free Access and Free Reuse (unmodified, attribution required)",
    delay_seconds=86400,
    attribution="Source: ECB statistics",
    retention_permitted=True,
    public_redistribution_allowed=True,
    is_live=False,
    fixture_only=False,
)


def _lookup_rate_with_carry(
    rates_by_date: dict[date, dict[str, Decimal]],
    as_of: date,
    max_carry_days: int,
) -> tuple[date, dict[str, Decimal]] | None:
    """Carry forward last published business-day rate bounded by max_carry_days (default 5)."""
    eligible = [d for d in rates_by_date if d <= as_of and (as_of - d).days <= max_carry_days]
    if not eligible:
        return None
    best = max(eligible)
    return best, rates_by_date[best]


class FedH10FxAdapter:
    """CurrencyAdapter backed by Federal Reserve H.10 USD-quoted rates (rates = units per 1 USD)."""

    base_currency = "USD"
    rights = FED_H10_RIGHTS

    def __init__(
        self,
        rates_by_date: dict[date, dict[str, Decimal]],
        max_carry_days: int = 5,
    ) -> None:
        self._rates = {d: {k.upper(): v for k, v in table.items()} for d, table in rates_by_date.items()}
        self._max_carry_days = max_carry_days

    def convert(
        self,
        amount: Decimal,
        from_currency: str,
        to_currency: str,
        as_of: date,
    ) -> tuple[Decimal, date, str] | None:
        src = from_currency.upper()
        dst = to_currency.upper()
        if src == dst:
            return amount, as_of, self.rights.attribution

        hit = _lookup_rate_with_carry(self._rates, as_of, self._max_carry_days)
        if hit is None:
            return None
        rate_date, table = hit
        if src == "USD":
            usd_amount = amount
        elif src in table and table[src] > Decimal("0"):
            usd_amount = amount / table[src]
        else:
            return None

        if dst == "USD":
            return usd_amount, rate_date, self.rights.attribution
        if dst in table and table[dst] > Decimal("0"):
            return usd_amount * table[dst], rate_date, self.rights.attribution
        return None


def parse_ecb_eurofxref_xml(xml_bytes: bytes) -> dict[date, dict[str, Decimal]]:
    """Parse unmodified ECB eurofxref XML safely with defusedxml (rates = units per 1 EUR)."""
    root = DefusedET.fromstring(xml_bytes)
    rates: dict[date, dict[str, Decimal]] = {}
    for cube in root.iter():
        if not cube.tag.endswith("Cube"):
            continue
        t = cube.attrib.get("time")
        if not t:
            continue
        d = date.fromisoformat(t)
        day_table: dict[str, Decimal] = {"EUR": Decimal("1")}
        for child in cube:
            ccy = child.attrib.get("currency")
            rate = child.attrib.get("rate")
            if ccy and rate:
                day_table[ccy.upper()] = Decimal(rate)
        rates[d] = day_table
    return rates


class EcbEuroFxRefAdapter:
    """CurrencyAdapter backed by unmodified ECB eurofxref rates with mandatory attribution."""

    base_currency = "EUR"
    rights = ECB_EUROFXREF_RIGHTS

    def __init__(
        self,
        rates_by_date: dict[date, dict[str, Decimal]],
        max_carry_days: int = 5,
    ) -> None:
        self._rates = {d: {k.upper(): v for k, v in table.items()} for d, table in rates_by_date.items()}
        self._max_carry_days = max_carry_days

    @classmethod
    def from_xml(cls, xml_bytes: bytes, max_carry_days: int = 5) -> EcbEuroFxRefAdapter:
        return cls(parse_ecb_eurofxref_xml(xml_bytes), max_carry_days=max_carry_days)

    def convert(
        self,
        amount: Decimal,
        from_currency: str,
        to_currency: str,
        as_of: date,
    ) -> tuple[Decimal, date, str] | None:
        src = from_currency.upper()
        dst = to_currency.upper()
        if src == dst:
            return amount, as_of, self.rights.attribution

        hit = _lookup_rate_with_carry(self._rates, as_of, self._max_carry_days)
        if hit is None:
            return None
        rate_date, table = hit
        if src == "EUR":
            eur_amount = amount
        elif src in table and table[src] > Decimal("0"):
            eur_amount = amount / table[src]
        else:
            return None

        if dst == "EUR":
            return eur_amount, rate_date, self.rights.attribution
        if dst in table and table[dst] > Decimal("0"):
            return eur_amount * table[dst], rate_date, self.rights.attribution
        return None
