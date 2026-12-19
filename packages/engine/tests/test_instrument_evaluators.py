"""Tests covering all 17 exchange-traded instrument families and structural-first ordering."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from openmizan.instruments.registry import INSTRUMENT_COVERAGE_REGISTRY, evaluate_instrument
from openmizan.models import CheckStatus, Fact, FactLocator, InstrumentFamily, SecurityIdentity, VerdictStatus

EFF_TIME = datetime(2026, 12, 19, 0, 0, tzinfo=UTC)


def _ident(fam: InstrumentFamily) -> SecurityIdentity:
    return SecurityIdentity(
        issuer_id="us-cik:0000000777",
        instrument_id=f"inst-{fam.value.lower()}",
        listing_id=f"list-{fam.value.lower()}",
        cik="0000000777",
        name_en=f"Test {fam.value}",
        mic="XNYS",
        exchange_name="NYSE",
        currency="USD",
        timezone="America/New_York",
        instrument_family=fam,
    )


def test_registry_covers_all_17_families() -> None:
    assert set(INSTRUMENT_COVERAGE_REGISTRY.keys()) == set(InstrumentFamily)
    assert len(INSTRUMENT_COVERAGE_REGISTRY) == 17


@pytest.mark.parametrize(
    "fam",
    [
        InstrumentFamily.PREFERRED_SHARE,
        InstrumentFamily.CONVENTIONAL_BOND,
        InstrumentFamily.LEVERAGED_INVERSE_ETF,
        InstrumentFamily.ETN,
        InstrumentFamily.OPTION,
        InstrumentFamily.FUTURE,
    ],
)
def test_structural_fail_families_fail_before_ratios(fam: InstrumentFamily) -> None:
    report = evaluate_instrument(_ident(fam), [], EFF_TIME)
    assert report.verdict == VerdictStatus.FAIL
    assert len(report.checks) == 1
    assert report.checks[0].status == CheckStatus.FAIL


@pytest.mark.parametrize(
    "fam",
    [
        InstrumentFamily.WARRANT,
        InstrumentFamily.RIGHT,
        InstrumentFamily.SUKUK,
        InstrumentFamily.OTHER_EXCHANGE_TRADED,
    ],
)
def test_unsupported_families_explain_gap_and_never_pass(fam: InstrumentFamily) -> None:
    report = evaluate_instrument(_ident(fam), [], EFF_TIME)
    assert report.verdict == VerdictStatus.UNSUPPORTED
    assert report.checks[0].status == CheckStatus.UNSUPPORTED
    assert len(report.checks[0].plain_rationale.en) > 20
    assert len(report.checks[0].plain_rationale.ar) > 15


def test_adr_reit_and_unit_composite_checks() -> None:
    # ADR without depositary linkage surfaces INSUFFICIENT_DATA check
    adr_missing = evaluate_instrument(_ident(InstrumentFamily.ADR), [], EFF_TIME)
    assert any(
        c.check_id == "adr_depositary_linkage" and c.status == CheckStatus.INSUFFICIENT_DATA
        for c in adr_missing.checks
    )

    # ADR with depositary linkage passes linkage check
    adr_linked = evaluate_instrument(
        _ident(InstrumentFamily.ADR),
        [],
        EFF_TIME,
        adr_depositary_ratio=Decimal("2"),
        adr_underlying_id="uk-xlon:GB000123",
    )
    assert any(
        c.check_id == "adr_depositary_linkage" and c.status == CheckStatus.PASS for c in adr_linked.checks
    )

    # REIT with non-compliant mortgage focus -> FAIL
    reit_fact = Fact(
        fact_key="reit_real_estate_primary",
        value=False,
        period_end=date(2026, 9, 30),
        filed_date=date(2026, 11, 1),
        known_at=EFF_TIME,
        parser_version="1.0.0",
        locator=FactLocator(document_url="https://example.invalid/reit.htm"),
        snapshot_sha256="e" * 64,
        is_verified=True,
    )
    reit_report = evaluate_instrument(_ident(InstrumentFamily.REIT), [reit_fact], EFF_TIME)
    assert reit_report.verdict == VerdictStatus.FAIL

    # UNIT bundling equity + unsupported warrant -> cannot PASS
    unit_report = evaluate_instrument(
        _ident(InstrumentFamily.UNIT),
        [],
        EFF_TIME,
        unit_components=(InstrumentFamily.COMMON_EQUITY, InstrumentFamily.WARRANT),
    )
    assert any(
        c.check_id == "unit_component_decomposition" and c.status == CheckStatus.UNSUPPORTED
        for c in unit_report.checks
    )
    assert unit_report.verdict != VerdictStatus.PASS
