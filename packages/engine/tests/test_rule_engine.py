"""Unit tests for declarative rule engine safety, aggregation, staleness, look-ahead, and currencies."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from openmizan.models import (
    BilingualText,
    CheckStatus,
    Fact,
    FactLocator,
    ImplementationStatus,
    InstrumentFamily,
    RuleCheckDefinition,
    RuleSet,
    SafeOperator,
    SecurityIdentity,
    VerdictStatus,
)
from openmizan.rules import canonical_report_json, evaluate_ruleset

EFF_TIME = datetime(2026, 6, 15, 12, 0, tzinfo=UTC)
LOC = FactLocator(
    document_url="https://www.sec.gov/Archives/edgar/data/1/test.htm", accession="0001-26-000001"
)
HASH_A = "a" * 64


def _identity(family: InstrumentFamily = InstrumentFamily.COMMON_EQUITY) -> SecurityIdentity:
    return SecurityIdentity(
        issuer_id="us-cik:0000000001",
        instrument_id="inst-test-001",
        listing_id="list-xnas-001",
        cik="0000000001",
        name_en="Test Corp",
        mic="XNAS",
        exchange_name="Nasdaq",
        currency="USD",
        timezone="America/New_York",
        instrument_family=family,
    )


def _fact(
    key: str,
    val: Decimal | str | bool | None,
    *,
    currency: str | None = "USD",
    period_end: date = date(2026, 3, 31),
    filed_date: date = date(2026, 5, 1),
    is_verified: bool = True,
    stale_after_days: int = 450,
) -> Fact:
    return Fact(
        fact_key=key,
        value=val,
        currency=currency,
        period_end=period_end,
        filed_date=filed_date,
        known_at=datetime(filed_date.year, filed_date.month, filed_date.day, 20, 0, tzinfo=UTC),
        parser_version="1.0.0",
        locator=LOC,
        snapshot_sha256=HASH_A,
        is_verified=is_verified,
        stale_after_days=stale_after_days,
    )


def _bi(text: str) -> BilingualText:
    return BilingualText(en=text, ar=text)


def test_empty_ruleset_never_passes() -> None:
    empty = RuleSet(
        ruleset_id="empty",
        standard_name=_bi("Empty"),
        rule_version="0.0.1",
        edition="test",
        effective_from=date(2026, 1, 1),
        source_url="https://example.invalid",
        disclaimer=_bi("test"),
        checks=(),
    )
    report = evaluate_ruleset(_identity(), [], empty, EFF_TIME)
    assert report.verdict == VerdictStatus.UNSUPPORTED
    assert report.verdict != VerdictStatus.PASS
    assert "empty_or_inapplicable_ruleset" in report.verdict_reasons


def test_currency_mismatch_returns_insufficient_data() -> None:
    rs = RuleSet(
        ruleset_id="ccy-test",
        standard_name=_bi("CCY"),
        rule_version="1.0",
        edition="test",
        effective_from=date(2026, 1, 1),
        source_url="https://example.invalid",
        disclaimer=_bi("test"),
        checks=(
            RuleCheckDefinition(
                check_id="debt_ratio",
                clause_id="3/4/2",
                title=_bi("Debt"),
                source_url="https://example.invalid",
                applies_to_families=("COMMON_EQUITY",),
                required_facts=("interest_bearing_debt", "market_cap"),
                numerator_fact="interest_bearing_debt",
                denominator_fact="market_cap",
                operator=SafeOperator.RATIO_LTE,
                threshold=Decimal("0.30"),
                symbolic_formula="debt / mcap <= 0.30",
                source_requirement_note=_bi("req"),
                implementation_choice_note=_bi("choice"),
                pass_template=_bi("pass"),
                fail_template=_bi("fail"),
                unknown_template=_bi("unk"),
                stale_template=_bi("stale"),
            ),
        ),
    )
    facts = [
        _fact("interest_bearing_debt", Decimal("100"), currency="EUR"),
        _fact("market_cap", Decimal("1000"), currency="USD"),
    ]
    report = evaluate_ruleset(_identity(), facts, rs, EFF_TIME)
    assert report.verdict == VerdictStatus.INSUFFICIENT_DATA
    assert report.checks[0].reason_codes == ("currency_mismatch",)


def test_stale_fact_returns_stale() -> None:
    rs = RuleSet(
        ruleset_id="stale-test",
        standard_name=_bi("Stale"),
        rule_version="1.0",
        edition="test",
        effective_from=date(2026, 1, 1),
        source_url="https://example.invalid",
        disclaimer=_bi("test"),
        checks=(
            RuleCheckDefinition(
                check_id="act",
                clause_id="3/4/1",
                title=_bi("Activity"),
                source_url="https://example.invalid",
                applies_to_families=("COMMON_EQUITY",),
                required_facts=("primary_activity_permissible",),
                fact_key="primary_activity_permissible",
                operator=SafeOperator.IS_TRUE,
                threshold=True,
                symbolic_formula="primary_activity_permissible == true",
                stale_after_days=180,
                source_requirement_note=_bi("req"),
                implementation_choice_note=_bi("choice"),
                pass_template=_bi("pass"),
                fail_template=_bi("fail"),
                unknown_template=_bi("unk"),
                stale_template=_bi("stale"),
            ),
        ),
    )
    old_fact = _fact(
        "primary_activity_permissible", True, period_end=date(2024, 1, 1), filed_date=date(2024, 2, 1)
    )
    report = evaluate_ruleset(_identity(), [old_fact], rs, EFF_TIME)
    assert report.verdict == VerdictStatus.STALE
    assert report.checks[0].status == CheckStatus.STALE


def test_look_ahead_bias_prevented() -> None:
    rs = RuleSet(
        ruleset_id="la-test",
        standard_name=_bi("LookAhead"),
        rule_version="1.0",
        edition="test",
        effective_from=date(2026, 1, 1),
        source_url="https://example.invalid",
        disclaimer=_bi("test"),
        checks=(
            RuleCheckDefinition(
                check_id="act",
                clause_id="3/4/1",
                title=_bi("Activity"),
                source_url="https://example.invalid",
                applies_to_families=("COMMON_EQUITY",),
                required_facts=("primary_activity_permissible",),
                fact_key="primary_activity_permissible",
                operator=SafeOperator.IS_TRUE,
                threshold=True,
                symbolic_formula="primary_activity_permissible == true",
                source_requirement_note=_bi("req"),
                implementation_choice_note=_bi("choice"),
                pass_template=_bi("pass"),
                fail_template=_bi("fail"),
                unknown_template=_bi("unk"),
                stale_template=_bi("stale"),
            ),
        ),
    )
    early = _fact(
        "primary_activity_permissible", True, period_end=date(2026, 3, 31), filed_date=date(2026, 5, 1)
    )
    future_restatement = _fact(
        "primary_activity_permissible", False, period_end=date(2026, 3, 31), filed_date=date(2026, 7, 15)
    )
    report_at_t1 = evaluate_ruleset(_identity(), [early, future_restatement], rs, EFF_TIME)
    assert report_at_t1.verdict == VerdictStatus.PASS

    report_at_t2 = evaluate_ruleset(
        _identity(), [early, future_restatement], rs, datetime(2026, 8, 1, 0, 0, tzinfo=UTC)
    )
    assert report_at_t2.verdict == VerdictStatus.FAIL


def test_partial_implementation_prevents_pass() -> None:
    rs = RuleSet(
        ruleset_id="partial-test",
        standard_name=_bi("Partial"),
        rule_version="1.0",
        edition="test",
        effective_from=date(2026, 1, 1),
        source_url="https://example.invalid",
        disclaimer=_bi("test"),
        checks=(
            RuleCheckDefinition(
                check_id="charter",
                clause_id="3/4/1",
                title=_bi("Charter"),
                source_url="https://example.invalid",
                applies_to_families=("COMMON_EQUITY",),
                required_facts=("charter_ok",),
                fact_key="charter_ok",
                operator=SafeOperator.IS_TRUE,
                threshold=True,
                symbolic_formula="charter_ok == true",
                implementation_status=ImplementationStatus.PARTIAL,
                source_requirement_note=_bi("req"),
                implementation_choice_note=_bi("choice"),
                pass_template=_bi("pass"),
                fail_template=_bi("fail"),
                unknown_template=_bi("unk"),
                stale_template=_bi("stale"),
            ),
        ),
    )
    report = evaluate_ruleset(_identity(), [_fact("charter_ok", True)], rs, EFF_TIME)
    assert report.verdict == VerdictStatus.PENDING_REVIEW
    assert report.verdict != VerdictStatus.PASS


def test_byte_identical_reproducibility() -> None:
    rs = RuleSet(
        ruleset_id="repro",
        standard_name=_bi("Repro"),
        rule_version="1.0",
        edition="test",
        effective_from=date(2026, 1, 1),
        source_url="https://example.invalid",
        disclaimer=_bi("test"),
        checks=(
            RuleCheckDefinition(
                check_id="act",
                clause_id="3/4/1",
                title=_bi("Activity"),
                source_url="https://example.invalid",
                applies_to_families=("COMMON_EQUITY",),
                required_facts=("primary_activity_permissible",),
                fact_key="primary_activity_permissible",
                operator=SafeOperator.IS_TRUE,
                threshold=True,
                symbolic_formula="primary_activity_permissible == true",
                source_requirement_note=_bi("req"),
                implementation_choice_note=_bi("choice"),
                pass_template=_bi("pass"),
                fail_template=_bi("fail"),
                unknown_template=_bi("unk"),
                stale_template=_bi("stale"),
            ),
        ),
    )
    facts = [_fact("primary_activity_permissible", True)]
    r1 = evaluate_ruleset(_identity(), facts, rs, EFF_TIME)
    r2 = evaluate_ruleset(_identity(), facts, rs, EFF_TIME)
    assert r1.permanent_report_id == r2.permanent_report_id
    assert canonical_report_json(r1) == canonical_report_json(r2)
