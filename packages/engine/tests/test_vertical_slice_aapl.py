"""Offline integration tests on the real public-domain SEC EDGAR snapshot for AAPL (CIK 0000320193)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from openmizan.models import CheckStatus, VerdictStatus
from openmizan.pipeline import evaluate_sec_snapshot, load_sec_fixture_pair
from openmizan.rules import canonical_report_json

FIXTURES_DIR = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "sec"
EFF_TIME = datetime(2026, 12, 19, 0, 0, tzinfo=UTC)


def test_aapl_real_snapshot_without_price_surfaces_transparent_gaps() -> None:
    sub, cf, sha = load_sec_fixture_pair(FIXTURES_DIR, "0000320193")
    report, facts = evaluate_sec_snapshot(sub, cf, sha, EFF_TIME)

    assert report.data_origin == "REAL_SEC_EDGAR_SNAPSHOT"
    assert report.identity.cik == "0000320193"
    assert report.identity.mic == "XNAS"
    assert report.identity.active_symbol(date(2026, 12, 19)) == "AAPL"

    # Never forces PASS while charter, tradability, deposits split, income, and price stay unresolved
    assert report.verdict == VerdictStatus.PENDING_REVIEW
    assert report.verdict != VerdictStatus.PASS

    by_id = {c.check_id: c for c in report.checks}
    assert by_id["ss21_3_4_1a_primary_activity"].status == CheckStatus.PENDING_REVIEW
    assert by_id["ss21_3_4_1b_charter_condition"].status == CheckStatus.PENDING_REVIEW
    assert by_id["ss21_3_4_2_interest_bearing_debt"].status == CheckStatus.INSUFFICIENT_DATA
    assert by_id["ss21_3_4_3_interest_bearing_deposits"].status == CheckStatus.INSUFFICIENT_DATA
    assert by_id["ss21_3_4_4_prohibited_income"].status == CheckStatus.INSUFFICIENT_DATA
    assert by_id["ss21_3_19_tradability_assets"].status == CheckStatus.PENDING_REVIEW

    # Verify debt != total liabilities from real AAPL EDGAR filing
    by_fact = {f.fact_key: f for f in facts}
    debt = by_fact["interest_bearing_debt"].value
    liab = by_fact["total_liabilities"].value
    assert isinstance(debt, Decimal) and isinstance(liab, Decimal)
    assert Decimal("0") < debt < liab
    assert "sec.gov/Archives/edgar/data/320193/" in by_fact["interest_bearing_debt"].locator.document_url

    # Bilingual templates populated
    for check in report.checks:
        assert check.title.en and check.title.ar
        assert check.plain_rationale.en and check.plain_rationale.ar


def test_aapl_real_snapshot_with_manual_price_and_reproducibility() -> None:
    sub, cf, sha = load_sec_fixture_pair(FIXTURES_DIR, "0000320193")
    r1, _ = evaluate_sec_snapshot(
        sub,
        cf,
        sha,
        EFF_TIME,
        manual_price=Decimal("225.00"),
        manual_price_date=date(2026, 12, 18),
    )
    r2, _ = evaluate_sec_snapshot(
        sub,
        cf,
        sha,
        EFF_TIME,
        manual_price=Decimal("225.00"),
        manual_price_date=date(2026, 12, 18),
    )
    assert canonical_report_json(r1) == canonical_report_json(r2)

    by_id = {c.check_id: c for c in r1.checks}
    debt_check = by_id["ss21_3_4_2_interest_bearing_debt"]
    assert debt_check.status == CheckStatus.PASS
    assert debt_check.display_result == "2.49%"
    # Manual price provenance must explicitly state it is NOT live
    mcap_link = next(ev for ev in debt_check.evidence_links if ev.fact_key == "market_cap")
    assert mcap_link.source_is_live is False
    assert mcap_link.locator.document_url == "local://manual-price-input"

    # Conservative 100%-cash+securities upper bound is well under 30% -> PASS via upper-bound proof
    dep_check = by_id["ss21_3_4_3_interest_bearing_deposits"]
    assert dep_check.status == CheckStatus.PASS
    assert dep_check.reason_codes == ("within_threshold_upper_bound",)
    assert dep_check.display_result == "4.19%"
    assert any(ev.fact_key == "interest_bearing_deposits_upper_bound" for ev in dep_check.evidence_links)

    # Clause 3/19 surfaces real balance-sheet context while remaining PENDING_REVIEW until verified
    trad_check = by_id["ss21_3_19_tradability_assets"]
    assert trad_check.status == CheckStatus.PENDING_REVIEW
    assert len(trad_check.evidence_links) == 1
    assert trad_check.evidence_links[0].fact_key == "tangible_asset_tradability_verified"
