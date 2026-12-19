"""Tests for auditable corrections, self-review rejection, expiry, supersession & dependency graph."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from openmizan.adapters.corrections import (
    DependencyGraph,
    EvidenceCorrection,
    apply_corrections_to_facts,
)
from openmizan.models import CheckStatus, Fact, FactLocator, SecurityIdentity, VerdictStatus
from openmizan.rules import canonical_report_json, evaluate_aaoifi_ss21


def _corr(
    cid: str,
    *,
    effective_from: date = date(2026, 6, 1),
    reviewed_at: date = date(2026, 6, 2),
    expires_at: date | None = None,
    supersedes: str | None = None,
    submitted_by: str = "alice",
    reviewed_by: str = "bob",
    value: Decimal | bool = Decimal("100"),
    fact_key: str = "interest_bearing_debt",
) -> EvidenceCorrection:
    return EvidenceCorrection(
        correction_id=cid,
        target_instrument_id="inst-corr-1",
        target_fact_key=fact_key,
        effective_from=effective_from,
        reviewed_at=reviewed_at,
        expires_at=expires_at,
        supersedes_correction_id=supersedes,
        provenance_url="https://www.sec.gov/Archives/edgar/data/1/note.htm",
        provenance_locator="Note 8 Debt Table",
        rationale_en="Verified note breakdown from original audited filing.",
        rationale_ar="تم التحقق من تفصيل الملاحظة من التقرير المدقق.",
        submitted_by=submitted_by,
        reviewed_by=reviewed_by,
        pr_url="https://github.com/LuaySakr/OpenMizan/pull/99",
        verified_value=value,
        currency="USD" if isinstance(value, Decimal) else None,
    )


def test_self_approved_correction_rejected() -> None:
    with pytest.raises(ValidationError, match="Self-approved"):
        _corr("corr-self", submitted_by="alice", reviewed_by="ALICE")


def test_supersession_expiry_and_historical_replay() -> None:
    ident = SecurityIdentity(
        issuer_id="us-cik:0000000001",
        instrument_id="inst-corr-1",
        listing_id="us-lst:XNAS:CORR",
        cik="0000000001",
        name_en="Correction Test Co",
        mic="XNAS",
        exchange_name="Nasdaq",
        currency="USD",
        timezone="America/New_York",
    )
    loc = FactLocator(document_url="https://example.invalid/10k.htm")
    t1 = datetime(2026, 5, 15, 0, 0, tzinfo=UTC)
    t2 = datetime(2026, 6, 15, 0, 0, tzinfo=UTC)
    t3 = datetime(2026, 8, 15, 0, 0, tzinfo=UTC)

    base = [
        Fact(
            fact_key="market_cap",
            value=Decimal("1000"),
            currency="USD",
            period_end=date(2026, 5, 1),
            filed_date=date(2026, 5, 1),
            known_at=t1,
            parser_version="1.0.0",
            locator=loc,
            snapshot_sha256="a" * 64,
        )
    ]
    c1 = _corr(
        "corr-001", effective_from=date(2026, 6, 1), reviewed_at=date(2026, 6, 2), value=Decimal("200")
    )
    c2 = _corr(
        "corr-002",
        effective_from=date(2026, 6, 10),
        reviewed_at=date(2026, 6, 11),
        expires_at=date(2026, 7, 31),
        supersedes="corr-001",
        value=Decimal("450"),
    )

    # Historical replay at T1 is byte-identical whether or not later T2 corrections exist in the store!
    rep_t1_alone = evaluate_aaoifi_ss21(ident, base, t1)
    rep_t1_with_store = evaluate_aaoifi_ss21(
        ident, apply_corrections_to_facts(base, [c1, c2], "inst-corr-1", t1), t1
    )
    assert canonical_report_json(rep_t1_alone) == canonical_report_json(rep_t1_with_store)

    # At T2, c2 supersedes c1 -> 450/1000 = 45% -> FAIL with audit trail attached!
    rep_t2 = evaluate_aaoifi_ss21(ident, apply_corrections_to_facts(base, [c1, c2], "inst-corr-1", t2), t2)
    assert rep_t2.verdict == VerdictStatus.FAIL
    debt_c = next(c for c in rep_t2.checks if c.check_id == "ss21_3_4_2_interest_bearing_debt")
    assert debt_c.status == CheckStatus.FAIL
    assert any(
        ev.correction_id == "corr-002" and ev.correction_reviewer == "bob" for ev in debt_c.evidence_links
    )

    # At T3 (after c2 expired on July 31), c2 is no longer active
    rep_t3 = evaluate_aaoifi_ss21(ident, apply_corrections_to_facts(base, [c1, c2], "inst-corr-1", t3), t3)
    debt_t3 = next(c for c in rep_t3.checks if c.check_id == "ss21_3_4_2_interest_bearing_debt")
    assert debt_t3.status == CheckStatus.PASS  # reverts cleanly to c1 (200/1000 = 20%)


def test_dependency_graph_cascades_to_nested_funds() -> None:
    g = DependencyGraph()
    g.register_holding("issuer:AAPL", "fund:SPY")
    g.register_holding("fund:SPY", "fund:FOF")
    g.register_holding("issuer:JPM", "fund:XLF")
    assert g.impacted_targets({"issuer:AAPL"}) == ("fund:FOF", "fund:SPY", "issuer:AAPL")
