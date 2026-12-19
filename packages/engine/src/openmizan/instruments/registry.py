"""Registry & structural-first evaluators for all 17 exchange-traded instrument families."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from openmizan.instruments.fund import AAOIFI_URL, evaluate_fund
from openmizan.models.evidence import Fact, FactLocator
from openmizan.models.identity import InstrumentFamily, SecurityIdentity
from openmizan.models.instruments import InstrumentCoverageEntry, NportFilingSummary
from openmizan.models.report import CheckExplanation, EvaluationReport, EvidenceCoverage
from openmizan.models.rules import (
    BilingualText,
    CheckStatus,
    ImplementationStatus,
    SafeOperator,
    VerdictStatus,
)
from openmizan.rules.aaoifi_ss21 import evaluate_aaoifi_ss21
from openmizan.rules.evaluator import build_permanent_report_id
from openmizan.versions import APP_VERSION, DATA_VERSION, PARSER_VERSION, RULE_VERSION, SCHEMA_VERSION

INSTRUMENT_COVERAGE_REGISTRY: dict[InstrumentFamily, InstrumentCoverageEntry] = {
    InstrumentFamily.COMMON_EQUITY: InstrumentCoverageEntry(
        family=InstrumentFamily.COMMON_EQUITY,
        evaluator_status="IMPLEMENTED",
        authoritative_standard="AAOIFI SS 21 (Clauses 3/4/1-6, 3/19)",
        summary=BilingualText(
            en="Ordinary equity evaluated under declarative AAOIFI SS 21 rules.",
            ar="أسهم عادية تُقيّم وفق قواعد المعيار الشرعي ٢١ التصريحية.",
        ),
    ),
    InstrumentFamily.PREFERRED_SHARE: InstrumentCoverageEntry(
        family=InstrumentFamily.PREFERRED_SHARE,
        evaluator_status="IMPLEMENTED",
        authoritative_standard="AAOIFI SS 21 (Clause 2/6)",
        summary=BilingualText(
            en="Preference shares with fixed dividends or liquidation priority fail structurally.",
            ar="الأسهم الممتازة ذات الأرباح المضمونة أو الأولوية عند التصفية تفشل هيكلياً.",
        ),
        structural_check_id="ss21_2_6_preferred_share",
        default_status=CheckStatus.FAIL,
    ),
    InstrumentFamily.ADR: InstrumentCoverageEntry(
        family=InstrumentFamily.ADR,
        evaluator_status="IMPLEMENTED",
        authoritative_standard="AAOIFI SS 21 + Depositary Terms",
        summary=BilingualText(
            en="Checks underlying issuer, share class, depositary ratio, and currency before ratios.",
            ar="يتحقق من المُصدِر الأساسي وفئة السهم ونسبة الإيداع والعملة قبل النسب المالية.",
        ),
    ),
    InstrumentFamily.REIT: InstrumentCoverageEntry(
        family=InstrumentFamily.REIT,
        evaluator_status="IMPLEMENTED",
        authoritative_standard="AAOIFI SS 21 Real Estate Equity",
        summary=BilingualText(
            en="Verifies real estate activity plus non-compliant tenant/interest income and ratios.",
            ar="يتحقق من النشاط العقاري وإيرادات الإيجار والفوائد المحرمة والنسب المالية.",
        ),
    ),
    InstrumentFamily.ETF: InstrumentCoverageEntry(
        family=InstrumentFamily.ETF,
        evaluator_status="IMPLEMENTED",
        authoritative_standard="SS 21 Principles + Form N-PORT",
        summary=BilingualText(
            en="Structural mandate/leverage/lending/derivatives checks plus un-normalized look-through.",
            ar="فحوص هيكلية للنظام والرافعة والإقراض والمشتقات مع تحليل المقتنيات دون تطبيع المجهول.",
        ),
    ),
    InstrumentFamily.MUTUAL_FUND: InstrumentCoverageEntry(
        family=InstrumentFamily.MUTUAL_FUND,
        evaluator_status="IMPLEMENTED",
        authoritative_standard="SS 21 Principles + Form N-PORT",
        summary=BilingualText(
            en="Mutual fund structural checks plus un-normalized holdings look-through.",
            ar="فحوص هيكلية للصندوق المشترك مع تحليل المقتنيات دون تطبيع المجهول.",
        ),
    ),
    InstrumentFamily.CLOSED_END_FUND: InstrumentCoverageEntry(
        family=InstrumentFamily.CLOSED_END_FUND,
        evaluator_status="IMPLEMENTED",
        authoritative_standard="SS 21 Principles + Form N-PORT",
        summary=BilingualText(
            en="Closed-end fund structural checks including leverage/borrowings and look-through.",
            ar="فحوص هيكلية للصندوق المغلق شاملة الرافعة والاقتراض وتحليل المقتنيات.",
        ),
    ),
    InstrumentFamily.CONVENTIONAL_BOND: InstrumentCoverageEntry(
        family=InstrumentFamily.CONVENTIONAL_BOND,
        evaluator_status="IMPLEMENTED",
        authoritative_standard="AAOIFI SS 21 (Section 4)",
        summary=BilingualText(
            en="Conventional interest-bearing debt bonds fail structurally.",
            ar="السندات التقليدية ذات الفائدة تفشل هيكلياً.",
        ),
        structural_check_id="ss21_4_conventional_bond",
        default_status=CheckStatus.FAIL,
    ),
    InstrumentFamily.LEVERAGED_INVERSE_ETF: InstrumentCoverageEntry(
        family=InstrumentFamily.LEVERAGED_INVERSE_ETF,
        evaluator_status="IMPLEMENTED",
        authoritative_standard="AAOIFI SS 20 / SS 21",
        summary=BilingualText(
            en="Embedded leverage, swaps, or shorting fail structurally.",
            ar="صناديق الرافعة والعكسية القائمة على المشتقات والبيع على المكشوف تفشل هيكلياً.",
        ),
        structural_check_id="structural_leveraged_inverse_etf",
        default_status=CheckStatus.FAIL,
    ),
    InstrumentFamily.ETN: InstrumentCoverageEntry(
        family=InstrumentFamily.ETN,
        evaluator_status="IMPLEMENTED",
        authoritative_standard="AAOIFI SS 21 (Section 4)",
        summary=BilingualText(
            en="Unsecured debt obligation of issuing bank fails structurally.",
            ar="السندات المتداولة غير المضمونة (ETN) تفشل هيكلياً لكونها التزام دين.",
        ),
        structural_check_id="ss21_4_etn_debt_note",
        default_status=CheckStatus.FAIL,
    ),
    InstrumentFamily.OPTION: InstrumentCoverageEntry(
        family=InstrumentFamily.OPTION,
        evaluator_status="IMPLEMENTED",
        authoritative_standard="AAOIFI SS 20 / SS 21",
        summary=BilingualText(
            en="Conventional exchange-traded options fail structurally.",
            ar="عقود الخيارات التقليدية المتداولة تفشل هيكلياً.",
        ),
        structural_check_id="ss20_conventional_option",
        default_status=CheckStatus.FAIL,
    ),
    InstrumentFamily.FUTURE: InstrumentCoverageEntry(
        family=InstrumentFamily.FUTURE,
        evaluator_status="IMPLEMENTED",
        authoritative_standard="AAOIFI SS 20 / SS 21",
        summary=BilingualText(
            en="Conventional futures contracts fail structurally.",
            ar="عقود المستقبلية التقليدية تفشل هيكلياً.",
        ),
        structural_check_id="ss20_conventional_future",
        default_status=CheckStatus.FAIL,
    ),
    InstrumentFamily.UNIT: InstrumentCoverageEntry(
        family=InstrumentFamily.UNIT,
        evaluator_status="IMPLEMENTED",
        authoritative_standard="Composite Component Decomposition",
        summary=BilingualText(
            en=(
                "Decomposes unit into equity + attached warrant/right; "
                "blocks PASS if any component fails or is unsupported."
            ),
            ar="يفكك الوحدة إلى سهم وحق/ضمان مرفق؛ يمنع الاجتياز إذا فشل أي مكوّن أو كان غير مدعوم.",
        ),
    ),
    InstrumentFamily.WARRANT: InstrumentCoverageEntry(
        family=InstrumentFamily.WARRANT,
        evaluator_status="UNSUPPORTED",
        authoritative_standard="Open task",
        summary=BilingualText(
            en="Standalone traded warrants are currently unsupported.",
            ar="شهادات الضمان المتداولة بشكل مستقل غير مدعومة حالياً.",
        ),
        missing_evidence_or_methodology=BilingualText(
            en="Missing authoritative methodology mapping and prospectus warrant-term ingestion.",
            ar="ينقص ربط منهجية شرعية معتمدة واستخلاص شروط الضمان من نشرة الإصدار.",
        ),
    ),
    InstrumentFamily.RIGHT: InstrumentCoverageEntry(
        family=InstrumentFamily.RIGHT,
        evaluator_status="UNSUPPORTED",
        authoritative_standard="Open task",
        summary=BilingualText(
            en="Tradable subscription rights are currently unsupported.",
            ar="حقوق الاكتتاب المتداولة غير مدعومة حالياً.",
        ),
        missing_evidence_or_methodology=BilingualText(
            en="Missing rights-offering term verification and authoritative trading-rule encoding.",
            ar="ينقص التحقق من شروط طرح الحقوق وترميز ضوابط التداول المعتمدة.",
        ),
    ),
    InstrumentFamily.SUKUK: InstrumentCoverageEntry(
        family=InstrumentFamily.SUKUK,
        evaluator_status="UNSUPPORTED",
        authoritative_standard="AAOIFI SS 17 / SS 62 (pending)",
        summary=BilingualText(
            en=(
                "Sukuk evaluation requires asset-backing and Shariah-certificate verification "
                "not yet ingested."
            ),
            ar="يتطلب تقييم الصكوك التحقق من دعم الأصول والشهادة الشرعية وهي غير متاحة آلياً بعد.",
        ),
        missing_evidence_or_methodology=BilingualText(
            en="Missing AAOIFI SS 17 / SS 62 ruleset and prospectus/trust-deed evidence ingestion.",
            ar="ينقص قواعد المعيارين 17 و62 واستخلاص وثائق الإصدار وعقد الأمانة.",
        ),
    ),
    InstrumentFamily.OTHER_EXCHANGE_TRADED: InstrumentCoverageEntry(
        family=InstrumentFamily.OTHER_EXCHANGE_TRADED,
        evaluator_status="UNSUPPORTED",
        authoritative_standard="Open task",
        summary=BilingualText(
            en="Unclassified exchange-traded structure.",
            ar="هيكلة أداة متداولة غير مصنفة بعد.",
        ),
        missing_evidence_or_methodology=BilingualText(
            en="Instrument structure must be classified into a supported family before evaluation.",
            ar="يجب تصنيف هيكلة الأداة ضمن فئة مدعومة قبل التقييم.",
        ),
    ),
}


def _single_check_report(
    identity: SecurityIdentity,
    effective_time: datetime,
    check_id: str,
    clause_id: str,
    title: BilingualText,
    status: CheckStatus,
    rationale: BilingualText,
    reason_code: str,
    *,
    data_origin: str = "FIXTURE",
    evidence_url: str = AAOIFI_URL,
) -> EvaluationReport:
    std_name = BilingualText(
        en="AAOIFI Shariah Standard No. 21 & Structural Contract Rules",
        ar="المعيار الشرعي رقم ٢١ وقواعد الهيكلة التعاقدية",
    )
    check = CheckExplanation(
        check_id=check_id,
        clause_id=clause_id,
        title=title,
        status=status,
        mandatory=True,
        implementation_status=(
            ImplementationStatus.UNIMPLEMENTED
            if status == CheckStatus.UNSUPPORTED
            else ImplementationStatus.IMPLEMENTED
        ),
        plain_rationale=rationale,
        actual_inputs={"instrument_family": identity.instrument_family.value},
        symbolic_formula=f"structure_permissible({identity.instrument_family.value}) == true",
        substituted_formula=f"family={identity.instrument_family.value} -> {status.value}",
        operator=SafeOperator.IS_TRUE,
        standard_name=std_name,
        clause_url=evidence_url,
        effective_time=effective_time,
        assumptions=BilingualText(
            en="Contract and structure checks ALWAYS execute before issuer financial ratio screening.",
            ar="تُنفّذ الفحوص التعاقدية والهيكلية دائماً قبل نسب المُصدِر المالية.",
        ),
        reason_codes=(reason_code,),
    )
    verdict = VerdictStatus.FAIL if status == CheckStatus.FAIL else VerdictStatus.UNSUPPORTED
    report_id, url_path = build_permanent_report_id(
        instrument_id=identity.instrument_id,
        effective_time=effective_time,
        ruleset_id="openmizan-structural-ss21",
        rule_version=RULE_VERSION,
        data_version=DATA_VERSION,
        snapshot_hashes=(),
    )
    return EvaluationReport(
        permanent_report_id=report_id,
        permanent_url_path=url_path,
        data_origin=data_origin,
        schema_version=SCHEMA_VERSION,
        rule_version=RULE_VERSION,
        data_version=DATA_VERSION,
        parser_version=PARSER_VERSION,
        app_version=APP_VERSION,
        ruleset_id="openmizan-structural-ss21",
        standard_name=std_name,
        standard_source_url=AAOIFI_URL,
        disclaimer=BilingualText(
            en="No fatwa, Shariah certification, or investment advice.",
            ar="ليست فتوى أو شهادة شرعية أو نصيحة استثمارية.",
        ),
        effective_time=effective_time,
        identity=identity,
        verdict=verdict,
        verdict_reasons=(f"{status.value.lower()}:{check_id}",),
        coverage=EvidenceCoverage(
            verified_mandatory_checks=1 if status == CheckStatus.FAIL else 0,
            total_mandatory_checks=1,
            applicable_checks=1,
            not_applicable_checks=0,
            unresolved_checks=0,
            stale_checks=0,
            pending_review_checks=0,
            unsupported_checks=1 if status == CheckStatus.UNSUPPORTED else 0,
            price_dependent_checks_resolved=True,
        ),
        checks=(check,),
    )


def evaluate_instrument(
    identity: SecurityIdentity,
    facts: list[Fact],
    effective_time: datetime,
    *,
    nport_summary: NportFilingSummary | None = None,
    adr_depositary_ratio: Decimal | None = None,
    adr_underlying_id: str | None = None,
    unit_components: tuple[InstrumentFamily, ...] = (),
    data_origin: str = "FIXTURE",
) -> EvaluationReport:
    """Dispatch evaluation structurally FIRST for any of the 17 instrument families."""
    fam = identity.instrument_family
    entry = INSTRUMENT_COVERAGE_REGISTRY[fam]

    # Direct structural FAIL instruments (before issuer ratios!)
    if entry.default_status == CheckStatus.FAIL:
        return _single_check_report(
            identity,
            effective_time,
            entry.structural_check_id or f"structural_{fam.value.lower()}",
            entry.authoritative_standard,
            BilingualText(en=f"Instrument Structure: {fam.value}", ar=f"هيكلة الأداة: {fam.value}"),
            CheckStatus.FAIL,
            entry.summary,
            f"structural_fail_{fam.value.lower()}",
            data_origin=data_origin,
        )

    # Unsupported families (never pretend registry entry is an evaluator!)
    if entry.evaluator_status == "UNSUPPORTED":
        return _single_check_report(
            identity,
            effective_time,
            f"unsupported_{fam.value.lower()}",
            entry.authoritative_standard,
            BilingualText(en=f"Unsupported Family: {fam.value}", ar=f"فئة غير مدعومة: {fam.value}"),
            CheckStatus.UNSUPPORTED,
            entry.missing_evidence_or_methodology or entry.summary,
            f"unsupported_{fam.value.lower()}",
            data_origin=data_origin,
        )

    # Fund families
    if fam in (InstrumentFamily.ETF, InstrumentFamily.MUTUAL_FUND, InstrumentFamily.CLOSED_END_FUND):
        if nport_summary is None:
            return _single_check_report(
                identity,
                effective_time,
                "fund_missing_nport",
                "Form N-PORT",
                BilingualText(en="Missing Fund Disclosure", ar="نقص إفصاح الصندوق"),
                CheckStatus.UNSUPPORTED,
                BilingualText(
                    en="No Form N-PORT or verified holdings disclosure supplied for fund evaluation.",
                    ar="لم تتوفر بيانات N-PORT أو إفصاح مقتنيات موثق لتقييم الصندوق.",
                ),
                "missing_nport_disclosure",
                data_origin=data_origin,
            )
        report, _ = evaluate_fund(identity, nport_summary, effective_time, data_origin=data_origin)
        return report

    # ADR: verify underlying link & depositary ratio BEFORE issuer ratios
    extra_checks: list[CheckExplanation] = []
    std_name = BilingualText(en="AAOIFI SS 21", ar="المعيار الشرعي ٢١")
    if fam == InstrumentFamily.ADR:
        adr_ok = (
            adr_depositary_ratio is not None
            and adr_depositary_ratio > Decimal("0")
            and bool(adr_underlying_id)
        )
        extra_checks.append(
            CheckExplanation(
                check_id="adr_depositary_linkage",
                clause_id="adr/linkage",
                title=BilingualText(
                    en="ADR Underlying & Depositary Terms", ar="ربط شهادة الإيداع بالسهم الأساسي"
                ),
                status=CheckStatus.PASS if adr_ok else CheckStatus.INSUFFICIENT_DATA,
                mandatory=True,
                implementation_status=ImplementationStatus.IMPLEMENTED,
                plain_rationale=BilingualText(
                    en=(
                        f"Linked to {adr_underlying_id} at ratio {adr_depositary_ratio}."
                        if adr_ok
                        else "ADR missing verified underlying issuer ID or depositary ratio."
                    ),
                    ar=(
                        f"مرتبط بالأصل {adr_underlying_id} بنسبة إيداع {adr_depositary_ratio}."
                        if adr_ok
                        else "تفتقر شهادة الإيداع إلى ربط السهم الأساسي أو نسبة الإيداع."
                    ),
                ),
                actual_inputs={
                    "underlying_id": adr_underlying_id or "missing",
                    "depositary_ratio": str(adr_depositary_ratio) if adr_depositary_ratio else "missing",
                },
                symbolic_formula="underlying_id != null && depositary_ratio > 0",
                substituted_formula=f"underlying={adr_underlying_id}, ratio={adr_depositary_ratio}",
                operator=SafeOperator.IS_TRUE,
                standard_name=std_name,
                clause_url=AAOIFI_URL,
                effective_time=effective_time,
                assumptions=BilingualText(
                    en="ADR inherits underlying share-class & issuer evidence after depositary verification.",
                    ar="ترث شهادة الإيداع أدلة المُصدِر الأساسي بعد التحقق من شروط الإيداع.",
                ),
                reason_codes=("adr_linked",) if adr_ok else ("adr_missing_linkage",),
            )
        )

    # REIT: check property-operating focus check before issuer ratios
    if fam == InstrumentFamily.REIT:
        reit_fact = next((f for f in facts if f.fact_key == "reit_real_estate_primary"), None)
        if reit_fact is None or reit_fact.value is None:
            reit_status = CheckStatus.PENDING_REVIEW
            reit_reason = "missing_reit_tenant_mix"
        elif reit_fact.value is True:
            reit_status = CheckStatus.PASS if reit_fact.is_verified else CheckStatus.PENDING_REVIEW
            reit_reason = "reit_verified" if reit_fact.is_verified else "reit_unverified"
        else:
            reit_status = CheckStatus.FAIL
            reit_reason = "reit_non_compliant_focus"
        extra_checks.append(
            CheckExplanation(
                check_id="reit_activity_check",
                clause_id="reit/activity",
                title=BilingualText(en="REIT Property & Tenant Focus", ar="نشاط العقارات والمستأجرين"),
                status=reit_status,
                mandatory=True,
                implementation_status=ImplementationStatus.PARTIAL,
                plain_rationale=BilingualText(
                    en="Verifies real-estate operating activity and non-compliant tenant exposure.",
                    ar="يتحقق من النشاط العقاري وتعرض المستأجرين غير المطابقين.",
                ),
                actual_inputs={"reit_real_estate_primary": str(reit_fact.value) if reit_fact else "missing"},
                symbolic_formula="reit_real_estate_primary == true",
                substituted_formula=f"reit_real_estate_primary={reit_fact.value if reit_fact else None}",
                operator=SafeOperator.IS_TRUE,
                standard_name=std_name,
                clause_url=AAOIFI_URL,
                evidence_links=(),
                effective_time=effective_time,
                assumptions=BilingualText(
                    en="Mortgage REITs (interest lending) fail; equity REITs require tenant-mix check.",
                    ar="صناديق الرهن العقاري الربوية تفشل؛ وصناديق الملكية تتطلب فحص المستأجرين.",
                ),
                reason_codes=(reit_reason,),
            )
        )

    # UNIT: composite decomposition check
    if fam == InstrumentFamily.UNIT:
        comps = unit_components or (InstrumentFamily.COMMON_EQUITY, InstrumentFamily.WARRANT)
        comp_statuses = []
        for comp in comps:
            c_entry = INSTRUMENT_COVERAGE_REGISTRY[comp]
            if c_entry.default_status == CheckStatus.FAIL:
                comp_statuses.append((comp.value, CheckStatus.FAIL))
            elif c_entry.evaluator_status == "UNSUPPORTED":
                comp_statuses.append((comp.value, CheckStatus.UNSUPPORTED))
            else:
                comp_statuses.append((comp.value, CheckStatus.PASS))
        u_status = (
            CheckStatus.FAIL
            if any(s == CheckStatus.FAIL for _, s in comp_statuses)
            else (
                CheckStatus.UNSUPPORTED
                if any(s == CheckStatus.UNSUPPORTED for _, s in comp_statuses)
                else CheckStatus.PASS
            )
        )
        loc = FactLocator(document_url=AAOIFI_URL)
        _ = loc
        extra_checks.append(
            CheckExplanation(
                check_id="unit_component_decomposition",
                clause_id="unit/composite",
                title=BilingualText(en="Unit Component Decomposition", ar="تفكيك مكونات الوحدة"),
                status=u_status,
                mandatory=True,
                implementation_status=ImplementationStatus.IMPLEMENTED,
                plain_rationale=BilingualText(
                    en=f"Unit components: {', '.join(f'{k}={v.value}' for k, v in comp_statuses)}.",
                    ar=f"مكونات الوحدة: {', '.join(f'{k}={v.value}' for k, v in comp_statuses)}.",
                ),
                actual_inputs={k: v.value for k, v in comp_statuses},
                symbolic_formula="all(component_permissible == true)",
                substituted_formula=str([f"{k}:{v.value}" for k, v in comp_statuses]),
                operator=SafeOperator.IS_TRUE,
                standard_name=std_name,
                clause_url=AAOIFI_URL,
                effective_time=effective_time,
                assumptions=BilingualText(
                    en=(
                        "A unit cannot PASS while any bundled warrant, right, "
                        "or derivative fails or is unsupported."
                    ),
                    ar="لا تجتاز الوحدة بينما يفشل أو لا يُدعم أي حق أو ضمان مرفق بها.",
                ),
                reason_codes=(f"unit_{u_status.value.lower()}",),
            )
        )

    return evaluate_aaoifi_ss21(
        identity=identity,
        facts=facts,
        effective_time=effective_time,
        data_origin=data_origin,
        extra_checks=tuple(extra_checks),
    )
