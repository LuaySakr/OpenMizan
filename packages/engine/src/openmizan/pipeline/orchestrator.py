"""End-to-end deterministic pipeline orchestrator."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from openmizan.adapters.market_data import build_market_cap_fact
from openmizan.adapters.sec_edgar import extract_facts_from_companyfacts, parse_submissions_identity
from openmizan.models.evidence import Fact
from openmizan.models.report import EvaluationReport
from openmizan.rules.aaoifi_ss21 import evaluate_aaoifi_ss21


def sha256_json_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def evaluate_sec_snapshot(
    submissions: dict[str, Any],
    companyfacts: dict[str, Any],
    snapshot_sha256: str,
    effective_time: datetime,
    *,
    manual_price: Decimal | None = None,
    manual_price_date: date | None = None,
    data_origin: str = "REAL_SEC_EDGAR_SNAPSHOT",
    is_live: bool = False,
) -> tuple[EvaluationReport, list[Fact]]:
    """Evaluate a SEC EDGAR issuer snapshot deterministically with optional local manual price."""
    identity = parse_submissions_identity(submissions)
    facts = extract_facts_from_companyfacts(
        submissions=submissions,
        companyfacts=companyfacts,
        snapshot_sha256=snapshot_sha256,
        effective_time=effective_time,
        is_live=is_live,
    )

    if manual_price is not None:
        pdate = manual_price_date or effective_time.date()
        share_candidates = [
            f
            for f in facts
            if f.fact_key == "total_shares_outstanding"
            and isinstance(f.value, Decimal)
            and f.value > Decimal("0")
            and f.filed_date <= effective_time.date()
        ]
        if share_candidates:
            share_candidates.sort(key=lambda f: (f.period_end, f.filed_date))
            shares_fact = share_candidates[-1]
            assert isinstance(shares_fact.value, Decimal)
            facts.append(
                build_market_cap_fact(
                    price=manual_price,
                    price_date=pdate,
                    currency=identity.currency,
                    shares=shares_fact.value,
                    shares_fact=shares_fact,
                    is_manual=True,
                    source_is_live=False,
                )
            )

    report = evaluate_aaoifi_ss21(
        identity=identity,
        facts=facts,
        effective_time=effective_time,
        data_origin=data_origin,
    )
    return report, facts


def load_sec_fixture_pair(
    fixtures_dir: Path,
    cik10: str,
) -> tuple[dict[str, Any], dict[str, Any], str]:
    sub_path = fixtures_dir / f"CIK{cik10}_submissions.json"
    cf_path = fixtures_dir / f"CIK{cik10}_companyfacts_subset.json"
    submissions = json.loads(sub_path.read_text(encoding="utf-8"))
    companyfacts = json.loads(cf_path.read_text(encoding="utf-8"))
    combined = hashlib.sha256(sub_path.read_bytes() + cf_path.read_bytes()).hexdigest()
    return submissions, companyfacts, combined


def parse_utc_datetime(raw: str | None) -> datetime:
    if not raw:
        return datetime.now(UTC)
    parsed = datetime.fromisoformat(raw)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)
