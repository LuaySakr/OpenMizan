#!/usr/bin/env python3
"""Verify deterministic byte-identical report output across repeated runs."""

from __future__ import annotations

import sys
from datetime import UTC, date, datetime
from decimal import Decimal

from openmizan.models import Fact, FactLocator, SecurityIdentity
from openmizan.rules import canonical_report_json, evaluate_aaoifi_ss21


def main() -> int:
    identity = SecurityIdentity(
        issuer_id="us-cik:0000000099",
        instrument_id="inst-repro-99",
        listing_id="list-xnas-99",
        cik="0000000099",
        name_en="Reproducibility Fixture Corp",
        mic="XNAS",
        exchange_name="Nasdaq",
        currency="USD",
        timezone="America/New_York",
    )
    loc = FactLocator(
        document_url="https://example.invalid/filing.htm",
        accession="0000000099-26-000001",
    )
    eff = datetime(2026, 6, 15, 12, 0, tzinfo=UTC)
    facts = [
        Fact(
            fact_key="interest_bearing_debt",
            value=Decimal(250_000_000),
            currency="USD",
            period_end=date(2026, 3, 31),
            filed_date=date(2026, 5, 1),
            known_at=datetime(2026, 5, 1, 20, 0, tzinfo=UTC),
            parser_version="1.0.0",
            locator=loc,
            snapshot_sha256="c" * 64,
        ),
        Fact(
            fact_key="market_cap",
            value=Decimal(1_000_000_000),
            currency="USD",
            period_end=date(2026, 6, 14),
            filed_date=date(2026, 6, 14),
            known_at=datetime(2026, 6, 14, 21, 0, tzinfo=UTC),
            parser_version="1.0.0",
            locator=loc,
            snapshot_sha256="d" * 64,
        ),
    ]
    out1 = canonical_report_json(evaluate_aaoifi_ss21(identity, facts, eff))
    out2 = canonical_report_json(
        evaluate_aaoifi_ss21(identity, list(reversed(facts)), eff)
    )
    if out1 != out2:
        print("Reproducibility check FAILED: outputs differed!", file=sys.stderr)
        return 1
    print(
        "check_reproducibility: OK (byte-identical canonical JSON across runs and input ordering)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
