"""Tests for personal exclusions, cannabis split, 9 country relationships, unknowns & verdict invariance."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from openmizan.models import Fact, FactLocator, SecurityIdentity
from openmizan.models.preferences import (
    ActivityCategory,
    ActivityExposureFact,
    CountryExclusionRule,
    CountryExposureFact,
    CountryRelationshipType,
    ExposureScope,
    ExposureState,
    PersonalFitStatus,
    PersonalPreferences,
)
from openmizan.preferences import (
    evaluate_personal_fit,
    export_preferences_json,
    import_preferences_json,
    reset_preferences,
)
from openmizan.rules import canonical_report_json, evaluate_aaoifi_ss21


def _sample_report() -> tuple[object, str]:
    ident = SecurityIdentity(
        issuer_id="us-cik:0000000050",
        instrument_id="inst-pref-50",
        listing_id="us-lst:XNAS:PRF",
        cik="0000000050",
        name_en="Prefs Test Corp",
        mic="XNAS",
        exchange_name="Nasdaq",
        currency="USD",
        timezone="America/New_York",
    )
    eff = datetime(2026, 6, 15, tzinfo=UTC)
    loc = FactLocator(document_url="https://example.invalid/10k.htm")
    facts = [
        Fact(
            fact_key="interest_bearing_debt",
            value=Decimal("200"),
            currency="USD",
            period_end=date(2026, 3, 31),
            filed_date=date(2026, 5, 1),
            known_at=eff,
            parser_version="1.0.0",
            locator=loc,
            snapshot_sha256="a" * 64,
        ),
        Fact(
            fact_key="market_cap",
            value=Decimal("1000"),
            currency="USD",
            period_end=date(2026, 6, 1),
            filed_date=date(2026, 6, 1),
            known_at=eff,
            parser_version="1.0.0",
            locator=loc,
            snapshot_sha256="a" * 64,
        ),
    ]
    rep = evaluate_aaoifi_ss21(ident, facts, eff)
    return rep, canonical_report_json(rep)


def test_medical_vs_recreational_cannabis_separated_and_verdict_invariant() -> None:
    rep, before_json = _sample_report()
    acts = (
        ActivityExposureFact(
            category=ActivityCategory.MEDICAL_CANNABIS,
            state=ExposureState.CONFIRMED_PRESENT,
            as_of=date(2026, 6, 1),
        ),
        ActivityExposureFact(
            category=ActivityCategory.RECREATIONAL_CANNABIS,
            state=ExposureState.CONFIRMED_ABSENT_IN_SCOPE,
            as_of=date(2026, 6, 1),
        ),
    )
    # Excluding recreational cannabis does NOT exclude medical cannabis
    res_rec = evaluate_personal_fit(
        rep,  # type: ignore[arg-type]
        PersonalPreferences(excluded_activities=(ActivityCategory.RECREATIONAL_CANNABIS,)),
        activity_facts=acts,
    )
    assert res_rec.status == PersonalFitStatus.MATCHES_PREFERENCES
    assert res_rec.is_religious_ruling is False

    # Excluding medical cannabis DOES exclude it
    res_med = evaluate_personal_fit(
        rep,  # type: ignore[arg-type]
        PersonalPreferences(excluded_activities=(ActivityCategory.MEDICAL_CANNABIS,)),
        activity_facts=acts,
    )
    assert res_med.status == PersonalFitStatus.EXCLUDED_BY_PERSONAL_RULE
    # Base report strictly unchanged!
    assert canonical_report_json(rep) == before_json  # type: ignore[arg-type]


def test_all_9_country_relationships_and_exclude_unknowns_not_religious_failure() -> None:
    assert len(CountryRelationshipType) == 9
    rep, _ = _sample_report()
    prefs = PersonalPreferences(
        max_debt_ratio=Decimal("0.15"),
        country_rules=(
            CountryExclusionRule(
                country_code="ZZ",
                relationships=(CountryRelationshipType.GOVERNMENT_CONTRACTS,),
                scope=ExposureScope.INDIRECT,
            ),
        ),
        exclude_unknowns=True,
    )
    # No confirmed presence, only silence/unknown on country rule -> excluded via ratio or unknown policy
    fit_ratio = evaluate_personal_fit(rep, prefs)  # type: ignore[arg-type]
    assert fit_ratio.status == PersonalFitStatus.EXCLUDED_BY_PERSONAL_RULE
    assert fit_ratio.is_religious_ruling is False

    prefs_unk = PersonalPreferences(
        country_rules=(
            CountryExclusionRule(
                country_code="ZZ",
                relationships=(CountryRelationshipType.SUPPLIERS,),
                scope=ExposureScope.DIRECT,
            ),
        ),
        exclude_unknowns=True,
    )
    fit_unk = evaluate_personal_fit(
        rep,  # type: ignore[arg-type]
        prefs_unk,
        country_facts=(
            CountryExposureFact(
                country_code="ZZ",
                relationship=CountryRelationshipType.SUPPLIERS,
                scope=ExposureScope.DIRECT,
                state=ExposureState.UNKNOWN,
                as_of=date(2026, 6, 1),
            ),
        ),
    )
    assert fit_unk.status == PersonalFitStatus.EXCLUDED_BY_PERSONAL_UNKNOWN_POLICY
    assert "NOT a religious compliance failure" in fit_unk.reasons[0].en

    roundtrip = import_preferences_json(export_preferences_json(prefs_unk))
    assert roundtrip == prefs_unk
    assert reset_preferences() == PersonalPreferences()
