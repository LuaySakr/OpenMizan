#!/usr/bin/env python3
"""Generate deterministic static demo bundle JSON for the bilingual web app."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from openmizan.adapters.sec_nport import load_nport_file
from openmizan.fundamentals import compute_fundamentals
from openmizan.instruments.fund import evaluate_fund
from openmizan.models import EffectiveDatedSymbol, InstrumentFamily, SecurityIdentity
from openmizan.pipeline import evaluate_sec_snapshot, load_sec_fixture_pair
from openmizan.rules import canonical_report_json

ROOT = Path(__file__).resolve().parent.parent
SEC_FIXTURES = ROOT / "data" / "fixtures" / "sec"
NPORT_FIXTURES = ROOT / "data" / "fixtures" / "nport"
PUBLISHED_DIR = ROOT / "data" / "published"
WEB_DATA_DIR = ROOT / "apps" / "web" / "public" / "data"
EFFECTIVE_TIME = datetime(2026, 12, 19, 0, 0, tzinfo=UTC)


def main() -> int:
    PUBLISHED_DIR.mkdir(parents=True, exist_ok=True)
    (PUBLISHED_DIR / "reports").mkdir(parents=True, exist_ok=True)
    WEB_DATA_DIR.mkdir(parents=True, exist_ok=True)
    (WEB_DATA_DIR / "reports").mkdir(parents=True, exist_ok=True)

    index_items: list[dict[str, Any]] = []
    for sub_path in sorted(SEC_FIXTURES.glob("CIK*_submissions.json")):
        cik10 = sub_path.name.split("_")[0].replace("CIK", "")
        sub, cf, sha = load_sec_fixture_pair(SEC_FIXTURES, cik10)
        report, facts = evaluate_sec_snapshot(
            sub,
            cf,
            sha,
            EFFECTIVE_TIME,
            data_origin="REAL_SEC_EDGAR_SNAPSHOT",
            is_live=False,
        )
        slug = report.identity.instrument_id.replace(":", "_")
        payload = json.loads(canonical_report_json(report))
        # Include normalized share count & key balance-sheet figures for local-only manual price preview
        shares_fact = next(
            (f for f in facts if f.fact_key == "total_shares_outstanding"), None
        )
        debt_fact = next(
            (f for f in facts if f.fact_key == "interest_bearing_debt"), None
        )
        dep_fact = next(
            (f for f in facts if f.fact_key == "interest_bearing_deposits"), None
        )
        liab_fact = next((f for f in facts if f.fact_key == "total_liabilities"), None)
        cash_fact = next(
            (f for f in facts if f.fact_key == "cash_and_equivalents_unverified_split"),
            None,
        )
        rev_fact = next((f for f in facts if f.fact_key == "total_income"), None)
        op_fact = next((f for f in facts if f.fact_key == "operating_income"), None)
        da_fact = next(
            (f for f in facts if f.fact_key == "depreciation_amortization"), None
        )
        ni_fact = next((f for f in facts if f.fact_key == "net_income"), None)
        eq_fact = next((f for f in facts if f.fact_key == "stockholders_equity"), None)
        ca_fact = next((f for f in facts if f.fact_key == "current_assets"), None)
        cl_fact = next((f for f in facts if f.fact_key == "current_liabilities"), None)
        ocf_fact = next((f for f in facts if f.fact_key == "operating_cash_flow"), None)
        capex_fact = next((f for f in facts if f.fact_key == "capex"), None)
        dil_fact = next((f for f in facts if f.fact_key == "diluted_shares"), None)
        bas_fact = next((f for f in facts if f.fact_key == "basic_shares"), None)

        def _dec_or_none(val: object) -> Decimal | None:
            return val if isinstance(val, Decimal) else None

        fundamentals = compute_fundamentals(
            report.identity,
            as_of=EFFECTIVE_TIME.date(),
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
            "interest_bearing_deposits_lower_bound": str(dep_fact.value)
            if dep_fact
            else None,
            "total_liabilities_context": str(liab_fact.value) if liab_fact else None,
            "cash_unverified_split_context": str(cash_fact.value)
            if cash_fact
            else None,
            "total_income": str(rev_fact.value) if rev_fact else None,
            "currency": report.identity.currency,
        }
        serialized = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        )
        for base in (PUBLISHED_DIR, WEB_DATA_DIR):
            (base / "reports" / f"{slug}.json").write_text(serialized, encoding="utf-8")

        symbol = report.identity.symbols[0].symbol if report.identity.symbols else cik10
        index_items.append(
            {
                "slug": slug,
                "instrument_id": report.identity.instrument_id,
                "permanent_report_id": report.permanent_report_id,
                "permanent_url_path": report.permanent_url_path,
                "symbol": symbol,
                "name_en": report.identity.name_en,
                "name_ar": report.identity.name_ar,
                "mic": report.identity.mic,
                "exchange_name": report.identity.exchange_name,
                "is_otc": report.identity.is_otc,
                "instrument_family": report.identity.instrument_family.value,
                "verdict": report.verdict.value,
                "data_origin": report.data_origin,
                "effective_time": report.effective_time.isoformat(),
                "price_dependent_checks_resolved": report.coverage.price_dependent_checks_resolved,
                "verified_mandatory_checks": report.coverage.verified_mandatory_checks,
                "total_mandatory_checks": report.coverage.total_mandatory_checks,
            }
        )

    nport_manifest_path = NPORT_FIXTURES / "manifest.json"
    if nport_manifest_path.exists():
        nm = json.loads(nport_manifest_path.read_text(encoding="utf-8"))
        summary = load_nport_file(
            NPORT_FIXTURES / nm["saved_file"],
            source_url=nm["source_url"],
            accession=nm["accession"],
            is_truncated_fixture=bool(nm.get("truncated_to_first_20_holdings", False)),
        )
        etf_ident = SecurityIdentity(
            issuer_id=f"us-cik:{summary.reg_cik}",
            instrument_id=f"us-etf:{summary.reg_cik}:{summary.series_id}",
            listing_id=f"us-lst:ARCX:{summary.series_id}",
            cik=summary.reg_cik,
            name_en=summary.series_name,
            mic="ARCX",
            exchange_name="NYSE Arca",
            currency="USD",
            timezone="America/New_York",
            instrument_family=InstrumentFamily.ETF,
            symbols=(
                EffectiveDatedSymbol(
                    symbol="VTI*",
                    mic="ARCX",
                    effective_from=summary.report_period_date,
                ),
            ),
        )
        etf_report, breakdown = evaluate_fund(etf_ident, summary, EFFECTIVE_TIME)
        slug = etf_report.identity.instrument_id.replace(":", "_")
        payload = json.loads(canonical_report_json(etf_report))
        payload["fund_breakdown"] = breakdown.model_dump(mode="json")
        serialized = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        )
        for base in (PUBLISHED_DIR, WEB_DATA_DIR):
            (base / "reports" / f"{slug}.json").write_text(serialized, encoding="utf-8")
        index_items.append(
            {
                "slug": slug,
                "instrument_id": etf_report.identity.instrument_id,
                "permanent_report_id": etf_report.permanent_report_id,
                "permanent_url_path": etf_report.permanent_url_path,
                "symbol": "VTI*",
                "name_en": etf_report.identity.name_en,
                "name_ar": None,
                "mic": etf_report.identity.mic,
                "exchange_name": etf_report.identity.exchange_name,
                "is_otc": False,
                "instrument_family": etf_report.identity.instrument_family.value,
                "verdict": etf_report.verdict.value,
                "data_origin": etf_report.data_origin,
                "effective_time": etf_report.effective_time.isoformat(),
                "price_dependent_checks_resolved": etf_report.coverage.price_dependent_checks_resolved,
                "verified_mandatory_checks": etf_report.coverage.verified_mandatory_checks,
                "total_mandatory_checks": etf_report.coverage.total_mandatory_checks,
            }
        )

    index_payload = {
        "schema_version": "1.0.0",
        "generated_at": EFFECTIVE_TIME.isoformat(),
        "items": index_items,
    }
    index_str = json.dumps(index_payload, indent=2, sort_keys=True, ensure_ascii=False)
    for base in (PUBLISHED_DIR, WEB_DATA_DIR):
        (base / "index.json").write_text(index_str, encoding="utf-8")

    print(
        f"generate_demo_bundle: wrote {len(index_items)} report(s) to data/published & apps/web/public/data"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
