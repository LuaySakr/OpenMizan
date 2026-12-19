"""Eligibility-gated FCFF DCF & comparable-multiples valuation engine (zero buy/sell signals)."""

from __future__ import annotations

from decimal import Decimal
from statistics import median

from openmizan.models.fundamentals import (
    ComparableMultiplesResult,
    ConditionalRangeBand,
    DcfAssumptions,
    DcfScenarioResult,
    DcfSensitivityCell,
    PeerCompany,
    ValuationEligibilityStatus,
    ValuationReport,
)
from openmizan.models.identity import InstrumentFamily, SecurityIdentity
from openmizan.models.rules import BilingualText

INELIGIBLE_FAMILIES = frozenset(
    {
        InstrumentFamily.ETF,
        InstrumentFamily.MUTUAL_FUND,
        InstrumentFamily.CLOSED_END_FUND,
        InstrumentFamily.LEVERAGED_INVERSE_ETF,
        InstrumentFamily.CONVENTIONAL_BOND,
        InstrumentFamily.ETN,
        InstrumentFamily.OPTION,
        InstrumentFamily.FUTURE,
        InstrumentFamily.WARRANT,
        InstrumentFamily.RIGHT,
        InstrumentFamily.SUKUK,
    }
)


def compute_fcff_dcf(assumptions: DcfAssumptions) -> DcfScenarioResult:
    """Pure exact Decimal FCFF DCF with strict WACC > terminal_growth & positive-share validation."""
    if assumptions.wacc <= Decimal("0"):
        raise ValueError("Discount rate (WACC) must be strictly positive.")
    if assumptions.wacc <= assumptions.terminal_growth:
        raise ValueError("Discount rate (WACC) must be strictly greater than terminal growth.")
    if assumptions.diluted_shares <= Decimal("0"):
        raise ValueError("diluted_shares must be strictly positive.")
    if not assumptions.projected_growth_rates:
        raise ValueError("At least one explicit projection year growth rate is required.")

    projected_fcffs: list[Decimal] = []
    pv_fcffs: list[Decimal] = []
    current = assumptions.base_fcff
    one = Decimal("1")
    discount_factor = one + assumptions.wacc

    for year, g_t in enumerate(assumptions.projected_growth_rates, start=1):
        current = current * (one + g_t)
        projected_fcffs.append(current)
        pv_fcffs.append(current / (discount_factor**year))

    n_years = len(projected_fcffs)
    terminal_fcff = projected_fcffs[-1] * (one + assumptions.terminal_growth)
    terminal_value = terminal_fcff / (assumptions.wacc - assumptions.terminal_growth)
    pv_tv = terminal_value / (discount_factor**n_years)

    ev = sum(pv_fcffs, Decimal("0")) + pv_tv
    equity_value = (
        ev
        - assumptions.total_debt
        - assumptions.preferred_stock
        - assumptions.minority_interest
        + assumptions.cash_and_equivalents
    )
    vps = equity_value / assumptions.diluted_shares

    return DcfScenarioResult(
        scenario_name=assumptions.scenario_name,
        currency=assumptions.currency,
        projected_fcffs=tuple(projected_fcffs),
        pv_fcffs=tuple(pv_fcffs),
        terminal_value=terminal_value,
        pv_terminal_value=pv_tv,
        enterprise_value=ev,
        equity_value=equity_value,
        diluted_shares=assumptions.diluted_shares,
        value_per_share=vps,
    )


def build_sensitivity_matrix(base: DcfAssumptions) -> tuple[DcfSensitivityCell, ...]:
    wacc_deltas = (Decimal("-0.02"), Decimal("-0.01"), Decimal("0"), Decimal("0.01"), Decimal("0.02"))
    g_deltas = (Decimal("-0.01"), Decimal("-0.005"), Decimal("0"), Decimal("0.005"), Decimal("0.01"))
    cells: list[DcfSensitivityCell] = []
    for dw in wacc_deltas:
        w = base.wacc + dw
        for dg in g_deltas:
            tg = base.terminal_growth + dg
            if w <= Decimal("0") or w <= tg:
                cells.append(
                    DcfSensitivityCell(
                        wacc=w,
                        terminal_growth=tg,
                        value_per_share=None,
                        invalid_reason="WACC must exceed terminal growth and be positive.",
                    )
                )
            else:
                res = compute_fcff_dcf(base.model_copy(update={"wacc": w, "terminal_growth": tg}))
                cells.append(
                    DcfSensitivityCell(
                        wacc=w,
                        terminal_growth=tg,
                        value_per_share=res.value_per_share,
                    )
                )
    return tuple(cells)


def compute_comparable_multiples(
    *,
    target_sector: str,
    target_currency: str,
    peers: tuple[PeerCompany, ...],
    ebitda: Decimal | None,
    net_income: Decimal | None,
    revenue: Decimal | None,
    total_debt: Decimal,
    cash: Decimal,
    diluted_shares: Decimal | None,
    min_peer_count: int = 3,
) -> ComparableMultiplesResult:
    included: list[PeerCompany] = []
    excluded: list[str] = []
    for p in peers:
        if p.sector.lower() != target_sector.lower():
            excluded.append(f"{p.ticker}:different_sector")
        elif p.currency.upper() != target_currency.upper():
            excluded.append(f"{p.ticker}:different_currency")
        else:
            included.append(p)

    note = BilingualText(
        en=(
            f"Peer rules: same sector ({target_sector}), same currency ({target_currency}), "
            f"min {min_peer_count} peers."
        ),
        ar=(
            f"معايير النظراء: نفس القطاع ({target_sector})، نفس العملة ({target_currency})، "
            f"بحد أدنى {min_peer_count} نظراء."
        ),
    )
    if len(included) < min_peer_count or diluted_shares is None or diluted_shares <= Decimal("0"):
        return ComparableMultiplesResult(
            status="INSUFFICIENT_PEERS",
            peer_count_included=len(included),
            excluded_peers=tuple(excluded),
            peer_rule_note=note,
        )

    ev_ebitdas = [p.ev_ebitda for p in included if p.ev_ebitda is not None and p.ev_ebitda > Decimal("0")]
    pes = [p.pe_ratio for p in included if p.pe_ratio is not None and p.pe_ratio > Decimal("0")]
    ev_sales_list = [p.ev_sales for p in included if p.ev_sales is not None and p.ev_sales > Decimal("0")]

    med_ev_ebitda = Decimal(str(median(ev_ebitdas))) if len(ev_ebitdas) >= min_peer_count else None
    med_pe = Decimal(str(median(pes))) if len(pes) >= min_peer_count else None
    med_ev_sales = Decimal(str(median(ev_sales_list))) if len(ev_sales_list) >= min_peer_count else None

    imp_ev_ebitda = (
        ((med_ev_ebitda * ebitda) - total_debt + cash) / diluted_shares
        if med_ev_ebitda is not None and ebitda is not None and ebitda > Decimal("0")
        else None
    )
    imp_pe = (
        (med_pe * net_income) / diluted_shares
        if med_pe is not None and net_income is not None and net_income > Decimal("0")
        else None
    )
    imp_ev_sales = (
        ((med_ev_sales * revenue) - total_debt + cash) / diluted_shares
        if med_ev_sales is not None and revenue is not None and revenue > Decimal("0")
        else None
    )

    return ComparableMultiplesResult(
        status="COMPUTED",
        peer_count_included=len(included),
        excluded_peers=tuple(excluded),
        median_ev_ebitda=med_ev_ebitda,
        median_pe=med_pe,
        median_ev_sales=med_ev_sales,
        implied_value_per_share_ev_ebitda=imp_ev_ebitda,
        implied_value_per_share_pe=imp_pe,
        implied_value_per_share_ev_sales=imp_ev_sales,
        peer_rule_note=note,
    )


def evaluate_valuation(
    identity: SecurityIdentity,
    *,
    scenarios: tuple[DcfAssumptions, ...] = (),
    dated_price: Decimal | None = None,
    price_currency: str | None = None,
    comparable_multiples: ComparableMultiplesResult | None = None,
) -> ValuationReport:
    """Gate corporate FCFF DCF eligibility strictly (never applied to funds, banks, or derivatives)."""
    reasons: list[BilingualText] = []
    if identity.instrument_family in INELIGIBLE_FAMILIES:
        reasons.append(
            BilingualText(
                en=(
                    "Corporate FCFF DCF is not applicable to instrument family "
                    f"{identity.instrument_family.value}."
                ),
                ar=f"نموذج DCF للشركات غير منطبق على فئة الأداة {identity.instrument_family.value}.",
            )
        )
    if identity.sic_code and identity.sic_code[:2] in ("60", "61", "62", "63"):
        reasons.append(
            BilingualText(
                en=f"Corporate FCFF DCF is not applicable to financial institution SIC {identity.sic_code}.",
                ar=f"نموذج DCF للشركات غير منطبق على المؤسسات المالية ذات رمز SIC {identity.sic_code}.",
            )
        )
    if not scenarios:
        reasons.append(
            BilingualText(
                en=(
                    "No explicit user-supplied DCF scenario assumptions provided "
                    "(no hidden default growth forecasts)."
                ),
                ar="لم تُقدّم افتراضات سيناريو DCF صريحة (لا توقعات نمو افتراضية مخفية).",
            )
        )
    else:
        for s in scenarios:
            if s.currency.upper() != identity.currency.upper():
                raise ValueError(
                    f"Currency mismatch in DCF scenario {s.scenario_name}: "
                    f"{s.currency} != {identity.currency}."
                )
            if s.base_fcff <= Decimal("0"):
                reasons.append(
                    BilingualText(
                        en=f"Baseline FCFF is non-positive ({s.base_fcff}); showing metrics only.",
                        ar=f"التدفق النقدي الحر الأساسي غير موجب ({s.base_fcff})؛ تُعرض المقاييس فقط.",
                    )
                )

    disclaimer = BilingualText(
        en=(
            "Conditional range based strictly on explicit assumptions. "
            "Not a buy/sell recommendation and has zero effect on religious or personal results."
        ),
        ar=(
            "نطاق مشروط مبني على افتراضات صريحة فقط. "
            "ليست توصية بيع أو شراء ولا تؤثر على الفحص الشرعي أو التفضيلات الشخصية."
        ),
    )

    if reasons:
        return ValuationReport(
            instrument_id=identity.instrument_id,
            currency=identity.currency,
            eligibility=ValuationEligibilityStatus.METRICS_ONLY,
            ineligibility_reasons=tuple(reasons),
            comparable_multiples=comparable_multiples,
            dated_price=dated_price,
            conditional_band=ConditionalRangeBand.NO_PRICE_SUPPLIED,
            disclaimer=disclaimer,
        )

    results = tuple(compute_fcff_dcf(s) for s in scenarios)
    sensitivity = build_sensitivity_matrix(scenarios[len(scenarios) // 2])
    band = ConditionalRangeBand.NO_PRICE_SUPPLIED
    if dated_price is not None:
        if price_currency and price_currency.upper() != identity.currency.upper():
            raise ValueError(f"Price currency {price_currency} mismatches DCF currency {identity.currency}.")
        low = min(r.value_per_share for r in results)
        high = max(r.value_per_share for r in results)
        if dated_price < low:
            band = ConditionalRangeBand.BELOW_ESTIMATED_RANGE
        elif dated_price > high:
            band = ConditionalRangeBand.ABOVE_ESTIMATED_RANGE
        else:
            band = ConditionalRangeBand.WITHIN_ESTIMATED_RANGE

    return ValuationReport(
        instrument_id=identity.instrument_id,
        currency=identity.currency,
        eligibility=ValuationEligibilityStatus.ELIGIBLE,
        scenarios=results,
        sensitivity_matrix=sensitivity,
        comparable_multiples=comparable_multiples,
        dated_price=dated_price,
        conditional_band=band,
        disclaimer=disclaimer,
    )
