"""Tests for real Vanguard Form N-PORT ETF XML, partial disclosure residual, and complex cyclic fund."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from openmizan.adapters.sec_nport import load_nport_file
from openmizan.instruments.fund import evaluate_fund
from openmizan.models import (
    CheckStatus,
    EffectiveDatedSymbol,
    InstrumentFamily,
    SecurityIdentity,
    VerdictStatus,
)
from openmizan.models.instruments import NportFilingSummary, NportHolding

NPORT_DIR = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "nport"
EFF_TIME = datetime(2026, 12, 19, 0, 0, tzinfo=UTC)


def _fund_identity(
    symbol: str, cik: str, name: str, fam: InstrumentFamily = InstrumentFamily.ETF
) -> SecurityIdentity:
    return SecurityIdentity(
        issuer_id=f"us-cik:{cik}",
        instrument_id=f"us-etf:{cik}:{symbol}",
        listing_id=f"us-lst:ARCX:{symbol}",
        cik=cik,
        name_en=name,
        mic="ARCX",
        exchange_name="NYSE Arca",
        currency="USD",
        timezone="America/New_York",
        instrument_family=fam,
        symbols=(EffectiveDatedSymbol(symbol=symbol, mic="ARCX", effective_from=date(2010, 1, 1)),),
    )


def test_real_vanguard_nport_detects_securities_lending_and_residual() -> None:
    xml_path = NPORT_DIR / "CIK0000036405_000003640526000663_nport.xml"
    summary = load_nport_file(
        xml_path,
        source_url="https://www.sec.gov/Archives/edgar/data/36405/000003640526000663/primary_doc.xml",
        accession="0000036405-26-000663",
        is_truncated_fixture=True,
    )
    assert summary.reg_cik == "0000036405"
    assert summary.series_id == "S000002848"
    assert summary.report_period_date == date(2026, 9, 30)
    assert summary.net_assets > Decimal("0")
    assert len(summary.borrowers) > 0
    assert summary.aggregate_lent_value > Decimal("0")
    assert len(summary.holdings) == 20

    ident = _fund_identity("VTI-SERIES", "0000036405", summary.series_name)
    report, breakdown = evaluate_fund(ident, summary, EFF_TIME)

    assert report.verdict == VerdictStatus.FAIL
    by_id = {c.check_id: c for c in report.checks}
    assert by_id["fund_securities_lending_check"].status == CheckStatus.FAIL
    assert by_id["fund_mandate_check"].status == CheckStatus.PENDING_REVIEW
    # Truncated to first 20 holdings -> unreported residual weight MUST remain visible and un-normalized!
    assert breakdown.unreported_residual_weight > Decimal("0")
    assert by_id["fund_holdings_coverage_check"].status == CheckStatus.INSUFFICIENT_DATA


def test_partially_disclosed_fund_preserves_35pct_residual_and_blocks_pass() -> None:
    summary = NportFilingSummary(
        fund_id="us-nport:0000000010:S1",
        reg_name="Partial Trust",
        reg_cik="0000000010",
        series_name="Partial Equity ETF",
        series_id="S1",
        class_ids=("C1",),
        report_period_date=date(2026, 9, 30),
        total_assets=Decimal("1000000"),
        total_liabilities=Decimal("0"),
        net_assets=Decimal("1000000"),
        total_borrowings=Decimal("0"),
        cash_not_reported_in_c_or_d=Decimal("0"),
        borrowers=(),
        aggregate_lent_value=Decimal("0"),
        holdings=(
            NportHolding(
                name="Alpha Co",
                title="Common",
                cusip="0001",
                val_usd=Decimal("400000"),
                pct_val=Decimal("40"),
            ),
            NportHolding(
                name="Beta Co", title="Common", cusip="0002", val_usd=Decimal("250000"), pct_val=Decimal("25")
            ),
        ),
        source_url="https://example.invalid/partial.xml",
        snapshot_sha256="1" * 64,
    )
    report, breakdown = evaluate_fund(
        _fund_identity("PRTL", "0000000010", "Partial Equity ETF"),
        summary,
        EFF_TIME,
        mandate_verified_permissible=True,
        holding_verdicts={"0001": CheckStatus.PASS, "0002": CheckStatus.PASS},
        data_origin="FIXTURE",
    )
    assert breakdown.pass_weight == Decimal("65")
    assert breakdown.unreported_residual_weight == Decimal("35")
    assert breakdown.fail_weight == Decimal("0")
    assert report.verdict != VerdictStatus.PASS
    by_id = {c.check_id: c for c in report.checks}
    assert by_id["fund_holdings_coverage_check"].status == CheckStatus.INSUFFICIENT_DATA


def test_complex_leveraged_cyclic_fund_detects_cycle_and_reports_shorts_separately() -> None:
    fund_b = NportFilingSummary(
        fund_id="fund:B",
        reg_name="Complex Trust",
        reg_cik="0000000020",
        series_name="Nested B",
        series_id="SB",
        class_ids=(),
        report_period_date=date(2026, 9, 30),
        total_assets=Decimal("500000"),
        total_liabilities=Decimal("0"),
        net_assets=Decimal("500000"),
        total_borrowings=Decimal("0"),
        cash_not_reported_in_c_or_d=Decimal("0"),
        borrowers=(),
        aggregate_lent_value=Decimal("0"),
        holdings=(
            NportHolding(
                name="Fund A Loop",
                title="ETF",
                val_usd=Decimal("500000"),
                pct_val=Decimal("100"),
                referenced_fund_id="fund:A",
            ),
        ),
        source_url="https://example.invalid/b.xml",
        snapshot_sha256="2" * 64,
    )
    fund_a = NportFilingSummary(
        fund_id="fund:A",
        reg_name="Complex Trust",
        reg_cik="0000000020",
        series_name="Leveraged 2x Complex ETF",
        series_id="SA",
        class_ids=(),
        report_period_date=date(2026, 9, 30),
        total_assets=Decimal("2000000"),
        total_liabilities=Decimal("1000000"),
        net_assets=Decimal("1000000"),
        total_borrowings=Decimal("500000"),
        cash_not_reported_in_c_or_d=Decimal("0"),
        borrowers=(),
        aggregate_lent_value=Decimal("0"),
        holdings=(
            NportHolding(
                name="Index Swap",
                title="Total Return Swap",
                val_usd=Decimal("300000"),
                pct_val=Decimal("30"),
                asset_cat="SW",
                is_derivative=True,
            ),
            NportHolding(
                name="Short Hedge",
                title="Short Future",
                val_usd=Decimal("-200000"),
                pct_val=Decimal("-20"),
                payoff_profile="Short",
                is_short=True,
            ),
            NportHolding(
                name="Nested Fund B",
                title="ETF",
                val_usd=Decimal("400000"),
                pct_val=Decimal("40"),
                referenced_fund_id="fund:B",
            ),
        ),
        source_url="https://example.invalid/a.xml",
        snapshot_sha256="3" * 64,
    )
    report, breakdown = evaluate_fund(
        _fund_identity(
            "CPLX", "0000000020", "Leveraged 2x Complex ETF", InstrumentFamily.LEVERAGED_INVERSE_ETF
        ),
        fund_a,
        EFF_TIME,
        nested_funds={"fund:B": fund_b},
        is_leveraged_or_inverse=True,
        data_origin="FIXTURE",
    )
    assert report.verdict == VerdictStatus.FAIL
    assert breakdown.gross_leverage_ratio == Decimal("2")
    assert breakdown.short_exposure_weight == Decimal("20")
    assert breakdown.derivatives_weight == Decimal("30")
    assert "fund:B->fund:A" in breakdown.circular_references_detected
    by_id = {c.check_id: c for c in report.checks}
    assert by_id["fund_leverage_check"].status == CheckStatus.FAIL
    assert by_id["fund_derivatives_check"].status == CheckStatus.FAIL
    assert by_id["fund_short_selling_check"].status == CheckStatus.FAIL
