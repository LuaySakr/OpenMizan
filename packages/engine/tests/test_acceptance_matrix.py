"""End-to-end acceptance matrix verifying Execution Order #4 invariants & base-verdict isolation."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from openmizan.adapters.corrections import EvidenceCorrection, apply_corrections_to_facts
from openmizan.adapters.fx import EcbEuroFxRefAdapter
from openmizan.adapters.us_universe import UniverseRecord, reconcile_universe
from openmizan.fundamentals import compute_fcff_dcf, evaluate_valuation
from openmizan.instruments.fund import evaluate_fund
from openmizan.models import (
    CheckStatus,
    EffectiveDatedSymbol,
    Fact,
    FactLocator,
    InstrumentFamily,
    SecurityIdentity,
    VerdictStatus,
)
from openmizan.models.fundamentals import DcfAssumptions, ValuationEligibilityStatus
from openmizan.models.instruments import NportFilingSummary, NportHolding
from openmizan.models.preferences import (
    CountryExclusionRule,
    CountryRelationshipType,
    PersonalPreferences,
)
from openmizan.preferences import evaluate_personal_fit
from openmizan.rules import canonical_report_json, evaluate_aaoifi_ss21

EFF = datetime(2026, 12, 19, 0, 0, tzinfo=UTC)
LOC = FactLocator(document_url="https://example.invalid/doc.htm", accession="0001-26-000001")


def _eq(inst_id: str = "inst-acc-1") -> SecurityIdentity:
    return SecurityIdentity(
        issuer_id="us-cik:0000000042",
        instrument_id=inst_id,
        listing_id="us-lst:XNAS:ACC",
        cik="0000000042",
        name_en="Acceptance Corp",
        mic="XNAS",
        exchange_name="Nasdaq",
        currency="USD",
        timezone="America/New_York",
        symbols=(EffectiveDatedSymbol(symbol="ACC", mic="XNAS", effective_from=date(2020, 1, 1)),),
    )


def _fact(k: str, v: Decimal | bool, ccy: str | None = "USD", pend: date = date(2026, 9, 30)) -> Fact:
    return Fact(
        fact_key=k,
        value=v,
        currency=ccy,
        period_end=pend,
        filed_date=date(2026, 11, 1),
        known_at=EFF,
        parser_version="1.0.0",
        locator=LOC,
        snapshot_sha256="c" * 64,
        is_verified=True,
    )


def test_acceptance_matrix_base_verdict_invariance_and_edge_cases() -> None:
    ident = _eq()
    base_facts = [
        _fact("interest_bearing_debt", Decimal("300000000")),
        _fact("interest_bearing_deposits", Decimal("300000001")),  # exact +1 unit -> FAIL
        _fact("prohibited_income", Decimal("50000000")),
        _fact("total_income", Decimal("1000000000")),
        _fact("market_cap", Decimal("1000000000")),
    ]
    r1 = evaluate_aaoifi_ss21(ident, base_facts, EFF)
    r2 = evaluate_aaoifi_ss21(ident, list(reversed(base_facts)), EFF)
    assert canonical_report_json(r1) == canonical_report_json(r2)
    assert r1.verdict == VerdictStatus.FAIL
    by_id = {c.check_id: c for c in r1.checks}
    assert by_id["ss21_3_4_2_interest_bearing_debt"].status == CheckStatus.PASS
    assert by_id["ss21_3_4_3_interest_bearing_deposits"].status == CheckStatus.FAIL
    assert by_id["ss21_3_4_4_prohibited_income"].status == CheckStatus.PASS

    # Mixed currency without FX -> INSUFFICIENT_DATA
    mixed = evaluate_aaoifi_ss21(
        ident,
        [
            _fact("interest_bearing_debt", Decimal("100"), ccy="EUR"),
            _fact("market_cap", Decimal("1000"), ccy="USD"),
        ],
        EFF,
    )
    assert mixed.checks[2].reason_codes == ("currency_mismatch",)

    # Mixed currency WITH ECB FX adapter -> succeeds deterministically with mandatory attribution
    fx = EcbEuroFxRefAdapter({date(2026, 12, 18): {"USD": Decimal("1.10"), "EUR": Decimal("1")}})
    conv = fx.convert(Decimal("100"), "EUR", "USD", date(2026, 12, 18))
    assert conv is not None
    assert conv[0] == Decimal("110")
    assert "Source: ECB statistics" in conv[2]

    # Exact thresholds + 1 unit either side (debt 30%, deposits 30%, prohibited income 5%)
    debt_fail = evaluate_aaoifi_ss21(
        ident,
        [
            _fact("interest_bearing_debt", Decimal("300000001")),
            _fact("interest_bearing_deposits", Decimal("300000000")),
            _fact("prohibited_income", Decimal("50000000")),
            _fact("total_income", Decimal("1000000000")),
            _fact("market_cap", Decimal("1000000000")),
        ],
        EFF,
    )
    df_by_id = {c.check_id: c for c in debt_fail.checks}
    assert df_by_id["ss21_3_4_2_interest_bearing_debt"].status == CheckStatus.FAIL
    assert df_by_id["ss21_3_4_3_interest_bearing_deposits"].status == CheckStatus.PASS
    assert df_by_id["ss21_3_4_4_prohibited_income"].status == CheckStatus.PASS

    income_fail = evaluate_aaoifi_ss21(
        ident,
        [
            _fact("interest_bearing_debt", Decimal("300000000")),
            _fact("interest_bearing_deposits", Decimal("300000000")),
            _fact("prohibited_income", Decimal("50000001")),
            _fact("total_income", Decimal("1000000000")),
            _fact("market_cap", Decimal("1000000000")),
        ],
        EFF,
    )
    if_by_id = {c.check_id: c for c in income_fail.checks}
    assert if_by_id["ss21_3_4_4_prohibited_income"].status == CheckStatus.FAIL

    # Missing facts -> PENDING_REVIEW / INSUFFICIENT_DATA
    missing_rep = evaluate_aaoifi_ss21(ident, [], EFF)
    assert missing_rep.verdict == VerdictStatus.PENDING_REVIEW
    assert missing_rep.coverage.unresolved_checks > 0

    # Duplicate filings / repeated identical facts produce byte-identical report
    dup_rep = evaluate_aaoifi_ss21(ident, base_facts + base_facts, EFF)
    assert canonical_report_json(dup_rep) == canonical_report_json(r1)

    # Stale fact -> STALE
    stale_rep = evaluate_aaoifi_ss21(
        ident,
        [
            _fact("interest_bearing_debt", Decimal("100"), pend=date(2023, 1, 1)),
            _fact("market_cap", Decimal("1000")),
        ],
        EFF,
    )
    assert stale_rep.verdict == VerdictStatus.STALE

    # Audited correction supersession & historical as-of replay invariance
    corr_old = EvidenceCorrection(
        correction_id="corr-001",
        target_instrument_id=ident.instrument_id,
        target_fact_key="interest_bearing_deposits",
        effective_from=date(2026, 12, 10),
        provenance_url="https://example.invalid/correction-1",
        provenance_locator="Note 12",
        rationale_en="Verified deposit reclassification from footnote 12.",
        rationale_ar="إعادة تصنيف الودائع بناءً على الإيضاح ١٢.",
        submitted_by="analyst-a",
        reviewed_by="reviewer-b",
        reviewed_at=date(2026, 12, 12),
        pr_url="https://github.com/LuaySakr/OpenMizan/pull/999",
        verified_value=Decimal("250000000"),
        currency="USD",
    )
    corr_new = corr_old.model_copy(
        update={
            "correction_id": "corr-002",
            "supersedes_correction_id": "corr-001",
            "effective_from": date(2026, 12, 15),
            "reviewed_at": date(2026, 12, 15),
            "verified_value": Decimal("200000000"),
        }
    )
    before_corr_facts = apply_corrections_to_facts(
        base_facts, [corr_old, corr_new], ident.instrument_id, datetime(2026, 12, 11, tzinfo=UTC)
    )
    after_corr_facts = apply_corrections_to_facts(base_facts, [corr_old, corr_new], ident.instrument_id, EFF)
    assert len(before_corr_facts) == len(base_facts)
    assert any(f.correction_id == "corr-002" for f in after_corr_facts)
    assert all(f.correction_id != "corr-001" for f in after_corr_facts)
    # Base fact list was never mutated
    assert all(f.correction_id is None for f in base_facts)

    # Fund un-normalized residual (65% covered, 35% unreported residual preserved)
    fund_id = ident.model_copy(
        update={"instrument_id": "inst-etf-res", "instrument_family": InstrumentFamily.ETF}
    )
    nport = NportFilingSummary(
        fund_id="etf-res-1",
        reg_name="Residual Demo Trust",
        reg_cik="0000000077",
        series_name="Residual Demo ETF",
        series_id="S000000077",
        class_ids=("C000000077",),
        report_period_date=date(2026, 9, 30),
        total_assets=Decimal("1000"),
        total_liabilities=Decimal("0"),
        net_assets=Decimal("1000"),
        total_borrowings=Decimal("0"),
        cash_not_reported_in_c_or_d=Decimal("0"),
        borrowers=(),
        aggregate_lent_value=Decimal("0"),
        holdings=(
            NportHolding(
                name="Alpha Corp",
                title="Common",
                cusip="AAA111111",
                val_usd=Decimal("650"),
                pct_val=Decimal("65"),
            ),
        ),
        source_url="https://example.invalid/nport.xml",
        snapshot_sha256="e" * 64,
        is_truncated_fixture=True,
    )
    fund_report, breakdown = evaluate_fund(
        fund_id,
        nport,
        EFF,
        mandate_verified_permissible=True,
        holding_verdicts={"AAA111111": CheckStatus.PASS},
        data_origin="DEMONSTRATION_FIXTURE_ONLY",
    )
    assert breakdown.pass_weight == Decimal("65")
    assert breakdown.unreported_residual_weight == Decimal("35")
    assert fund_report.verdict != VerdictStatus.PASS

    # Ticker reuse collision detected in universe reconciliation
    reused_other = ident.model_copy(
        update={"issuer_id": "us-cik:0000000099", "instrument_id": "inst-old-acc", "cik": "0000000099"}
    )
    uni = reconcile_universe(
        [
            UniverseRecord(identity=ident, has_filing_coverage=True, has_price_coverage=False),
            UniverseRecord(identity=reused_other, has_filing_coverage=False, has_price_coverage=False),
        ],
        as_of=date(2026, 12, 19),
    )
    assert "ACC" in uni.ticker_reuse_collisions

    # Incomplete country evidence under exclude_unknowns=True vs False + strict base-verdict invariance
    before_json = canonical_report_json(r1)
    fit_excl = evaluate_personal_fit(
        r1,
        PersonalPreferences(
            country_rules=(
                CountryExclusionRule(
                    country_code="ZZ",
                    relationships=(CountryRelationshipType.OFFICES,),
                ),
            ),
            exclude_unknowns=True,
        ),
    )
    fit_allow = evaluate_personal_fit(
        r1,
        PersonalPreferences(
            country_rules=(
                CountryExclusionRule(
                    country_code="ZZ",
                    relationships=(CountryRelationshipType.OFFICES,),
                ),
            ),
            exclude_unknowns=False,
        ),
    )
    assert fit_excl.base_verdict_unchanged == r1.verdict.value
    assert fit_allow.base_verdict_unchanged == r1.verdict.value
    assert fit_excl.status != fit_allow.status

    # Bilingual EN/AR text comes from same immutable report object
    assert r1.standard_name.en and r1.standard_name.ar
    assert all(c.title.en and c.title.ar and c.plain_rationale.en and c.plain_rationale.ar for c in r1.checks)

    # Invalid DCF & blocked families
    with pytest.raises(ValueError, match="strictly greater"):
        compute_fcff_dcf(
            DcfAssumptions(
                scenario_name="bad",
                currency="USD",
                base_fcff=Decimal("100"),
                projected_growth_rates=(Decimal("0.05"),),
                wacc=Decimal("0.02"),
                terminal_growth=Decimal("0.04"),
                diluted_shares=Decimal("10"),
            )
        )
    etf_val = evaluate_valuation(ident.model_copy(update={"instrument_family": InstrumentFamily.ETF}))
    assert etf_val.eligibility == ValuationEligibilityStatus.METRICS_ONLY
    bank_val = evaluate_valuation(ident.model_copy(update={"sic_code": "6021"}))
    assert bank_val.eligibility == ValuationEligibilityStatus.METRICS_ONLY
    neg_fcff_val = evaluate_valuation(
        ident,
        scenarios=(
            DcfAssumptions(
                scenario_name="neg",
                currency="USD",
                base_fcff=Decimal("-10"),
                projected_growth_rates=(Decimal("0.02"),),
                wacc=Decimal("0.09"),
                terminal_growth=Decimal("0.02"),
                diluted_shares=Decimal("10"),
            ),
        ),
    )
    assert neg_fcff_val.eligibility == ValuationEligibilityStatus.METRICS_ONLY
    assert canonical_report_json(r1) == before_json
