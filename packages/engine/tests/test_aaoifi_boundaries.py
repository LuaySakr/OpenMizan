"""Exact AAOIFI Shariah Standard 21 boundary tests BEFORE rounding."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from openmizan.models import CheckStatus, Fact, FactLocator, SecurityIdentity, VerdictStatus
from openmizan.rules import evaluate_aaoifi_ss21

EFF_TIME = datetime(2026, 6, 15, 12, 0, tzinfo=UTC)
LOC = FactLocator(
    document_url="https://www.sec.gov/Archives/edgar/data/99/10k.htm", accession="0000000099-26-000001"
)
SNAP = "b" * 64


def _equity() -> SecurityIdentity:
    return SecurityIdentity(
        issuer_id="us-cik:0000000099",
        instrument_id="inst-boundary-99",
        listing_id="list-xnys-99",
        cik="0000000099",
        name_en="Boundary Test Corp",
        mic="XNYS",
        exchange_name="NYSE",
        currency="USD",
        timezone="America/New_York",
    )


def _fact(key: str, value: Decimal | bool | None, currency: str | None = "USD") -> Fact:
    return Fact(
        fact_key=key,
        value=value,
        currency=currency,
        period_end=date(2026, 3, 31),
        filed_date=date(2026, 5, 1),
        known_at=datetime(2026, 5, 1, 20, 0, tzinfo=UTC),
        parser_version="1.0.0",
        locator=LOC,
        snapshot_sha256=SNAP,
        is_verified=True,
    )


def _base_facts(
    debt: Decimal = Decimal("200000000"),
    deposits: Decimal = Decimal("100000000"),
    prohibited_income: Decimal | None = Decimal("10000000"),
    total_income: Decimal = Decimal("1000000000"),
    market_cap: Decimal = Decimal("1000000000"),
    shares: Decimal = Decimal("100000000"),
) -> list[Fact]:
    out = [
        _fact("primary_activity_permissible", True, currency=None),
        _fact("charter_prohibits_non_compliant_core", True, currency=None),
        _fact("tangible_asset_tradability_verified", True, currency=None),
        _fact("interest_bearing_debt", debt),
        _fact("interest_bearing_deposits", deposits),
        _fact("total_income", total_income),
        _fact("market_cap", market_cap),
        _fact("total_shares_outstanding", shares, currency=None),
    ]
    if prohibited_income is not None:
        out.append(_fact("prohibited_income", prohibited_income))
    return out


@pytest.mark.parametrize(
    ("debt", "expected_status", "expected_display"),
    [
        (Decimal("299999999"), CheckStatus.PASS, "30.00%"),
        (Decimal("300000000"), CheckStatus.PASS, "30.00%"),
        (Decimal("300000001"), CheckStatus.FAIL, "30.00%"),
    ],
)
def test_debt_exact_boundary_before_rounding(
    debt: Decimal, expected_status: CheckStatus, expected_display: str
) -> None:
    report = evaluate_aaoifi_ss21(_equity(), _base_facts(debt=debt), EFF_TIME)
    check = next(c for c in report.checks if c.check_id == "ss21_3_4_2_interest_bearing_debt")
    assert check.status == expected_status
    assert check.display_result == expected_display
    if expected_status == CheckStatus.FAIL:
        assert report.verdict == VerdictStatus.FAIL


@pytest.mark.parametrize(
    ("deposits", "expected_status", "expected_display"),
    [
        (Decimal("299999999"), CheckStatus.PASS, "30.00%"),
        (Decimal("300000000"), CheckStatus.PASS, "30.00%"),
        (Decimal("300000001"), CheckStatus.FAIL, "30.00%"),
    ],
)
def test_deposits_exact_boundary_separate_from_debt(
    deposits: Decimal, expected_status: CheckStatus, expected_display: str
) -> None:
    report = evaluate_aaoifi_ss21(
        _equity(),
        _base_facts(debt=Decimal("250000000"), deposits=deposits),
        EFF_TIME,
    )
    check = next(c for c in report.checks if c.check_id == "ss21_3_4_3_interest_bearing_deposits")
    assert check.status == expected_status
    assert check.display_result == expected_display
    # Ensure debt check remained independent and PASS
    debt_check = next(c for c in report.checks if c.check_id == "ss21_3_4_2_interest_bearing_debt")
    assert debt_check.status == CheckStatus.PASS


@pytest.mark.parametrize(
    ("prohibited", "expected_status", "expected_display"),
    [
        (Decimal("49999999"), CheckStatus.PASS, "5.00%"),
        (Decimal("50000000"), CheckStatus.PASS, "5.00%"),
        (Decimal("50000001"), CheckStatus.FAIL, "5.00%"),
    ],
)
def test_prohibited_income_exact_boundary_before_rounding(
    prohibited: Decimal, expected_status: CheckStatus, expected_display: str
) -> None:
    report = evaluate_aaoifi_ss21(_equity(), _base_facts(prohibited_income=prohibited), EFF_TIME)
    check = next(c for c in report.checks if c.check_id == "ss21_3_4_4_prohibited_income")
    assert check.status == expected_status
    assert check.display_result == expected_display


def test_missing_prohibited_income_is_never_zero() -> None:
    report = evaluate_aaoifi_ss21(_equity(), _base_facts(prohibited_income=None), EFF_TIME)
    check = next(c for c in report.checks if c.check_id == "ss21_3_4_4_prohibited_income")
    assert check.status == CheckStatus.INSUFFICIENT_DATA
    assert report.purification is not None
    assert report.purification.applicable is False


def test_mandatory_fail_overrides_unknowns_and_keeps_all_reasons() -> None:
    facts = [
        _fact("interest_bearing_debt", Decimal("400000000")),
        _fact("market_cap", Decimal("1000000000")),
    ]
    report = evaluate_aaoifi_ss21(_equity(), facts, EFF_TIME)
    assert report.verdict == VerdictStatus.FAIL
    assert "fail:ss21_3_4_2_interest_bearing_debt" in report.verdict_reasons
    assert "insufficient_data:ss21_3_4_3_interest_bearing_deposits" in report.verdict_reasons
    assert "insufficient_data:ss21_3_4_4_prohibited_income" in report.verdict_reasons
    assert "pending_review:ss21_3_4_1a_primary_activity" in report.verdict_reasons
    # Evidence coverage stays separate; never has a compliance percentage field
    assert not hasattr(report.coverage, "compliance_pct")
    assert report.coverage.verified_mandatory_checks == 1
    assert report.coverage.total_mandatory_checks == 6


def test_purification_exact_per_share_calculation() -> None:
    report = evaluate_aaoifi_ss21(
        _equity(),
        _base_facts(prohibited_income=Decimal("12500000"), shares=Decimal("100000000")),
        EFF_TIME,
    )
    assert report.purification is not None
    assert report.purification.applicable is True
    assert report.purification.per_share_amount == Decimal("0.125")
    assert report.purification.per_share_display == "0.125000 USD"


def test_partial_clauses_block_overall_pass_in_default_ss21() -> None:
    # Even when every fact is true and ratios pass, PARTIAL clauses 3/4/1b and 3/19 prevent PASS.
    report = evaluate_aaoifi_ss21(_equity(), _base_facts(), EFF_TIME)
    assert report.verdict == VerdictStatus.PENDING_REVIEW
    assert report.verdict != VerdictStatus.PASS
