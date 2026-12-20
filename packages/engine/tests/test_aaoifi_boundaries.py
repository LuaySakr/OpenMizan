"""Exact AAOIFI Shariah Standard 21 boundary tests BEFORE rounding."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from openmizan.adapters.corrections import (
    EvidenceCorrection,
    apply_corrections_to_facts,
    load_corrections_dir,
)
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


@pytest.mark.parametrize(
    ("upper", "lower", "expected_status", "expected_reason"),
    [
        (Decimal("300000000"), None, CheckStatus.PASS, "within_threshold_upper_bound"),
        (Decimal("300000001"), None, CheckStatus.INSUFFICIENT_DATA, "unverified_partial_numerator"),
        (
            Decimal("300000000"),
            Decimal("100000000"),
            CheckStatus.PASS,
            "within_threshold_upper_bound",
        ),
        (
            Decimal("300000001"),
            Decimal("100000000"),
            CheckStatus.INSUFFICIENT_DATA,
            "unverified_partial_numerator",
        ),
        (
            Decimal("400000000"),
            Decimal("300000001"),
            CheckStatus.FAIL,
            "lower_bound_threshold_exceeded",
        ),
    ],
)
def test_deposits_upper_bound_exact_boundaries(
    upper: Decimal,
    lower: Decimal | None,
    expected_status: CheckStatus,
    expected_reason: str,
) -> None:
    facts = [
        _fact("market_cap", Decimal("1000000000")),
        _fact("interest_bearing_deposits_upper_bound", upper),
    ]
    if lower is not None:
        facts.append(_fact("interest_bearing_deposits", lower).model_copy(update={"is_verified": False}))
    report = evaluate_aaoifi_ss21(_equity(), facts, EFF_TIME)
    dep = next(c for c in report.checks if c.check_id == "ss21_3_4_3_interest_bearing_deposits")
    assert dep.status == expected_status
    assert dep.reason_codes == (expected_reason,)


def test_audited_corrections_unlock_overall_pass_and_purification(tmp_path: Path) -> None:
    ident = _equity()
    # Unverified 8-K SIC cue has a newer period_end than the audited correction effective_from,
    # while reviewed_at is later than the 8-K filing date -> audited correction takes precedence.
    older_unverified_cue = Fact(
        fact_key="primary_activity_permissible",
        value=True,
        currency=None,
        period_end=date(2026, 6, 1),
        filed_date=date(2026, 6, 1),
        known_at=datetime(2026, 6, 1, 21, 0, tzinfo=UTC),
        parser_version="1.0.0",
        locator=LOC,
        snapshot_sha256=SNAP,
        is_verified=False,
    )
    base = [
        older_unverified_cue,
        _fact("interest_bearing_debt", Decimal("25000000")),
        _fact("interest_bearing_deposits_upper_bound", Decimal("40000000")),
        _fact("total_income", Decimal("1000000000")),
        _fact("market_cap", Decimal("1000000000")),
        _fact("total_shares_outstanding", Decimal("100000000"), currency=None),
    ]

    def _corr(cid: str, key: str, val: Decimal | bool, ccy: str | None = None) -> EvidenceCorrection:
        return EvidenceCorrection(
            correction_id=cid,
            target_instrument_id=ident.instrument_id,
            target_fact_key=key,
            effective_from=date(2026, 5, 1),
            reviewed_at=date(2026, 6, 10),
            provenance_url="https://www.sec.gov/Archives/edgar/data/99/10k.htm",
            provenance_locator="Verified Item 1 / Note 4 / Charter",
            rationale_en="Independently verified against primary audited filing and charter.",
            rationale_ar="تم التحقق المستقل من التقرير المدقق والنظام الأساسي للشركة.",
            submitted_by="analyst-one",
            reviewed_by="reviewer-two",
            pr_url="https://github.com/LuaySakr/OpenMizan/pull/100",
            verified_value=val,
            currency=ccy,
        )

    corrections = [
        _corr("corr-act-1", "primary_activity_permissible", True),
        _corr("corr-charter-1", "charter_prohibits_non_compliant_core", True),
        _corr("corr-trad-1", "tangible_asset_tradability_verified", True),
        _corr("corr-proh-1", "prohibited_income", Decimal("12500000"), "USD"),
    ]
    # Ensure load_corrections_dir loads valid JSON and ignores schema.json + subdirectories
    (tmp_path / "schema.json").write_text('{"$schema": "ignored"}', encoding="utf-8")
    (tmp_path / "examples").mkdir()
    (tmp_path / "examples" / "ignored.json").write_text("{}", encoding="utf-8")
    for c in corrections:
        (tmp_path / f"{c.correction_id}.json").write_text(c.model_dump_json(), encoding="utf-8")
    loaded = load_corrections_dir(tmp_path)
    assert len(loaded) == 4

    final_facts = apply_corrections_to_facts(base, loaded, ident.instrument_id, EFF_TIME)
    report = evaluate_aaoifi_ss21(ident, final_facts, EFF_TIME)
    assert report.verdict == VerdictStatus.PASS
    assert report.verdict_reasons == ("all_mandatory_checks_passed",)
    by_id = {c.check_id: c for c in report.checks}
    assert by_id["ss21_3_4_1b_charter_condition"].reason_codes == ("verified_by_audited_correction",)
    assert by_id["ss21_3_19_tradability_assets"].reason_codes == ("verified_by_audited_correction",)
    assert by_id["ss21_3_4_3_interest_bearing_deposits"].reason_codes == ("within_threshold_upper_bound",)
    assert report.purification is not None
    assert report.purification.applicable is True
    assert report.purification.per_share_display == "0.125000 USD"
