"""Contract tests proving 7-protocol extensibility via non-US UK LSE / IFRS / GBP demo fixture."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from openmizan.adapters.intl_uk_lse import (
    IfrsTaxonomyAdapter,
    Ss21MethodologyAdapter,
    UkCalendarAdapter,
    UkFcaRegulatorAdapter,
    UkFixtureMarketDataAdapter,
    UkGbpCurrencyAdapter,
    UkLseExchangeAdapter,
    assert_uk_adapters_conform_to_protocols,
    load_uk_fixture_manifest,
)
from openmizan.fundamentals import compute_fcff_dcf
from openmizan.models import CheckStatus, VerdictStatus
from openmizan.models.fundamentals import DcfAssumptions
from openmizan.models.preferences import PersonalPreferences
from openmizan.preferences import evaluate_personal_fit
from openmizan.rules import canonical_report_json


def test_uk_lse_ifrs_gbp_adapter_runs_through_core_engine_unchanged() -> None:
    assert_uk_adapters_conform_to_protocols()
    manifest = load_uk_fixture_manifest()
    assert manifest["data_origin"] == "DEMONSTRATION_FIXTURE_ONLY"

    exch = UkLseExchangeAdapter()
    reg = UkFcaRegulatorAdapter()
    tax = IfrsTaxonomyAdapter()
    cal = UkCalendarAdapter()
    fx = UkGbpCurrencyAdapter()
    mkt = UkFixtureMarketDataAdapter()
    meth = Ss21MethodologyAdapter()

    assert exch.mic == manifest["mic"] == "XLON"
    assert tax.taxonomy_name == manifest["taxonomy"] == "ifrs-full"
    assert tax.map_concept("Borrowings") == "interest_bearing_debt"
    assert cal.timezone == manifest["timezone"] == "Europe/London"
    assert cal.is_trading_day(date(2026, 12, 18)) is True
    assert cal.previous_trading_day(date(2026, 12, 20)) == date(2026, 12, 18)
    assert fx.convert(Decimal("100"), "GBP", "USD", date(2026, 12, 18)) is not None
    assert mkt.get_price(manifest["instrument_id"], date(2026, 12, 18)) == (
        Decimal("10.00"),
        "GBP",
        date(2026, 12, 18),
    )

    ident = exch.list_securities(date(2026, 12, 19))[0]
    assert ident.issuer_id == manifest["issuer_id"]
    assert ident.instrument_id == manifest["instrument_id"]
    assert ident.currency == manifest["currency"] == "GBP"
    assert ident.cik is None

    eff = datetime(2026, 12, 19, tzinfo=UTC)
    facts = reg.extract_facts(ident, eff)
    report = meth.evaluate(ident, facts, eff)
    assert report.data_origin == "DEMONSTRATION_FIXTURE_ONLY"
    debt = next(c for c in report.checks if c.check_id == "ss21_3_4_2_interest_bearing_debt")
    assert debt.status == CheckStatus.PASS
    assert debt.display_result == "20.00%"
    assert report.verdict == VerdictStatus.PENDING_REVIEW

    # Verify preferences and valuation engines also handle GBP / non-US identities cleanly.
    before_json = canonical_report_json(report)
    fit = evaluate_personal_fit(report, PersonalPreferences(max_debt_ratio=Decimal("0.15")))
    assert fit.base_verdict_unchanged == report.verdict.value
    dcf = compute_fcff_dcf(
        DcfAssumptions(
            scenario_name="uk-gbp-demo",
            currency="GBP",
            base_fcff=Decimal("10000000"),
            projected_growth_rates=(Decimal("0.04"), Decimal("0.03")),
            wacc=Decimal("0.09"),
            terminal_growth=Decimal("0.02"),
            diluted_shares=Decimal("1000000"),
        )
    )
    assert dcf.currency == "GBP"
    assert dcf.value_per_share > Decimal("0")
    assert canonical_report_json(report) == before_json
