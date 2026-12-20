#!/usr/bin/env python3
"""Generate deterministic static demo bundle JSON for the bilingual web app."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from openmizan.adapters.corrections import (
    EvidenceCorrection,
    apply_corrections_to_facts,
    load_corrections_dir,
)
from openmizan.adapters.market_data import build_market_cap_fact
from openmizan.adapters.sec_nport import load_nport_file
from openmizan.instruments.fund import evaluate_fund
from openmizan.models import (
    EffectiveDatedSymbol,
    EvaluationReport,
    Fact,
    FactLocator,
    InstrumentFamily,
    SecurityIdentity,
    VerdictStatus,
)
from openmizan.pipeline import (
    build_enriched_report_payload,
    evaluate_sec_snapshot,
    load_sec_fixture_pair,
)
from openmizan.rules import canonical_report_json, evaluate_aaoifi_ss21
from openmizan.versions import PARSER_VERSION

ROOT = Path(__file__).resolve().parent.parent
SEC_FIXTURES = ROOT / "data" / "fixtures" / "sec"
NPORT_FIXTURES = ROOT / "data" / "fixtures" / "nport"
PUBLISHED_DIR = ROOT / "data" / "published"
WEB_DATA_DIR = ROOT / "apps" / "web" / "public" / "data"
EFFECTIVE_TIME = datetime(2026, 12, 19, 0, 0, tzinfo=UTC)


def _build_demo_passing_equity_report(
    effective_time: datetime,
) -> tuple[EvaluationReport, list[Fact]]:
    """Build a clearly badged fictional equity passing all 6 mandatory AAOIFI SS 21 checks."""
    identity = SecurityIdentity(
        issuer_id="demo-cik:0000000099",
        instrument_id="demo-eq:0000000099:DEMO-PASS",
        share_class_id="demo-cls:0000000099:common",
        listing_id="demo-lst:XNAS:DEMO-PASS",
        cik=None,
        name_en="Example Passing Equity (Demo Fixture Only)",
        name_ar="سهم نموذجي مجتاز لجميع الشروط (بيانات تجريبية فقط)",
        mic="XNAS",
        exchange_name="Demo Fixture Exchange (Not Real)",
        is_otc=False,
        currency="USD",
        timezone="America/New_York",
        instrument_family=InstrumentFamily.COMMON_EQUITY,
        symbols=(
            EffectiveDatedSymbol(
                symbol="DEMO-PASS",
                mic="XNAS",
                effective_from=date(2025, 1, 1),
            ),
        ),
        sic_code="3571",
    )
    snap_hash = hashlib.sha256(b"openmizan-demo-pass-fixture-v1").hexdigest()
    period_end = date(2026, 9, 30)
    filed_date = date(2026, 11, 5)
    known_at = datetime(2026, 11, 5, 21, 0, tzinfo=UTC)
    locator = FactLocator(
        document_url="fixture://demo-pass/fy2026-10k.htm",
        filing_form="DEMO-10-K",
        section="Consolidated Financial Statements",
    )

    def _f(
        key: str,
        value: Decimal,
        *,
        currency: str | None = "USD",
        unit: str = "USD",
        is_verified: bool = True,
        note: str | None = None,
    ) -> Fact:
        return Fact(
            fact_key=key,
            value=value,
            original_value=str(value),
            currency=currency,
            unit=unit,
            period_end=period_end,
            filed_date=filed_date,
            known_at=known_at,
            consolidated=True,
            normalization_note=note
            or "Fictional demonstration fixture input (not a real issuer).",
            parser_version=PARSER_VERSION,
            locator=locator,
            snapshot_sha256=snap_hash,
            is_verified=is_verified,
            source_is_live=False,
        )

    shares_fact = _f(
        "total_shares_outstanding", Decimal(100000000), currency=None, unit="shares"
    )
    mcap_fact = build_market_cap_fact(
        price=Decimal("10.00"),
        price_date=date(2026, 12, 18),
        currency="USD",
        shares=Decimal(100000000),
        shares_fact=shares_fact,
        is_manual=False,
        source_is_live=False,
    )
    base_facts: list[Fact] = [
        shares_fact,
        mcap_fact,
        _f("interest_bearing_debt", Decimal(120000000)),
        _f(
            "interest_bearing_deposits",
            Decimal(50000000),
            is_verified=False,
            note="Demo fixture observable marketable securities lower bound (5.00%).",
        ),
        _f(
            "interest_bearing_deposits_upper_bound",
            Decimal(85000000),
            is_verified=True,
            note="Demo fixture conservative upper bound (50M securities + 35M cash = 8.50%).",
        ),
        _f("cash_and_equivalents_unverified_split", Decimal(35000000)),
        _f("total_income", Decimal(1000000000)),
        _f("operating_income", Decimal(220000000)),
        _f("depreciation_amortization", Decimal(40000000)),
        _f("net_income", Decimal(165000000)),
        _f("stockholders_equity", Decimal(620000000)),
        _f("total_liabilities", Decimal(260000000)),
        _f("current_assets", Decimal(310000000)),
        _f("current_liabilities", Decimal(140000000)),
        _f("operating_cash_flow", Decimal(210000000)),
        _f("capex", Decimal(50000000)),
        _f("basic_shares", Decimal(100000000), currency=None, unit="shares"),
        _f("diluted_shares", Decimal(100000000), currency=None, unit="shares"),
    ]

    def _corr(
        cid: str,
        key: str,
        val: Decimal | bool,
        rationale_en: str,
        rationale_ar: str,
        *,
        currency: str | None = None,
    ) -> EvidenceCorrection:
        return EvidenceCorrection(
            correction_id=cid,
            target_instrument_id=identity.instrument_id,
            target_fact_key=key,
            effective_from=period_end,
            reviewed_at=date(2026, 11, 20),
            provenance_url="https://example.invalid/demo-pass/fy2026-10k",
            provenance_locator="DEMO FIXTURE ONLY — Fictional audited filing & charter excerpt",
            rationale_en=rationale_en,
            rationale_ar=rationale_ar,
            submitted_by="demo-analyst",
            reviewed_by="demo-reviewer",
            pr_url="https://github.com/LuaySakr/OpenMizan/pull/1",
            verified_value=val,
            currency=currency,
        )

    demo_corrections = [
        _corr(
            "demo-corr-act",
            "primary_activity_permissible",
            True,
            "Demo fixture verification: fictional core revenue is entirely from permissible hardware sales.",
            "تحقق تجريبي: كامل الإيرادات الأساسية الافتراضية من مبيعات أجهزة مباحة.",
        ),
        _corr(
            "demo-corr-charter",
            "charter_prohibits_non_compliant_core",
            True,
            "Demo fixture verification: fictional charter restricts core corporate objectives to permissible lines.",
            "تحقق تجريبي: النظام الأساسي الافتراضي يقصر الأنشطة الأساسية على مجالات مباحة.",
        ),
        _corr(
            "demo-corr-trad",
            "tangible_asset_tradability_verified",
            True,
            "Demo fixture verification: fictional balance sheet satisfies Clause 3/19 tangible asset tradability.",
            "تحقق تجريبي: قائمة المركز المالي الافتراضية تستوفي شرط تداول الأصول العينية في البند 3/19.",
        ),
        _corr(
            "demo-corr-proh",
            "prohibited_income",
            Decimal(12500000),
            "Demo fixture verification: fictional total prohibited income is $12.5M (1.25% of $1B revenue).",
            "تحقق تجريبي: إجمالي الإيرادات المحرمة الافتراضي 12.5 مليون دولار (1.25% من 1 مليار دولار).",
            currency="USD",
        ),
    ]
    all_facts = apply_corrections_to_facts(
        base_facts, demo_corrections, identity.instrument_id, effective_time
    )
    report = evaluate_aaoifi_ss21(
        identity=identity,
        facts=all_facts,
        effective_time=effective_time,
        data_origin="DEMONSTRATION_FIXTURE_ONLY",
    )
    assert report.verdict == VerdictStatus.PASS, (
        f"Expected DEMO-PASS verdict PASS, got {report.verdict}"
    )
    assert report.coverage.verified_mandatory_checks == 6
    assert report.purification is not None and report.purification.applicable is True
    return report, all_facts


def main() -> int:
    PUBLISHED_DIR.mkdir(parents=True, exist_ok=True)
    (PUBLISHED_DIR / "reports").mkdir(parents=True, exist_ok=True)
    WEB_DATA_DIR.mkdir(parents=True, exist_ok=True)
    (WEB_DATA_DIR / "reports").mkdir(parents=True, exist_ok=True)

    index_items: list[dict[str, Any]] = []
    corrections = load_corrections_dir(ROOT / "data" / "corrections")
    for sub_path in sorted(SEC_FIXTURES.glob("CIK*_submissions.json")):
        cik10 = sub_path.name.split("_")[0].replace("CIK", "")
        sub, cf, sha = load_sec_fixture_pair(SEC_FIXTURES, cik10)
        report, facts = evaluate_sec_snapshot(
            sub,
            cf,
            sha,
            EFFECTIVE_TIME,
            corrections=corrections,
            data_origin="REAL_SEC_EDGAR_SNAPSHOT",
            is_live=False,
        )
        slug = report.identity.instrument_id.replace(":", "_")
        payload = build_enriched_report_payload(report, facts, EFFECTIVE_TIME)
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

    demo_report, demo_facts = _build_demo_passing_equity_report(EFFECTIVE_TIME)
    demo_slug = demo_report.identity.instrument_id.replace(":", "_")
    demo_payload = build_enriched_report_payload(
        demo_report, demo_facts, EFFECTIVE_TIME
    )
    demo_serialized = json.dumps(
        demo_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    for base in (PUBLISHED_DIR, WEB_DATA_DIR):
        (base / "reports" / f"{demo_slug}.json").write_text(
            demo_serialized, encoding="utf-8"
        )
    index_items.append(
        {
            "slug": demo_slug,
            "instrument_id": demo_report.identity.instrument_id,
            "permanent_report_id": demo_report.permanent_report_id,
            "permanent_url_path": demo_report.permanent_url_path,
            "symbol": "DEMO-PASS",
            "name_en": demo_report.identity.name_en,
            "name_ar": demo_report.identity.name_ar,
            "mic": demo_report.identity.mic,
            "exchange_name": demo_report.identity.exchange_name,
            "is_otc": False,
            "instrument_family": demo_report.identity.instrument_family.value,
            "verdict": demo_report.verdict.value,
            "data_origin": demo_report.data_origin,
            "effective_time": demo_report.effective_time.isoformat(),
            "price_dependent_checks_resolved": demo_report.coverage.price_dependent_checks_resolved,
            "verified_mandatory_checks": demo_report.coverage.verified_mandatory_checks,
            "total_mandatory_checks": demo_report.coverage.total_mandatory_checks,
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
