"""Structural-first fund & ETF evaluator with nested cycle detection and un-normalized residuals."""

from __future__ import annotations

from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from openmizan.models.evidence import FactLocator
from openmizan.models.identity import SecurityIdentity
from openmizan.models.instruments import FundHoldingsBreakdown, NportFilingSummary
from openmizan.models.report import CheckEvidenceLink, CheckExplanation, EvaluationReport, EvidenceCoverage
from openmizan.models.rules import (
    BilingualText,
    CheckStatus,
    ImplementationStatus,
    SafeOperator,
)
from openmizan.rules.evaluator import aggregate_verdict, build_permanent_report_id
from openmizan.versions import APP_VERSION, DATA_VERSION, PARSER_VERSION, RULE_VERSION, SCHEMA_VERSION

AAOIFI_URL = "https://estandards.aaoifi.com/aaoifi-standards/ss-21-financial-paper-shares-and-bonds"


def _fmt_pct(val: Decimal) -> str:
    return f"{val.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)}%"


def _resolve_holdings_weights(
    summary: NportFilingSummary,
    holding_verdicts: dict[str, CheckStatus],
    nested_funds: dict[str, NportFilingSummary] | None,
    visited: set[str],
    scale: Decimal,
) -> tuple[Decimal, Decimal, Decimal, Decimal, Decimal, list[str], int]:
    """Resolve holdings recursively with cycle detection. Returns exact un-normalized weights."""
    pass_w = Decimal("0")
    fail_w = Decimal("0")
    unk_w = Decimal("0")
    short_w = Decimal("0")
    long_reported_w = Decimal("0")
    cycles: list[str] = []
    count = 0

    for h in summary.holdings:
        count += 1
        eff_pct = h.pct_val * scale
        if h.is_short or h.val_usd < Decimal("0") or h.pct_val < Decimal("0"):
            short_w += abs(eff_pct)
            fail_w += abs(eff_pct)
            continue

        long_reported_w += eff_pct
        if h.referenced_fund_id:
            ref_id = h.referenced_fund_id
            if ref_id in visited:
                cycles.append(f"{summary.fund_id}->{ref_id}")
                unk_w += eff_pct
                continue
            child = (nested_funds or {}).get(ref_id)
            if child is None:
                unk_w += eff_pct
                continue
            cp, cf, cu, cs, cl, ccyc, ccnt = _resolve_holdings_weights(
                child,
                holding_verdicts,
                nested_funds,
                visited | {ref_id},
                eff_pct / Decimal("100"),
            )
            pass_w += cp
            fail_w += cf
            unk_w += cu + max(Decimal("0"), eff_pct - cl)
            short_w += cs
            cycles.extend(ccyc)
            count += ccnt
            continue

        key_candidates = [k for k in (h.cusip, h.isin, h.lei, h.name) if k]
        resolved = CheckStatus.INSUFFICIENT_DATA
        for key in key_candidates:
            if key in holding_verdicts:
                resolved = holding_verdicts[key]
                break
        if resolved == CheckStatus.PASS:
            pass_w += eff_pct
        elif resolved == CheckStatus.FAIL:
            fail_w += eff_pct
        else:
            unk_w += eff_pct

    return pass_w, fail_w, unk_w, short_w, long_reported_w, cycles, count


def evaluate_fund(
    identity: SecurityIdentity,
    summary: NportFilingSummary,
    effective_time: datetime,
    *,
    mandate_verified_permissible: bool | None = None,
    holding_verdicts: dict[str, CheckStatus] | None = None,
    nested_funds: dict[str, NportFilingSummary] | None = None,
    is_leveraged_or_inverse: bool = False,
    data_origin: str = "REAL_SEC_NPORT_SNAPSHOT",
) -> tuple[EvaluationReport, FundHoldingsBreakdown]:
    """Evaluate a fund/ETF structurally FIRST, then aggregate holdings without normalizing away unknowns."""
    std_name = BilingualText(
        en="OpenMizan Fund Structure & Look-Through Screening (SS 21 Principles)",
        ar="فحص هيكلة الصناديق والمقتنيات (مبادئ المعيار الشرعي ٢١)",
    )
    loc = FactLocator(
        document_url=summary.source_url,
        accession=summary.accession,
        filing_form="NPORT-P",
        section="formData/fundInfo & invstOrSecs",
    )
    denom = summary.net_assets if summary.net_assets > Decimal("0") else summary.total_assets
    denom_name = "net_assets" if summary.net_assets > Decimal("0") else "total_assets"

    pass_w, fail_w, unk_w, short_w, long_reported_w, cycles, eval_cnt = _resolve_holdings_weights(
        summary,
        holding_verdicts or {},
        nested_funds,
        {summary.fund_id},
        Decimal("1"),
    )
    residual_w = max(Decimal("0"), Decimal("100") - long_reported_w)
    gross_lev = (summary.total_assets / denom) if denom > Decimal("0") else Decimal("0")
    lend_ratio = (
        (summary.aggregate_lent_value / denom) * Decimal("100") if denom > Decimal("0") else Decimal("0")
    )
    deriv_w = sum((abs(h.pct_val) for h in summary.holdings if h.is_derivative), Decimal("0"))
    has_lending_flag = summary.aggregate_lent_value > Decimal("0") or any(
        h.is_loan_by_fund for h in summary.holdings
    )
    has_deriv = deriv_w > Decimal("0") or any(h.is_derivative for h in summary.holdings)
    has_shorts = short_w > Decimal("0")
    has_leverage = is_leveraged_or_inverse or summary.total_borrowings > Decimal("0")

    breakdown = FundHoldingsBreakdown(
        fund_id=summary.fund_id,
        as_of_date=summary.report_period_date,
        denominator=denom_name,
        denominator_value=denom,
        pass_weight=pass_w,
        fail_weight=fail_w,
        unknown_weight=unk_w,
        unreported_residual_weight=residual_w,
        short_exposure_weight=short_w,
        gross_leverage_ratio=gross_lev,
        securities_lending_ratio=lend_ratio,
        derivatives_weight=deriv_w,
        circular_references_detected=tuple(sorted(set(cycles))),
        holding_count_evaluated=eval_cnt,
    )

    ev_link = CheckEvidenceLink(
        fact_key="nport_filing",
        display_value=f"{summary.series_id} ({summary.report_period_date.isoformat()})",
        currency="USD",
        period_end=summary.report_period_date,
        filed_date=summary.report_period_date,
        locator=loc,
        snapshot_sha256=summary.snapshot_sha256,
        source_is_live=False,
    )

    # 1. Mandate / Prospectus (never infers PASS solely from holdings)
    if mandate_verified_permissible is True:
        mandate_status = CheckStatus.PASS
        mandate_rat = BilingualText(
            en="Verified prospectus mandate permits only compliant structures.",
            ar="يؤكد دليل نشرة الإصدار الموثق التزام الصندوق بهياكل مباحة.",
        )
    elif mandate_verified_permissible is False:
        mandate_status = CheckStatus.FAIL
        mandate_rat = BilingualText(
            en="Fund mandate permits prohibited instruments or non-compliant strategies.",
            ar="يجيز نظام الصندوق أدوات محرمة أو استراتيجيات غير مطابقة.",
        )
    else:
        mandate_status = CheckStatus.PENDING_REVIEW
        mandate_rat = BilingualText(
            en="Fund mandate/prospectus requires verification; holdings alone never prove compliance.",
            ar="يلزم التحقق من نظام الصندوق ونشرة الإصدار؛ المقتنيات وحدها لا تثبت المطابقة.",
        )

    checks: list[CheckExplanation] = [
        CheckExplanation(
            check_id="fund_mandate_check",
            clause_id="fund/mandate",
            title=BilingualText(en="Fund Mandate & Prospectus", ar="نظام الصندوق ونشرة الإصدار"),
            status=mandate_status,
            mandatory=True,
            implementation_status=ImplementationStatus.PARTIAL,
            plain_rationale=mandate_rat,
            actual_inputs={"series_id": summary.series_id},
            symbolic_formula="mandate_verified_permissible == true",
            substituted_formula=f"mandate_verified_permissible={mandate_verified_permissible}",
            operator=SafeOperator.IS_TRUE,
            standard_name=std_name,
            clause_url=AAOIFI_URL,
            evidence_links=(ev_link,),
            effective_time=effective_time,
            data_as_of=summary.report_period_date,
            assumptions=BilingualText(
                en="Never infers a fund PASS solely from holdings.",
                ar="لا يُستنتج اجتياز الصندوق من مقتنياته وحدها أبداً.",
            ),
            unresolved_facts=() if mandate_verified_permissible is not None else ("mandate_prospectus",),
            reason_codes=("mandate_unverified",) if mandate_verified_permissible is None else ("mandate",),
        ),
        CheckExplanation(
            check_id="fund_leverage_check",
            clause_id="fund/leverage",
            title=BilingualText(en="Borrowing & Leverage", ar="الاقتراض والرافعة المالية"),
            status=CheckStatus.FAIL if has_leverage else CheckStatus.PASS,
            mandatory=True,
            implementation_status=ImplementationStatus.IMPLEMENTED,
            plain_rationale=BilingualText(
                en=(
                    f"Borrowings={summary.total_borrowings} USD, "
                    f"gross_leverage={gross_lev.quantize(Decimal('0.0001'))}x, "
                    f"leveraged_or_inverse={is_leveraged_or_inverse}."
                ),
                ar=(
                    f"الاقتراض={summary.total_borrowings} دولار، "
                    f"الرافعة الإجمالية={gross_lev.quantize(Decimal('0.0001'))}x، "
                    f"صندوق رافعة أو عكسي={is_leveraged_or_inverse}."
                ),
            ),
            actual_inputs={
                "total_borrowings": str(summary.total_borrowings),
                "gross_leverage_ratio": str(gross_lev.quantize(Decimal("0.0001"))),
            },
            symbolic_formula="total_borrowings == 0 && !is_leveraged_or_inverse",
            substituted_formula=f"borrowings={summary.total_borrowings}, lev_inv={is_leveraged_or_inverse}",
            display_result=f"{gross_lev.quantize(Decimal('0.0001'))}x",
            operator=SafeOperator.EQ,
            standard_name=std_name,
            clause_url=AAOIFI_URL,
            evidence_links=(ev_link,),
            effective_time=effective_time,
            data_as_of=summary.report_period_date,
            assumptions=BilingualText(
                en="Direct borrowing or leveraged/inverse structure fails structural check.",
                ar="الاقتراض المباشر أو الرافعة/الهيكلة العكسية يسببان رفض الفحص الهيكلي.",
            ),
            reason_codes=("leverage_detected",) if has_leverage else ("no_leverage_reported",),
        ),
        CheckExplanation(
            check_id="fund_securities_lending_check",
            clause_id="fund/lending",
            title=BilingualText(en="Securities Lending & Collateral", ar="إقراض الأوراق المالية والضمانات"),
            status=CheckStatus.FAIL if has_lending_flag else CheckStatus.PASS,
            mandatory=True,
            implementation_status=ImplementationStatus.IMPLEMENTED,
            plain_rationale=BilingualText(
                en=(
                    f"Securities lending active: {len(summary.borrowers)} borrower(s), "
                    f"aggregate lent={summary.aggregate_lent_value} USD ({_fmt_pct(lend_ratio)} of NAV)."
                    if has_lending_flag
                    else "No securities lending borrowers or loaned holdings reported."
                ),
                ar=(
                    f"تم رصد إقراض أوراق مالية لدى {len(summary.borrowers)} مقترض، "
                    f"القيمة الإجمالية={summary.aggregate_lent_value} دولار ({_fmt_pct(lend_ratio)})."
                    if has_lending_flag
                    else "لا توجد عمليات إقراض أوراق مالية مُبلّغ عنها."
                ),
            ),
            actual_inputs={"aggregate_lent_value": str(summary.aggregate_lent_value)},
            symbolic_formula="aggregate_lent_value == 0 && !any_loan_by_fund",
            substituted_formula=f"lent={summary.aggregate_lent_value}, borrowers={len(summary.borrowers)}",
            display_result=_fmt_pct(lend_ratio),
            operator=SafeOperator.EQ,
            standard_name=std_name,
            clause_url=AAOIFI_URL,
            evidence_links=(ev_link,),
            effective_time=effective_time,
            data_as_of=summary.report_period_date,
            assumptions=BilingualText(
                en="Conventional securities lending involves interest-bearing collateral/fees.",
                ar="يتضمن إقراض الأوراق المالية التقليدي ضمانات وعوائد ربوية.",
            ),
            reason_codes=("securities_lending_detected",) if has_lending_flag else ("no_lending",),
        ),
        CheckExplanation(
            check_id="fund_derivatives_check",
            clause_id="fund/derivatives",
            title=BilingualText(en="Derivatives Exposure", ar="التعرض للمشتقات المالية"),
            status=CheckStatus.FAIL if has_deriv else CheckStatus.PASS,
            mandatory=True,
            implementation_status=ImplementationStatus.IMPLEMENTED,
            plain_rationale=BilingualText(
                en=(
                    f"Conventional derivative exposure detected ({_fmt_pct(deriv_w)})."
                    if has_deriv
                    else "No derivative positions reported in parsed holdings."
                ),
                ar=(
                    f"تم رصد تعرض لمشتقات مالية تقليدية ({_fmt_pct(deriv_w)})."
                    if has_deriv
                    else "لم تُرصد مراكز مشتقات مالية في المقتنيات المحلَّلة."
                ),
            ),
            actual_inputs={"derivatives_weight": _fmt_pct(deriv_w)},
            symbolic_formula="derivatives_weight == 0",
            substituted_formula=f"derivatives_weight={deriv_w}",
            display_result=_fmt_pct(deriv_w),
            operator=SafeOperator.EQ,
            standard_name=std_name,
            clause_url=AAOIFI_URL,
            evidence_links=(ev_link,),
            effective_time=effective_time,
            data_as_of=summary.report_period_date,
            assumptions=BilingualText(
                en="No invented tolerance threshold; conventional derivatives fail check.",
                ar="دون حد تسامح مختلق؛ المشتقات التقليدية تُفشل الفحص.",
            ),
            reason_codes=("derivatives_detected",) if has_deriv else ("no_derivatives",),
        ),
        CheckExplanation(
            check_id="fund_short_selling_check",
            clause_id="fund/shorts",
            title=BilingualText(en="Short Positions", ar="مراكز البيع على المكشوف"),
            status=CheckStatus.FAIL if has_shorts else CheckStatus.PASS,
            mandatory=True,
            implementation_status=ImplementationStatus.IMPLEMENTED,
            plain_rationale=BilingualText(
                en=(
                    f"Short exposure detected ({_fmt_pct(short_w)})."
                    if has_shorts
                    else "No short positions detected in parsed holdings."
                ),
                ar=(
                    f"تم رصد مراكز بيع على المكشوف ({_fmt_pct(short_w)})."
                    if has_shorts
                    else "لم تُرصد مراكز بيع على المكشوف."
                ),
            ),
            actual_inputs={"short_exposure_weight": _fmt_pct(short_w)},
            symbolic_formula="short_exposure_weight == 0",
            substituted_formula=f"short_exposure_weight={short_w}",
            display_result=_fmt_pct(short_w),
            operator=SafeOperator.EQ,
            standard_name=std_name,
            clause_url=AAOIFI_URL,
            evidence_links=(ev_link,),
            effective_time=effective_time,
            data_as_of=summary.report_period_date,
            assumptions=BilingualText(
                en="Short positions reported separately and never netted against longs.",
                ar="تُعرض مراكز البيع على المكشوف بشكل مستقل ولا تُقاصّ مع المراكز الطويلة.",
            ),
            reason_codes=("short_positions_detected",) if has_shorts else ("no_shorts",),
        ),
        CheckExplanation(
            check_id="fund_holdings_coverage_check",
            clause_id="fund/holdings",
            title=BilingualText(
                en="Holdings Look-Through & Residual", ar="تحليل المقتنيات والوزن غير المعلن"
            ),
            status=(
                CheckStatus.FAIL
                if fail_w > Decimal("0")
                else (
                    CheckStatus.INSUFFICIENT_DATA
                    if residual_w > Decimal("0") or unk_w > Decimal("0") or cycles
                    else CheckStatus.PASS
                )
            ),
            mandatory=True,
            implementation_status=ImplementationStatus.IMPLEMENTED,
            plain_rationale=BilingualText(
                en=(
                    f"pass={_fmt_pct(pass_w)}, fail={_fmt_pct(fail_w)}, "
                    f"unknown={_fmt_pct(unk_w)}, unreported_residual={_fmt_pct(residual_w)}, "
                    f"cycles={len(breakdown.circular_references_detected)}."
                ),
                ar=(
                    f"مجتاز={_fmt_pct(pass_w)}، غير مجتاز={_fmt_pct(fail_w)}، "
                    f"غير معروف={_fmt_pct(unk_w)}، غير معلن={_fmt_pct(residual_w)}، "
                    f"دورات مرجعية={len(breakdown.circular_references_detected)}."
                ),
            ),
            actual_inputs={
                "pass_weight": _fmt_pct(pass_w),
                "fail_weight": _fmt_pct(fail_w),
                "unknown_weight": _fmt_pct(unk_w),
                "unreported_residual_weight": _fmt_pct(residual_w),
                "denominator": denom_name,
            },
            symbolic_formula="fail_weight == 0 && unknown_weight == 0 && unreported_residual_weight == 0",
            substituted_formula=f"fail={fail_w}, unk={unk_w}, residual={residual_w}, cycles={cycles}",
            display_result=_fmt_pct(residual_w),
            operator=SafeOperator.EQ,
            standard_name=std_name,
            clause_url=AAOIFI_URL,
            evidence_links=(ev_link,),
            effective_time=effective_time,
            data_as_of=summary.report_period_date,
            assumptions=BilingualText(
                en=(
                    "Unknown and unreported residual weights are NEVER normalized away; "
                    "zero invented tolerances."
                ),
                ar="لا يُحذف أو يُعاد تطبيع الأوزان المجهولة أو غير المعلنة أبداً دون هوامش تسامح مختلقة.",
            ),
            unresolved_facts=(
                (("circular_holding",) if cycles else ())
                + (("unreported_residual",) if residual_w > Decimal("0") else ())
                + (("unknown_holdings",) if unk_w > Decimal("0") else ())
            ),
            reason_codes=(
                (("circular_holding_detected",) if cycles else ())
                + (("unreported_residual_present",) if residual_w > Decimal("0") else ())
                + (("non_compliant_holding_detected",) if fail_w > Decimal("0") else ())
                + (("unknown_holdings_present",) if unk_w > Decimal("0") else ())
            )
            or ("all_holdings_verified_pass",),
        ),
    ]

    checks_tuple = tuple(checks)
    verdict, reasons = aggregate_verdict(checks_tuple)
    mandatory = [c for c in checks_tuple if c.mandatory]
    coverage = EvidenceCoverage(
        verified_mandatory_checks=sum(
            1 for c in mandatory if c.status in (CheckStatus.PASS, CheckStatus.FAIL)
        ),
        total_mandatory_checks=len(mandatory),
        applicable_checks=len(checks_tuple),
        not_applicable_checks=0,
        unresolved_checks=sum(1 for c in mandatory if c.status == CheckStatus.INSUFFICIENT_DATA),
        stale_checks=sum(1 for c in mandatory if c.status == CheckStatus.STALE),
        pending_review_checks=sum(1 for c in mandatory if c.status == CheckStatus.PENDING_REVIEW),
        unsupported_checks=sum(1 for c in mandatory if c.status == CheckStatus.UNSUPPORTED),
        price_dependent_checks_resolved=True,
    )
    report_id, url_path = build_permanent_report_id(
        instrument_id=identity.instrument_id,
        effective_time=effective_time,
        ruleset_id="openmizan-fund-ss21",
        rule_version=RULE_VERSION,
        data_version=DATA_VERSION,
        snapshot_hashes=(summary.snapshot_sha256,),
    )
    report = EvaluationReport(
        permanent_report_id=report_id,
        permanent_url_path=url_path,
        data_origin=data_origin,
        schema_version=SCHEMA_VERSION,
        rule_version=RULE_VERSION,
        data_version=DATA_VERSION,
        parser_version=PARSER_VERSION,
        app_version=APP_VERSION,
        ruleset_id="openmizan-fund-ss21",
        standard_name=std_name,
        standard_source_url=AAOIFI_URL,
        disclaimer=BilingualText(
            en="No fatwa, Shariah certification, or investment advice. Unreported residuals stay visible.",
            ar="ليست فتوى أو شهادة شرعية أو نصيحة استثمارية. تبقى الأوزان غير المعلنة ظاهرة دون إخفاء.",
        ),
        effective_time=effective_time,
        identity=identity,
        verdict=verdict,
        verdict_reasons=reasons,
        coverage=coverage,
        checks=checks_tuple,
        purification=None,
        snapshot_hashes=(summary.snapshot_sha256,),
    )
    return report, breakdown
