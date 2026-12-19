"""Pure personal preference evaluator — NEVER mutates the base EvaluationReport."""

from __future__ import annotations

import json
from decimal import Decimal

from openmizan.models.preferences import (
    ActivityExposureFact,
    CountryExposureFact,
    ExposureScope,
    ExposureState,
    PersonalFitReason,
    PersonalFitResult,
    PersonalFitStatus,
    PersonalPreferences,
)
from openmizan.models.report import EvaluationReport


def _scope_matches(rule_scope: ExposureScope, fact_scope: ExposureScope) -> bool:
    if rule_scope == ExposureScope.BOTH or fact_scope == ExposureScope.BOTH:
        return True
    return rule_scope == fact_scope


def evaluate_personal_fit(
    report: EvaluationReport,
    prefs: PersonalPreferences,
    *,
    activity_facts: tuple[ActivityExposureFact, ...] = (),
    country_facts: tuple[CountryExposureFact, ...] = (),
) -> PersonalFitResult:
    """Evaluate personal exclusions over shared immutable facts without altering base verdict."""
    excluded_reasons: list[PersonalFitReason] = []
    unknown_reasons: list[PersonalFitReason] = []

    ratio_rules: list[tuple[str, Decimal | None]] = [
        ("ss21_3_4_2_interest_bearing_debt", prefs.max_debt_ratio),
        ("ss21_3_4_3_interest_bearing_deposits", prefs.max_deposits_ratio),
        ("ss21_3_4_4_prohibited_income", prefs.max_prohibited_income_ratio),
    ]
    checks_by_id = {c.check_id: c for c in report.checks}
    for check_id, custom_cap in ratio_rules:
        if custom_cap is None:
            continue
        check = checks_by_id.get(check_id)
        if check is None or check.raw_result is None:
            unknown_reasons.append(
                PersonalFitReason(
                    code=f"unknown_ratio:{check_id}",
                    en=f"Personal threshold for {check_id} cannot be verified (missing ratio data).",
                    ar=f"تعذر التحقق من الحد الشخصي للفحص {check_id} لغياب النسبة.",
                )
            )
        elif check.raw_result > custom_cap:
            excluded_reasons.append(
                PersonalFitReason(
                    code=f"ratio_exceeded:{check_id}",
                    en=f"Personal ceiling {custom_cap} exceeded by {check.raw_result} ({check_id}).",
                    ar=f"تجاوزت النسبة {check.raw_result} السقف الشخصي {custom_cap}.",
                )
            )

    for cat in prefs.excluded_activities:
        matched = [f for f in activity_facts if f.category == cat]
        if any(f.state == ExposureState.CONFIRMED_PRESENT for f in matched):
            excluded_reasons.append(
                PersonalFitReason(
                    code=f"activity_present:{cat.value}",
                    en=f"Excluded by personal activity preference: {cat.value} confirmed present.",
                    ar=f"مستبعد بتفضيل شخصي: وجود مؤكد لنشاط {cat.value}.",
                )
            )
        elif not matched or any(f.state == ExposureState.UNKNOWN for f in matched):
            unknown_reasons.append(
                PersonalFitReason(
                    code=f"activity_unknown:{cat.value}",
                    en=f"Activity exposure for {cat.value} is UNKNOWN (silence never proves absence).",
                    ar=f"التعرض لنشاط {cat.value} غير معروف (السكوت لا يثبت الغياب).",
                )
            )

    for rule in prefs.country_rules:
        cc = rule.country_code.upper()
        for rel in rule.relationships:
            matched_c = [
                f
                for f in country_facts
                if f.country_code.upper() == cc
                and f.relationship == rel
                and _scope_matches(rule.scope, f.scope)
            ]
            if any(f.state == ExposureState.CONFIRMED_PRESENT for f in matched_c):
                excluded_reasons.append(
                    PersonalFitReason(
                        code=f"country_present:{cc}:{rel.value}",
                        en=f"Excluded by personal country rule: confirmed {rel.value} in {cc}.",
                        ar=f"مستبعد بقاعدة بلد شخصية: علاقة {rel.value} مؤكدة في {cc}.",
                    )
                )
            elif not matched_c or any(f.state == ExposureState.UNKNOWN for f in matched_c):
                unknown_reasons.append(
                    PersonalFitReason(
                        code=f"country_unknown:{cc}:{rel.value}",
                        en=(
                            f"Country exposure {cc}/{rel.value} is UNKNOWN within documented scope "
                            "(regional sales or silence never prove absence)."
                        ),
                        ar=(
                            f"التعرض للبلد {cc}/{rel.value} غير معروف ضمن النطاق الموثق "
                            "(المبيعات الإقليمية أو السكوت لا يثبتان الغياب)."
                        ),
                    )
                )

    if excluded_reasons:
        return PersonalFitResult(
            status=PersonalFitStatus.EXCLUDED_BY_PERSONAL_RULE,
            reasons=tuple(excluded_reasons + unknown_reasons),
            base_verdict_unchanged=report.verdict.value,
            is_religious_ruling=False,
        )

    if unknown_reasons:
        if prefs.exclude_unknowns:
            return PersonalFitResult(
                status=PersonalFitStatus.EXCLUDED_BY_PERSONAL_UNKNOWN_POLICY,
                reasons=(
                    PersonalFitReason(
                        code="excluded_unknown_policy",
                        en=(
                            "Excluded solely by your personal 'exclude unknowns' setting — "
                            "this is NOT a religious compliance failure."
                        ),
                        ar=("استُبعد فقط بناءً على خيارك الشخصي لاستبعاد المجهول — ولا يُعد ذلك مخالفة شرعية."),
                    ),
                    *unknown_reasons,
                ),
                base_verdict_unchanged=report.verdict.value,
                is_religious_ruling=False,
            )
        return PersonalFitResult(
            status=PersonalFitStatus.UNKNOWN_EXPOSURE,
            reasons=tuple(unknown_reasons),
            base_verdict_unchanged=report.verdict.value,
            is_religious_ruling=False,
        )

    return PersonalFitResult(
        status=PersonalFitStatus.MATCHES_PREFERENCES,
        reasons=(),
        base_verdict_unchanged=report.verdict.value,
        is_religious_ruling=False,
    )


def export_preferences_json(prefs: PersonalPreferences) -> str:
    return json.dumps(prefs.model_dump(mode="json"), sort_keys=True, indent=2)


def import_preferences_json(raw: str) -> PersonalPreferences:
    return PersonalPreferences.model_validate_json(raw)


def reset_preferences() -> PersonalPreferences:
    return PersonalPreferences()
