#!/usr/bin/env python3
"""Generate deterministic static demo bundle JSON for the bilingual web app."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from openmizan.pipeline import evaluate_sec_snapshot, load_sec_fixture_pair
from openmizan.rules import canonical_report_json

ROOT = Path(__file__).resolve().parent.parent
SEC_FIXTURES = ROOT / "data" / "fixtures" / "sec"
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
