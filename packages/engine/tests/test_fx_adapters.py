"""Tests for Federal Reserve H.10 and ECB eurofxref FX adapters."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from openmizan.adapters.fx import EcbEuroFxRefAdapter, FedH10FxAdapter

SAMPLE_ECB_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01" xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref">
  <Cube>
    <Cube time="2026-12-18">
      <Cube currency="USD" rate="1.10"/>
      <Cube currency="GBP" rate="0.88"/>
    </Cube>
  </Cube>
</gesmes:Envelope>
"""


def test_ecb_adapter_enforces_attribution_and_exact_cross_rate() -> None:
    adapter = EcbEuroFxRefAdapter.from_xml(SAMPLE_ECB_XML, max_carry_days=5)
    assert adapter.rights.attribution == "Source: ECB statistics"
    assert adapter.rights.public_redistribution_allowed is True

    # Weekend carry-forward (Sat 2026-12-19 uses Fri 2026-12-18 rate)
    res = adapter.convert(Decimal("88"), "GBP", "USD", date(2026, 12, 19))
    assert res is not None
    converted, rate_date, attribution = res
    assert converted == Decimal("110")
    assert rate_date == date(2026, 12, 18)
    assert attribution == "Source: ECB statistics"

    # Beyond 5-day carry bound -> None (never fabricates stale FX rate)
    assert adapter.convert(Decimal("88"), "GBP", "USD", date(2026, 12, 30)) is None


def test_fed_h10_adapter_conversion() -> None:
    adapter = FedH10FxAdapter({date(2026, 12, 18): {"EUR": Decimal("0.90"), "GBP": Decimal("0.80")}})
    res = adapter.convert(Decimal("90"), "EUR", "USD", date(2026, 12, 18))
    assert res is not None
    converted, rate_date, attribution = res
    assert converted == Decimal("100")
    assert rate_date == date(2026, 12, 18)
    assert "Federal Reserve H.10" in attribution
