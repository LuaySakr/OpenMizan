"""Safe deterministic declarative rule evaluator using exact Decimal arithmetic."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from openmizan.models.evidence import Fact
from openmizan.models.identity import SecurityIdentity
from openmizan.models.report import (
    CheckEvidenceLink,
    CheckExplanation,
    EvaluationReport,
    EvidenceCoverage,
    PurificationDisclosure,
)
from openmizan.models.rules import (
    BilingualText,
    CheckStatus,
    ImplementationStatus,
    MissingDataPolicy,
    RuleCheckDefinition,
    RuleSet,
    SafeOperator,
    VerdictStatus,
)
from openmizan.versions import APP_VERSION, DATA_VERSION, PARSER_VERSION, SCHEMA_VERSION


def _to_decimal(val: Decimal | str | bool | None) -> Decimal | None:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, Decimal):
        return val
    try:
        return Decimal(val)
    except InvalidOperation:
        return None


def _fmt_ratio_pct(ratio: Decimal) -> str:
    """Format ratio for human display ONLY; comparisons always use unrounded Decimal."""
    pct = (ratio * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{pct}%"


def _fmt_exact(val: Decimal) -> str:
    normalized = val.normalize()
    return format(normalized, "f")


def _select_latest_eligible_fact(
    facts: list[Fact],
    fact_key: str,
    effective_time: datetime,
) -> Fact | None:
    """Select the latest non-look-ahead fact for fact_key (filed_date <= effective_time.date())."""
    cutoff = effective_time.date()
    candidates = [f for f in facts if f.fact_key == fact_key and f.filed_date <= cutoff]
    if not candidates:
        return None
    candidates.sort(
        key=lambda f: (
            f.period_end,
            f.filed_date,
            f.known_at,
            f.locator.accession or "",
            f.snapshot_sha256,
        )
    )
    return candidates[-1]


def _make_evidence_link(fact: Fact) -> CheckEvidenceLink:
    if isinstance(fact.value, Decimal):
        display_val = _fmt_exact(fact.value)
    elif fact.value is None:
        display_val = "null"
    else:
        display_val = str(fact.value)
    return CheckEvidenceLink(
        fact_key=fact.fact_key,
        display_value=display_val,
        currency=fact.currency,
        period_end=fact.period_end,
        filed_date=fact.filed_date,
        locator=fact.locator,
        snapshot_sha256=fact.snapshot_sha256,
        source_is_live=fact.source_is_live,
        correction_id=fact.correction_id,
        correction_reviewer=fact.correction_reviewer,
        correction_pr_url=fact.correction_pr_url,
    )


def _is_stale(fact: Fact, effective_time: datetime, max_age_days: int) -> bool:
    limit = min(fact.stale_after_days, max_age_days)
    age_days = (effective_time.date() - fact.period_end).days
    return age_days > limit


def _missing_status(policy: MissingDataPolicy) -> CheckStatus:
    return CheckStatus(policy.value)


def _evaluate_ratio_check(
    check: RuleCheckDefinition,
    ruleset: RuleSet,
    facts_by_key: dict[str, Fact],
    effective_time: datetime,
) -> CheckExplanation:
    assert check.numerator_fact is not None and check.denominator_fact is not None
    num_fact = facts_by_key.get(check.numerator_fact)
    den_fact = facts_by_key.get(check.denominator_fact)
    evidence = tuple(_make_evidence_link(f) for f in (num_fact, den_fact) if f is not None)
    threshold_dec = _to_decimal(check.threshold) if not isinstance(check.threshold, tuple) else None
    threshold_display = _fmt_ratio_pct(threshold_dec) if threshold_dec is not None else None
    assumptions = BilingualText(
        en=f"{check.source_requirement_note.en} {check.implementation_choice_note.en}",
        ar=f"{check.source_requirement_note.ar} {check.implementation_choice_note.ar}",
    )

    unresolved: list[str] = []
    inputs: dict[str, str] = {}
    if num_fact is None or num_fact.value is None:
        unresolved.append(check.numerator_fact)
    else:
        inputs[check.numerator_fact] = (
            f"{_fmt_exact(num_fact.value)} {num_fact.currency or ''}".strip()
            if isinstance(num_fact.value, Decimal)
            else str(num_fact.value)
        )
    if den_fact is None or den_fact.value is None:
        unresolved.append(check.denominator_fact)
    else:
        inputs[check.denominator_fact] = (
            f"{_fmt_exact(den_fact.value)} {den_fact.currency or ''}".strip()
            if isinstance(den_fact.value, Decimal)
            else str(den_fact.value)
        )

    if unresolved or num_fact is None or den_fact is None or threshold_dec is None:
        return CheckExplanation(
            check_id=check.check_id,
            clause_id=check.clause_id,
            title=check.title,
            status=_missing_status(check.missing_data_policy),
            mandatory=check.mandatory,
            implementation_status=check.implementation_status,
            plain_rationale=check.unknown_template,
            actual_inputs=inputs,
            symbolic_formula=check.symbolic_formula,
            substituted_formula=f"missing({', '.join(unresolved)})",
            operator=check.operator,
            threshold_display=threshold_display,
            standard_name=ruleset.standard_name,
            clause_url=check.source_url,
            evidence_links=evidence,
            effective_time=effective_time,
            data_as_of=max((f.period_end for f in (num_fact, den_fact) if f is not None), default=None),
            assumptions=assumptions,
            unresolved_facts=tuple(unresolved),
            reason_codes=("missing_required_fact",),
        )

    num_val = _to_decimal(num_fact.value)
    den_val = _to_decimal(den_fact.value)
    if num_val is None or den_val is None:
        return CheckExplanation(
            check_id=check.check_id,
            clause_id=check.clause_id,
            title=check.title,
            status=CheckStatus.INSUFFICIENT_DATA,
            mandatory=check.mandatory,
            implementation_status=check.implementation_status,
            plain_rationale=check.unknown_template,
            actual_inputs=inputs,
            symbolic_formula=check.symbolic_formula,
            substituted_formula="non_numeric_input",
            operator=check.operator,
            threshold_display=threshold_display,
            standard_name=ruleset.standard_name,
            clause_url=check.source_url,
            evidence_links=evidence,
            effective_time=effective_time,
            data_as_of=min(num_fact.period_end, den_fact.period_end),
            assumptions=assumptions,
            unresolved_facts=(check.numerator_fact, check.denominator_fact),
            reason_codes=("non_numeric_input",),
        )

    if num_fact.currency and den_fact.currency and num_fact.currency.upper() != den_fact.currency.upper():
        return CheckExplanation(
            check_id=check.check_id,
            clause_id=check.clause_id,
            title=check.title,
            status=CheckStatus.INSUFFICIENT_DATA,
            mandatory=check.mandatory,
            implementation_status=check.implementation_status,
            plain_rationale=BilingualText(
                en=(
                    f"Currency mismatch between {check.numerator_fact} ({num_fact.currency}) "
                    f"and {check.denominator_fact} ({den_fact.currency}); FX conversion required."
                ),
                ar=(
                    f"عدم تطابق العملة بين {check.numerator_fact} ({num_fact.currency}) "
                    f"و {check.denominator_fact} ({den_fact.currency})؛ يلزم تحويل العملة أولاً."
                ),
            ),
            actual_inputs=inputs,
            symbolic_formula=check.symbolic_formula,
            substituted_formula=(
                f"{_fmt_exact(num_val)} {num_fact.currency} / {_fmt_exact(den_val)} {den_fact.currency}"
            ),
            operator=check.operator,
            threshold_display=threshold_display,
            standard_name=ruleset.standard_name,
            clause_url=check.source_url,
            evidence_links=evidence,
            effective_time=effective_time,
            data_as_of=min(num_fact.period_end, den_fact.period_end),
            assumptions=assumptions,
            unresolved_facts=(f"fx:{num_fact.currency}->{den_fact.currency}",),
            reason_codes=("currency_mismatch",),
        )

    if den_val <= Decimal("0"):
        return CheckExplanation(
            check_id=check.check_id,
            clause_id=check.clause_id,
            title=check.title,
            status=CheckStatus.INSUFFICIENT_DATA,
            mandatory=check.mandatory,
            implementation_status=check.implementation_status,
            plain_rationale=BilingualText(
                en=(
                    f"Denominator {check.denominator_fact} is non-positive "
                    f"({_fmt_exact(den_val)}); ratio undefined."
                ),
                ar=f"المقام {check.denominator_fact} غير موجب ({_fmt_exact(den_val)})؛ النسبة غير معرّفة.",
            ),
            actual_inputs=inputs,
            symbolic_formula=check.symbolic_formula,
            substituted_formula=f"{_fmt_exact(num_val)} / {_fmt_exact(den_val)}",
            operator=check.operator,
            threshold_display=threshold_display,
            standard_name=ruleset.standard_name,
            clause_url=check.source_url,
            evidence_links=evidence,
            effective_time=effective_time,
            data_as_of=min(num_fact.period_end, den_fact.period_end),
            assumptions=assumptions,
            unresolved_facts=(check.denominator_fact,),
            reason_codes=("non_positive_denominator",),
        )

    # Exact comparison BEFORE rounding (multiply cross-terms to avoid finite Decimal division rounding error!)
    if check.operator == SafeOperator.RATIO_LTE:
        passed = num_val <= (threshold_dec * den_val)
        op_symbol = "<="
    elif check.operator == SafeOperator.RATIO_LT:
        passed = num_val < (threshold_dec * den_val)
        op_symbol = "<"
    else:
        raise ValueError(f"Unsupported ratio operator: {check.operator}")

    raw_ratio = num_val / den_val
    stale = _is_stale(num_fact, effective_time, check.stale_after_days) or _is_stale(
        den_fact, effective_time, check.stale_after_days
    )
    if stale:
        status = CheckStatus.STALE
        rationale = check.stale_template
        reasons: tuple[str, ...] = ("stale_evidence",)
    elif not passed:
        status = CheckStatus.FAIL
        rationale = check.fail_template
        reasons = ("lower_bound_threshold_exceeded",) if not num_fact.is_verified else ("threshold_exceeded",)
    elif not num_fact.is_verified:
        status = CheckStatus.INSUFFICIENT_DATA
        rationale = check.unknown_template
        reasons = ("unverified_partial_numerator",)
    else:
        status = CheckStatus.PASS
        rationale = check.pass_template
        reasons = ("within_threshold",)

    if check.implementation_status != ImplementationStatus.IMPLEMENTED and status == CheckStatus.PASS:
        status = CheckStatus.PENDING_REVIEW
        rationale = check.unknown_template
        reasons = ("partial_implementation",)

    substituted = (
        f"{_fmt_exact(num_val)} / {_fmt_exact(den_val)} = "
        f"{_fmt_exact(raw_ratio)} {op_symbol} {_fmt_exact(threshold_dec)}"
    )
    return CheckExplanation(
        check_id=check.check_id,
        clause_id=check.clause_id,
        title=check.title,
        status=status,
        mandatory=check.mandatory,
        implementation_status=check.implementation_status,
        plain_rationale=rationale,
        actual_inputs=inputs,
        symbolic_formula=check.symbolic_formula,
        substituted_formula=substituted,
        raw_result=raw_ratio,
        display_result=_fmt_ratio_pct(raw_ratio),
        operator=check.operator,
        threshold_display=threshold_display,
        standard_name=ruleset.standard_name,
        clause_url=check.source_url,
        evidence_links=evidence,
        effective_time=effective_time,
        data_as_of=min(num_fact.period_end, den_fact.period_end),
        assumptions=assumptions,
        unresolved_facts=(),
        reason_codes=reasons,
    )


def _evaluate_scalar_check(
    check: RuleCheckDefinition,
    ruleset: RuleSet,
    facts_by_key: dict[str, Fact],
    effective_time: datetime,
) -> CheckExplanation:
    key = check.fact_key or (check.required_facts[0] if check.required_facts else "")
    fact = facts_by_key.get(key)
    evidence = (_make_evidence_link(fact),) if fact is not None else ()
    assumptions = BilingualText(
        en=f"{check.source_requirement_note.en} {check.implementation_choice_note.en}",
        ar=f"{check.source_requirement_note.ar} {check.implementation_choice_note.ar}",
    )
    threshold_display = None if check.threshold is None else str(check.threshold)
    inputs: dict[str, str] = {}
    if fact is not None and fact.value is not None:
        inputs[key] = _fmt_exact(fact.value) if isinstance(fact.value, Decimal) else str(fact.value)

    if fact is None or fact.value is None:
        return CheckExplanation(
            check_id=check.check_id,
            clause_id=check.clause_id,
            title=check.title,
            status=_missing_status(check.missing_data_policy),
            mandatory=check.mandatory,
            implementation_status=check.implementation_status,
            plain_rationale=check.unknown_template,
            actual_inputs=inputs,
            symbolic_formula=check.symbolic_formula,
            substituted_formula=f"missing({key})",
            operator=check.operator,
            threshold_display=threshold_display,
            standard_name=ruleset.standard_name,
            clause_url=check.source_url,
            evidence_links=evidence,
            effective_time=effective_time,
            assumptions=assumptions,
            unresolved_facts=(key,) if key else (),
            reason_codes=("missing_required_fact",),
        )

    if check.requires_verified_fact and not fact.is_verified:
        return CheckExplanation(
            check_id=check.check_id,
            clause_id=check.clause_id,
            title=check.title,
            status=CheckStatus.PENDING_REVIEW,
            mandatory=check.mandatory,
            implementation_status=check.implementation_status,
            plain_rationale=check.unknown_template,
            actual_inputs=inputs,
            symbolic_formula=check.symbolic_formula,
            substituted_formula=f"unverified({key}={fact.value})",
            operator=check.operator,
            threshold_display=threshold_display,
            standard_name=ruleset.standard_name,
            clause_url=check.source_url,
            evidence_links=evidence,
            effective_time=effective_time,
            data_as_of=fact.period_end,
            assumptions=assumptions,
            unresolved_facts=(key,),
            reason_codes=("unverified_evidence",),
        )

    if _is_stale(fact, effective_time, check.stale_after_days):
        return CheckExplanation(
            check_id=check.check_id,
            clause_id=check.clause_id,
            title=check.title,
            status=CheckStatus.STALE,
            mandatory=check.mandatory,
            implementation_status=check.implementation_status,
            plain_rationale=check.stale_template,
            actual_inputs=inputs,
            symbolic_formula=check.symbolic_formula,
            substituted_formula=f"stale({key}, period_end={fact.period_end.isoformat()})",
            operator=check.operator,
            threshold_display=threshold_display,
            standard_name=ruleset.standard_name,
            clause_url=check.source_url,
            evidence_links=evidence,
            effective_time=effective_time,
            data_as_of=fact.period_end,
            assumptions=assumptions,
            reason_codes=("stale_evidence",),
        )

    val = fact.value
    thr = check.threshold
    op = check.operator
    if op == SafeOperator.IS_TRUE:
        passed = val is True
    elif op == SafeOperator.IS_FALSE:
        passed = val is False
    elif op == SafeOperator.EQ:
        passed = val == thr
    elif op == SafeOperator.NEQ:
        passed = val != thr
    elif op == SafeOperator.IN and isinstance(thr, tuple):
        passed = str(val) in thr
    elif op == SafeOperator.NOT_IN and isinstance(thr, tuple):
        passed = str(val) not in thr
    else:
        val_d = _to_decimal(val)
        thr_d = _to_decimal(thr) if not isinstance(thr, tuple) else None
        if val_d is None or thr_d is None:
            return CheckExplanation(
                check_id=check.check_id,
                clause_id=check.clause_id,
                title=check.title,
                status=CheckStatus.INSUFFICIENT_DATA,
                mandatory=check.mandatory,
                implementation_status=check.implementation_status,
                plain_rationale=check.unknown_template,
                actual_inputs=inputs,
                symbolic_formula=check.symbolic_formula,
                substituted_formula="invalid_comparison_types",
                operator=op,
                threshold_display=threshold_display,
                standard_name=ruleset.standard_name,
                clause_url=check.source_url,
                evidence_links=evidence,
                effective_time=effective_time,
                data_as_of=fact.period_end,
                assumptions=assumptions,
                reason_codes=("invalid_comparison_types",),
            )
        if op == SafeOperator.LTE:
            passed = val_d <= thr_d
        elif op == SafeOperator.LT:
            passed = val_d < thr_d
        elif op == SafeOperator.GTE:
            passed = val_d >= thr_d
        elif op == SafeOperator.GT:
            passed = val_d > thr_d
        else:
            raise ValueError(f"Unsupported operator: {op}")

    if passed and check.implementation_status != ImplementationStatus.IMPLEMENTED:
        status = CheckStatus.PENDING_REVIEW
        rationale = check.unknown_template
        reasons: tuple[str, ...] = ("partial_implementation",)
    elif passed:
        status = CheckStatus.PASS
        rationale = check.pass_template
        reasons = ("condition_satisfied",)
    else:
        status = CheckStatus.FAIL
        rationale = check.fail_template
        reasons = ("condition_failed",)

    return CheckExplanation(
        check_id=check.check_id,
        clause_id=check.clause_id,
        title=check.title,
        status=status,
        mandatory=check.mandatory,
        implementation_status=check.implementation_status,
        plain_rationale=rationale,
        actual_inputs=inputs,
        symbolic_formula=check.symbolic_formula,
        substituted_formula=f"{key}={val} ({op.value} {thr})",
        display_result=str(val),
        operator=op,
        threshold_display=threshold_display,
        standard_name=ruleset.standard_name,
        clause_url=check.source_url,
        evidence_links=evidence,
        effective_time=effective_time,
        data_as_of=fact.period_end,
        assumptions=assumptions,
        reason_codes=reasons,
    )


def compute_purification(
    ruleset: RuleSet,
    facts_by_key: dict[str, Fact],
) -> PurificationDisclosure | None:
    if not ruleset.purification_enabled:
        return None
    proh_fact = facts_by_key.get(ruleset.purification_prohibited_income_fact)
    shares_fact = facts_by_key.get(ruleset.purification_shares_fact)
    proh_val = _to_decimal(proh_fact.value) if proh_fact else None
    shares_val = _to_decimal(shares_fact.value) if shares_fact else None

    if proh_val is None or shares_val is None or shares_val <= Decimal("0"):
        return PurificationDisclosure(
            applicable=False,
            prohibited_income=proh_val,
            total_shares_outstanding=shares_val,
            currency=proh_fact.currency if proh_fact else None,
            note=BilingualText(
                en=(
                    "Purification per share cannot be computed until verified prohibited "
                    "income and share count are available."
                ),
                ar=(
                    "لا يمكن احتساب مبلغ التطهير للسهم حتى تتوفر بيانات "
                    "الإيرادات المحرمة وعدد الأسهم الموثقة."
                ),
            ),
        )

    per_share = proh_val / shares_val
    ccy = proh_fact.currency if proh_fact else ""
    display = f"{per_share.quantize(Decimal('0.000001'), rounding=ROUND_HALF_UP)} {ccy or ''}".strip()
    return PurificationDisclosure(
        applicable=proh_val > Decimal("0"),
        prohibited_income=proh_val,
        total_shares_outstanding=shares_val,
        currency=ccy or None,
        per_share_amount=per_share,
        per_share_display=display,
        note=BilingualText(
            en="Under Clause 3/4/6, holders at period end must cleanse the prohibited portion per share.",
            ar="وفق البند 3/4/6، يجب على حامل السهم في نهاية الفترة المالية تطهير الحصة المحرمة لكل سهم.",
        ),
    )


def aggregate_verdict(checks: tuple[CheckExplanation, ...]) -> tuple[VerdictStatus, tuple[str, ...]]:
    """Aggregate mandatory check statuses. Empty ruleset NEVER passes; mandatory FAIL overrides unknowns."""
    applicable = [c for c in checks if c.status != CheckStatus.NOT_APPLICABLE]
    if not applicable:
        return VerdictStatus.UNSUPPORTED, ("empty_or_inapplicable_ruleset",)

    mandatory = [c for c in applicable if c.mandatory]
    if not mandatory:
        return VerdictStatus.UNSUPPORTED, ("no_mandatory_checks_defined",)

    fail_ids = [c.check_id for c in mandatory if c.status == CheckStatus.FAIL]
    if fail_ids:
        all_reasons = [f"fail:{cid}" for cid in fail_ids]
        all_reasons.extend(
            f"{c.status.value.lower()}:{c.check_id}"
            for c in mandatory
            if c.status not in (CheckStatus.PASS, CheckStatus.FAIL)
        )
        return VerdictStatus.FAIL, tuple(all_reasons)

    for status_enum, verdict_enum in (
        (CheckStatus.UNSUPPORTED, VerdictStatus.UNSUPPORTED),
        (CheckStatus.STALE, VerdictStatus.STALE),
        (CheckStatus.PENDING_REVIEW, VerdictStatus.PENDING_REVIEW),
        (CheckStatus.INSUFFICIENT_DATA, VerdictStatus.INSUFFICIENT_DATA),
    ):
        matched = [c.check_id for c in mandatory if c.status == status_enum]
        if matched:
            reasons = tuple(
                f"{c.status.value.lower()}:{c.check_id}" for c in mandatory if c.status != CheckStatus.PASS
            )
            return verdict_enum, reasons

    # Guard against partial/unimplemented mandatory checks ever yielding PASS.
    partial = [c.check_id for c in mandatory if c.implementation_status != ImplementationStatus.IMPLEMENTED]
    if partial:
        return VerdictStatus.PENDING_REVIEW, tuple(f"partial_impl:{cid}" for cid in partial)

    return VerdictStatus.PASS, ("all_mandatory_checks_passed",)


def build_permanent_report_id(
    instrument_id: str,
    effective_time: datetime,
    ruleset_id: str,
    rule_version: str,
    data_version: str,
    snapshot_hashes: tuple[str, ...],
) -> tuple[str, str]:
    payload = {
        "instrument_id": instrument_id,
        "effective_time": effective_time.isoformat(),
        "schema_version": SCHEMA_VERSION,
        "ruleset_id": ruleset_id,
        "rule_version": rule_version,
        "data_version": data_version,
        "parser_version": PARSER_VERSION,
        "snapshot_hashes": list(snapshot_hashes),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()[:12]
    eff_date = effective_time.date().isoformat()
    report_id = f"{instrument_id}-{eff_date}-{digest}"
    url_path = f"/reports/{SCHEMA_VERSION}/{rule_version}/{instrument_id}/{eff_date}/{digest}"
    return report_id, url_path


def evaluate_ruleset(
    identity: SecurityIdentity,
    facts: list[Fact],
    ruleset: RuleSet,
    effective_time: datetime,
    data_origin: str = "FIXTURE",
    extra_checks: tuple[CheckExplanation, ...] = (),
) -> EvaluationReport:
    """Evaluate a declarative ruleset deterministically over immutable dated facts."""
    all_keys = sorted({f.fact_key for f in facts})
    facts_by_key: dict[str, Fact] = {}
    for k in all_keys:
        selected = _select_latest_eligible_fact(facts, k, effective_time)
        if selected is not None:
            facts_by_key[k] = selected

    results: list[CheckExplanation] = list(extra_checks)
    for check in ruleset.checks:
        if identity.instrument_family.value not in check.applies_to_families:
            results.append(
                CheckExplanation(
                    check_id=check.check_id,
                    clause_id=check.clause_id,
                    title=check.title,
                    status=CheckStatus.NOT_APPLICABLE,
                    mandatory=check.mandatory,
                    implementation_status=check.implementation_status,
                    plain_rationale=BilingualText(
                        en=f"Not applicable to instrument family {identity.instrument_family.value}.",
                        ar=f"غير مطبق على فئة الأداة {identity.instrument_family.value}.",
                    ),
                    actual_inputs={},
                    symbolic_formula=check.symbolic_formula,
                    substituted_formula="not_applicable",
                    operator=check.operator,
                    standard_name=ruleset.standard_name,
                    clause_url=check.source_url,
                    effective_time=effective_time,
                    assumptions=check.source_requirement_note,
                    reason_codes=("instrument_family_not_applicable",),
                )
            )
            continue

        if check.implementation_status == ImplementationStatus.UNIMPLEMENTED:
            results.append(
                CheckExplanation(
                    check_id=check.check_id,
                    clause_id=check.clause_id,
                    title=check.title,
                    status=CheckStatus.UNSUPPORTED,
                    mandatory=check.mandatory,
                    implementation_status=check.implementation_status,
                    plain_rationale=check.unknown_template,
                    actual_inputs={},
                    symbolic_formula=check.symbolic_formula,
                    substituted_formula="unimplemented",
                    operator=check.operator,
                    standard_name=ruleset.standard_name,
                    clause_url=check.source_url,
                    effective_time=effective_time,
                    assumptions=check.implementation_choice_note,
                    reason_codes=("unimplemented_check",),
                )
            )
            continue

        if check.operator in (SafeOperator.RATIO_LTE, SafeOperator.RATIO_LT):
            results.append(_evaluate_ratio_check(check, ruleset, facts_by_key, effective_time))
        else:
            results.append(_evaluate_scalar_check(check, ruleset, facts_by_key, effective_time))

    checks_tuple = tuple(results)
    verdict, verdict_reasons = aggregate_verdict(checks_tuple)

    applicable = [c for c in checks_tuple if c.status != CheckStatus.NOT_APPLICABLE]
    mandatory = [c for c in applicable if c.mandatory]
    price_checks = [
        c for c in mandatory if "market_cap" in c.actual_inputs or "market_cap" in c.unresolved_facts
    ]
    price_resolved = bool(price_checks) and all(
        c.status in (CheckStatus.PASS, CheckStatus.FAIL) for c in price_checks
    )

    coverage = EvidenceCoverage(
        verified_mandatory_checks=sum(
            1 for c in mandatory if c.status in (CheckStatus.PASS, CheckStatus.FAIL)
        ),
        total_mandatory_checks=len(mandatory),
        applicable_checks=len(applicable),
        not_applicable_checks=len(checks_tuple) - len(applicable),
        unresolved_checks=sum(1 for c in mandatory if c.status == CheckStatus.INSUFFICIENT_DATA),
        stale_checks=sum(1 for c in mandatory if c.status == CheckStatus.STALE),
        pending_review_checks=sum(1 for c in mandatory if c.status == CheckStatus.PENDING_REVIEW),
        unsupported_checks=sum(1 for c in mandatory if c.status == CheckStatus.UNSUPPORTED),
        price_dependent_checks_resolved=price_resolved,
    )

    snapshot_hashes = tuple(sorted({f.snapshot_sha256 for f in facts_by_key.values()}))
    report_id, url_path = build_permanent_report_id(
        instrument_id=identity.instrument_id,
        effective_time=effective_time,
        ruleset_id=ruleset.ruleset_id,
        rule_version=ruleset.rule_version,
        data_version=DATA_VERSION,
        snapshot_hashes=snapshot_hashes,
    )

    return EvaluationReport(
        permanent_report_id=report_id,
        permanent_url_path=url_path,
        data_origin=data_origin,
        schema_version=SCHEMA_VERSION,
        rule_version=ruleset.rule_version,
        data_version=DATA_VERSION,
        parser_version=PARSER_VERSION,
        app_version=APP_VERSION,
        ruleset_id=ruleset.ruleset_id,
        standard_name=ruleset.standard_name,
        standard_source_url=ruleset.source_url,
        disclaimer=ruleset.disclaimer,
        effective_time=effective_time,
        identity=identity,
        verdict=verdict,
        verdict_reasons=verdict_reasons,
        coverage=coverage,
        checks=checks_tuple,
        purification=compute_purification(ruleset, facts_by_key),
        snapshot_hashes=snapshot_hashes,
    )


def canonical_report_json(report: EvaluationReport) -> str:
    """Serialize report to deterministic canonical JSON for reproducibility checks."""
    return json.dumps(
        report.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
