"""Tests for hand-calculated FCFF DCF, comps, invalid DCF, eligibility gate, and verdict invariance."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest

from openmizan.fundamentals import compute_comparable_multiples, compute_fcff_dcf, evaluate_valuation
from openmizan.models import InstrumentFamily, SecurityIdentity
from openmizan.models.fundamentals import (
    ConditionalRangeBand,
    DcfAssumptions,
    PeerCompany,
    ValuationEligibilityStatus,
)
from openmizan.rules import canonical_report_json, evaluate_aaoifi_ss21

VAL_FIXTURES = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "valuation"
Q6 = Decimal("0.000001")


def _q6(val: Decimal) -> Decimal:
    return val.quantize(Q6, rounding=ROUND_HALF_UP)


def test_hand_calculated_dcf_fixtures_exact_to_6_decimals() -> None:
    data = json.loads((VAL_FIXTURES / "hand_calculated_dcf.json").read_text(encoding="utf-8"))
    for case in data["cases"]:
        res = compute_fcff_dcf(
            DcfAssumptions(
                scenario_name=case["name"],
                currency=case["currency"],
                base_fcff=Decimal(case["base_fcff"]),
                projected_growth_rates=tuple(Decimal(g) for g in case["projected_growth_rates"]),
                wacc=Decimal(case["wacc"]),
                terminal_growth=Decimal(case["terminal_growth"]),
                total_debt=Decimal(case["total_debt"]),
                preferred_stock=Decimal(case["preferred_stock"]),
                minority_interest=Decimal(case["minority_interest"]),
                cash_and_equivalents=Decimal(case["cash_and_equivalents"]),
                diluted_shares=Decimal(case["diluted_shares"]),
            )
        )
        assert _q6(sum(res.pv_fcffs, Decimal("0"))) == Decimal(case["expected_sum_pv_fcff"])
        assert _q6(res.pv_terminal_value) == Decimal(case["expected_pv_terminal_value"])
        assert _q6(res.enterprise_value) == Decimal(case["expected_enterprise_value"])
        assert _q6(res.equity_value) == Decimal(case["expected_equity_value"])
        assert _q6(res.value_per_share) == Decimal(case["expected_value_per_share"])


def test_hand_calculated_comparable_multiples() -> None:
    fx = json.loads((VAL_FIXTURES / "hand_calculated_multiples.json").read_text(encoding="utf-8"))
    res = compute_comparable_multiples(
        target_sector=fx["target_sector"],
        target_currency=fx["target_currency"],
        peers=tuple(
            PeerCompany(
                ticker=p["ticker"],
                sector=p["sector"],
                currency=p["currency"],
                ev_ebitda=Decimal(p["ev_ebitda"]),
                pe_ratio=Decimal(p["pe_ratio"]),
                ev_sales=Decimal(p["ev_sales"]),
            )
            for p in fx["peers"]
        ),
        ebitda=Decimal(fx["ebitda"]),
        net_income=Decimal(fx["net_income"]),
        revenue=Decimal(fx["revenue"]),
        total_debt=Decimal(fx["total_debt"]),
        cash=Decimal(fx["cash"]),
        diluted_shares=Decimal(fx["diluted_shares"]),
    )
    assert res.status == "COMPUTED"
    assert res.peer_count_included == fx["expected_peer_count_included"]
    assert list(res.excluded_peers) == fx["expected_excluded"]
    assert res.implied_value_per_share_ev_ebitda == Decimal(fx["expected_implied_ev_ebitda_vps"])
    assert res.implied_value_per_share_pe == Decimal(fx["expected_implied_pe_vps"])
    assert res.implied_value_per_share_ev_sales == Decimal(fx["expected_implied_ev_sales_vps"])


def test_invalid_dcf_and_ineligible_fund_and_bank_rejected() -> None:
    with pytest.raises(ValueError, match="strictly greater than terminal growth"):
        compute_fcff_dcf(
            DcfAssumptions(
                scenario_name="bad",
                currency="USD",
                base_fcff=Decimal("100"),
                projected_growth_rates=(Decimal("0.05"),),
                wacc=Decimal("0.03"),
                terminal_growth=Decimal("0.03"),
                diluted_shares=Decimal("10"),
            )
        )

    bank = SecurityIdentity(
        issuer_id="us-cik:0000019617",
        instrument_id="us-eq:0000019617:JPM",
        listing_id="us-lst:XNYS:JPM",
        cik="0000019617",
        name_en="Bank Co",
        mic="XNYS",
        exchange_name="NYSE",
        currency="USD",
        timezone="America/New_York",
        sic_code="6021",
    )
    etf = bank.model_copy(update={"instrument_family": InstrumentFamily.ETF, "sic_code": None})
    assert evaluate_valuation(bank).eligibility == ValuationEligibilityStatus.METRICS_ONLY
    assert evaluate_valuation(etf).eligibility == ValuationEligibilityStatus.METRICS_ONLY


def test_conditional_range_and_verdict_invariance() -> None:
    ident = SecurityIdentity(
        issuer_id="us-cik:0000000099",
        instrument_id="inst-val-99",
        listing_id="us-lst:XNAS:V99",
        cik="0000000099",
        name_en="Operating Co",
        mic="XNAS",
        exchange_name="Nasdaq",
        currency="USD",
        timezone="America/New_York",
    )
    eff = datetime(2026, 12, 19, tzinfo=UTC)
    before = canonical_report_json(evaluate_aaoifi_ss21(ident, [], eff))
    bear = DcfAssumptions(
        scenario_name="bear",
        currency="USD",
        base_fcff=Decimal("100"),
        projected_growth_rates=(Decimal("0.05"),) * 5,
        wacc=Decimal("0.12"),
        terminal_growth=Decimal("0.02"),
        diluted_shares=Decimal("100"),
    )
    bull = bear.model_copy(update={"scenario_name": "bull", "wacc": Decimal("0.09")})
    val_rep = evaluate_valuation(ident, scenarios=(bear, bull), dated_price=Decimal("5.00"))
    assert val_rep.eligibility == ValuationEligibilityStatus.ELIGIBLE
    assert val_rep.conditional_band == ConditionalRangeBand.BELOW_ESTIMATED_RANGE
    assert len(val_rep.sensitivity_matrix) == 25
    # Valuation changes cannot alter Shariah report
    after = canonical_report_json(evaluate_aaoifi_ss21(ident, [], eff))
    assert before == after
