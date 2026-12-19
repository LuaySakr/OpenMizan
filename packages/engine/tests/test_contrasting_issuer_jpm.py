"""Offline integration tests on the real public-domain SEC EDGAR snapshot for JPM (CIK 0000019617)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from openmizan.models import CheckStatus, VerdictStatus
from openmizan.pipeline import evaluate_sec_snapshot, load_sec_fixture_pair

FIXTURES_DIR = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "sec"
EFF_TIME = datetime(2026, 12, 19, 0, 0, tzinfo=UTC)


def test_jpm_real_snapshot_contrasts_with_aapl_via_deterministic_fail() -> None:
    aapl_sub, aapl_cf, aapl_sha = load_sec_fixture_pair(FIXTURES_DIR, "0000320193")
    jpm_sub, jpm_cf, jpm_sha = load_sec_fixture_pair(FIXTURES_DIR, "0000019617")

    aapl_report, _ = evaluate_sec_snapshot(aapl_sub, aapl_cf, aapl_sha, EFF_TIME)
    jpm_report, _ = evaluate_sec_snapshot(jpm_sub, jpm_cf, jpm_sha, EFF_TIME)

    assert aapl_report.verdict == VerdictStatus.PENDING_REVIEW
    assert jpm_report.verdict == VerdictStatus.FAIL
    assert jpm_report.identity.cik == "0000019617"
    assert jpm_report.identity.mic == "XNYS"

    by_id = {c.check_id: c for c in jpm_report.checks}
    proh = by_id["ss21_3_4_4_prohibited_income"]
    assert proh.status == CheckStatus.FAIL
    assert proh.display_result == "15.36%"
    assert "sec.gov/Archives/edgar/data/19617/" in proh.evidence_links[0].locator.document_url

    # Preserves all other unresolved reasons alongside mandatory FAIL
    assert "fail:ss21_3_4_4_prohibited_income" in jpm_report.verdict_reasons
    assert "pending_review:ss21_3_4_1a_primary_activity" in jpm_report.verdict_reasons
    assert "insufficient_data:ss21_3_4_2_interest_bearing_debt" in jpm_report.verdict_reasons
