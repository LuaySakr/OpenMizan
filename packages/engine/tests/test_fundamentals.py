"""Tests for fundamental edge cases (loss, pre-rev, neg-equity, dilution, REIT, Fund)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from openmizan.fundamentals import compute_fundamentals
from openmizan.models import InstrumentFamily, SecurityIdentity


def _ident(fam: InstrumentFamily = InstrumentFamily.COMMON_EQUITY) -> SecurityIdentity:
    return SecurityIdentity(
        issuer_id="us-cik:0000000011",
        instrument_id="inst-fund-11",
        listing_id="us-lst:XNAS:F11",
        cik="0000000011",
        name_en="Fundamentals Co",
        mic="XNAS",
        exchange_name="Nasdaq",
        currency="USD",
        timezone="America/New_York",
        instrument_family=fam,
    )


def test_loss_pre_revenue_negative_equity_and_high_dilution() -> None:
    res = compute_fundamentals(
        _ident(),
        as_of=date(2026, 12, 19),
        revenue=Decimal("0"),
        net_income=Decimal("-50"),
        operating_income=Decimal("-40"),
        stockholders_equity=Decimal("-100"),
        basic_shares=Decimal("100"),
        diluted_shares=Decimal("125"),
        price=Decimal("10"),
    )
    assert res.is_loss_making is True
    assert res.is_pre_revenue is True
    assert res.has_negative_equity is True
    assert res.has_high_dilution is True

    by_k = {m.metric_key: m for m in res.metrics}
    assert by_k["pe_ratio"].value is None and by_k["pe_ratio"].not_meaningful_reason is not None
    assert by_k["pb_ratio"].value is None and by_k["pb_ratio"].not_meaningful_reason is not None
    assert by_k["ps_ratio"].value is None and by_k["ps_ratio"].not_meaningful_reason is not None
    assert by_k["roe"].value is None and by_k["operating_margin"].value is None


def test_reit_ffo_affo_and_fund_nav_premium_discount() -> None:
    reit = compute_fundamentals(
        _ident(InstrumentFamily.REIT),
        as_of=date(2026, 12, 19),
        net_income=Decimal("100"),
        depreciation_amortization=Decimal("40"),
        reit_gains_on_sales=Decimal("10"),
        reit_maintenance_capex=Decimal("15"),
        diluted_shares=Decimal("10"),
        price=Decimal("26"),
    )
    assert reit.reit_metrics is not None
    assert reit.reit_metrics.ffo == Decimal("130")
    assert reit.reit_metrics.affo == Decimal("115")
    assert reit.reit_metrics.p_ffo == Decimal("2")

    fund = compute_fundamentals(
        _ident(InstrumentFamily.ETF),
        as_of=date(2026, 12, 19),
        price=Decimal("102"),
        fund_nav_per_share=Decimal("100"),
        fund_expense_ratio_pct=Decimal("0.03"),
    )
    assert fund.fund_metrics is not None
    assert fund.fund_metrics.premium_discount_pct == Decimal("2")
    assert fund.fund_metrics.expense_ratio_pct == Decimal("0.03")
