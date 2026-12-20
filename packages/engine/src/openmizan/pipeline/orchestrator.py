"""End-to-end deterministic pipeline orchestrator."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from openmizan.adapters.corrections import EvidenceCorrection, apply_corrections_to_facts
from openmizan.adapters.market_data import build_market_cap_fact
from openmizan.adapters.sec_edgar import extract_facts_from_companyfacts, parse_submissions_identity
from openmizan.fundamentals import compute_fundamentals
from openmizan.models.evidence import Fact
from openmizan.models.report import EvaluationReport
from openmizan.rules.evaluator import canonical_report_json, evaluate_ruleset
from openmizan.rules.loader import load_ruleset_by_id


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
    corrections: list[EvidenceCorrection] | None = None,
    ruleset_id: str | None = None,
    data_origin: str = "REAL_SEC_EDGAR_SNAPSHOT",
    is_live: bool = False,
) -> tuple[EvaluationReport, list[Fact]]:
    """Evaluate a SEC EDGAR issuer snapshot deterministically with optional local manual price."""
    identity = parse_submissions_identity(submissions, effective_date=effective_time.date())
    facts = extract_facts_from_companyfacts(
        submissions=submissions,
        companyfacts=companyfacts,
        snapshot_sha256=snapshot_sha256,
        effective_time=effective_time,
        is_live=is_live,
    )
    if corrections:
        facts = apply_corrections_to_facts(facts, corrections, identity.instrument_id, effective_time)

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

    ruleset = load_ruleset_by_id(ruleset_id)
    report = evaluate_ruleset(
        identity=identity,
        facts=facts,
        ruleset=ruleset,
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


def _dec_or_none(val: object) -> Decimal | None:
    return val if isinstance(val, Decimal) else None


def build_enriched_report_payload(
    report: EvaluationReport,
    facts: list[Fact],
    effective_time: datetime,
) -> dict[str, Any]:
    """Build canonical report JSON enriched with independent fundamentals and local preview inputs."""
    payload: dict[str, Any] = json.loads(canonical_report_json(report))
    shares_fact = next((f for f in facts if f.fact_key == "total_shares_outstanding"), None)
    debt_fact = next((f for f in facts if f.fact_key == "interest_bearing_debt"), None)
    dep_fact = next((f for f in facts if f.fact_key == "interest_bearing_deposits"), None)
    dep_ub_fact = next((f for f in facts if f.fact_key == "interest_bearing_deposits_upper_bound"), None)
    liab_fact = next((f for f in facts if f.fact_key == "total_liabilities"), None)
    cash_fact = next((f for f in facts if f.fact_key == "cash_and_equivalents_unverified_split"), None)
    rev_fact = next((f for f in facts if f.fact_key == "total_income"), None)
    op_fact = next((f for f in facts if f.fact_key == "operating_income"), None)
    da_fact = next((f for f in facts if f.fact_key == "depreciation_amortization"), None)
    ni_fact = next((f for f in facts if f.fact_key == "net_income"), None)
    eq_fact = next((f for f in facts if f.fact_key == "stockholders_equity"), None)
    ca_fact = next((f for f in facts if f.fact_key == "current_assets"), None)
    cl_fact = next((f for f in facts if f.fact_key == "current_liabilities"), None)
    ocf_fact = next((f for f in facts if f.fact_key == "operating_cash_flow"), None)
    capex_fact = next((f for f in facts if f.fact_key == "capex"), None)
    dil_fact = next((f for f in facts if f.fact_key == "diluted_shares"), None)
    bas_fact = next((f for f in facts if f.fact_key == "basic_shares"), None)

    fundamentals = compute_fundamentals(
        report.identity,
        as_of=effective_time.date(),
        revenue=_dec_or_none(rev_fact.value) if rev_fact else None,
        operating_income=_dec_or_none(op_fact.value) if op_fact else None,
        depreciation_amortization=_dec_or_none(da_fact.value) if da_fact else None,
        net_income=_dec_or_none(ni_fact.value) if ni_fact else None,
        stockholders_equity=_dec_or_none(eq_fact.value) if eq_fact else None,
        total_debt=_dec_or_none(debt_fact.value) if debt_fact else None,
        cash=_dec_or_none(cash_fact.value) if cash_fact else None,
        current_assets=_dec_or_none(ca_fact.value) if ca_fact else None,
        current_liabilities=_dec_or_none(cl_fact.value) if cl_fact else None,
        operating_cash_flow=_dec_or_none(ocf_fact.value) if ocf_fact else None,
        capex=_dec_or_none(capex_fact.value) if capex_fact else None,
        basic_shares=_dec_or_none(bas_fact.value) if bas_fact else None,
        diluted_shares=_dec_or_none(dil_fact.value) if dil_fact else None,
    )
    payload["fundamentals"] = fundamentals.model_dump(mode="json")
    payload["local_preview_inputs"] = {
        "total_shares_outstanding": str(shares_fact.value) if shares_fact else None,
        "interest_bearing_debt": str(debt_fact.value) if debt_fact else None,
        "interest_bearing_deposits_lower_bound": str(dep_fact.value) if dep_fact else None,
        "interest_bearing_deposits_upper_bound": str(dep_ub_fact.value) if dep_ub_fact else None,
        "total_liabilities_context": str(liab_fact.value) if liab_fact else None,
        "cash_unverified_split_context": str(cash_fact.value) if cash_fact else None,
        "total_income": str(rev_fact.value) if rev_fact else None,
        "currency": report.identity.currency,
    }
    return payload


def parse_utc_datetime(raw: str | None) -> datetime:
    if not raw:
        return datetime.now(UTC)
    parsed = datetime.fromisoformat(raw)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)
