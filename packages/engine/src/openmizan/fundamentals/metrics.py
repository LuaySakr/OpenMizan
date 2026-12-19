"""Independent fundamental metrics with edge-case guards (loss, pre-rev, neg-equity, dilution, REIT, Fund)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from openmizan.models.fundamentals import (
    FundamentalAnalysis,
    FundamentalMetric,
    FundMetrics,
    ReitMetrics,
)
from openmizan.models.identity import InstrumentFamily, SecurityIdentity
from openmizan.models.rules import BilingualText


def _safe_div(num: Decimal | None, den: Decimal | None) -> Decimal | None:
    if num is None or den is None or den == Decimal("0"):
        return None
    return num / den


def compute_fundamentals(
    identity: SecurityIdentity,
    *,
    as_of: date,
    revenue: Decimal | None = None,
    prior_revenue: Decimal | None = None,
    operating_income: Decimal | None = None,
    depreciation_amortization: Decimal | None = None,
    net_income: Decimal | None = None,
    prior_net_income: Decimal | None = None,
    stockholders_equity: Decimal | None = None,
    total_debt: Decimal | None = None,
    cash: Decimal | None = None,
    current_assets: Decimal | None = None,
    current_liabilities: Decimal | None = None,
    operating_cash_flow: Decimal | None = None,
    capex: Decimal | None = None,
    prior_fcf: Decimal | None = None,
    basic_shares: Decimal | None = None,
    diluted_shares: Decimal | None = None,
    price: Decimal | None = None,
    reit_gains_on_sales: Decimal | None = None,
    reit_maintenance_capex: Decimal | None = None,
    fund_nav_per_share: Decimal | None = None,
    fund_expense_ratio_pct: Decimal | None = None,
) -> FundamentalAnalysis:
    """Compute independent preliminary economic metrics with zero effect on screening verdicts."""
    ccy = identity.currency
    is_pre_rev = revenue is not None and revenue <= Decimal("0")
    is_loss = net_income is not None and net_income <= Decimal("0")
    has_neg_eq = stockholders_equity is not None and stockholders_equity <= Decimal("0")
    high_dilution = False
    if basic_shares and diluted_shares and basic_shares > Decimal("0"):
        high_dilution = (diluted_shares - basic_shares) / basic_shares > Decimal("0.10")

    ebitda = (
        operating_income + (depreciation_amortization or Decimal("0"))
        if operating_income is not None
        else None
    )
    fcf = operating_cash_flow - abs(capex) if operating_cash_flow is not None and capex is not None else None
    mcap = price * diluted_shares if price is not None and diluted_shares is not None else None
    ev = mcap + (total_debt or Decimal("0")) - (cash or Decimal("0")) if mcap is not None else None
    net_debt = (
        (total_debt or Decimal("0")) - (cash or Decimal("0"))
        if total_debt is not None or cash is not None
        else None
    )
    eps = _safe_div(net_income, diluted_shares)
    bvps = _safe_div(stockholders_equity, diluted_shares)

    def _bi(en: str, ar: str) -> BilingualText:
        return BilingualText(en=en, ar=ar)

    metrics: list[FundamentalMetric] = [
        FundamentalMetric(
            metric_key="revenue",
            label=_bi("Revenue", "الإيرادات"),
            value=revenue,
            unit=ccy,
            period_label="Annual/TTM",
            formula="revenue",
            explanation=_bi("Total reported top-line revenue.", "إجمالي الإيرادات المبلّغ عنها."),
            limitation=_bi(
                "Does not measure profitability or cash collection.", "لا يقيس الربحية أو التدفق النقدي."
            ),
        ),
        FundamentalMetric(
            metric_key="ebitda",
            label=_bi("EBITDA", "الأرباح قبل الفوائد والضرائب والإهلاك"),
            value=ebitda,
            unit=ccy,
            period_label="Annual/TTM",
            formula="operating_income + depreciation_amortization",
            explanation=_bi(
                "Operating earnings proxy before non-cash D&A.", "مؤشر الأرباح التشغيلية قبل الإهلاك."
            ),
            limitation=_bi(
                "Ignores capital intensity, taxes, and working capital.",
                "يتجاهل النفقات الرأسمالية والضرائب.",
            ),
        ),
        FundamentalMetric(
            metric_key="free_cash_flow",
            label=_bi("Free Cash Flow (FCF)", "التدفق النقدي الحر"),
            value=fcf,
            unit=ccy,
            period_label="Annual/TTM",
            formula="operating_cash_flow - capex",
            explanation=_bi(
                "Cash generated after capital expenditures.", "النقد المتولد بعد النفقات الرأسمالية."
            ),
            limitation=_bi("Sensitive to single-year CapEx timing.", "حساس لتوقيت النفقات الرأسمالية."),
        ),
        FundamentalMetric(
            metric_key="diluted_eps",
            label=_bi("Diluted EPS", "ربحية السهم المخففة"),
            value=eps,
            unit=f"{ccy}/share",
            period_label="Annual/TTM",
            formula="net_income / diluted_shares",
            explanation=_bi("Net earnings per diluted share.", "صافي الربح لكل سهم مخفف."),
            limitation=_bi("Affected by one-time non-cash items.", "يتأثر بالبنود غير النقدية الاستثنائية."),
        ),
        FundamentalMetric(
            metric_key="pe_ratio",
            label=_bi("P/E Ratio", "مضاعف الربحية (P/E)"),
            value=None if is_loss or eps is None or eps <= Decimal("0") else _safe_div(price, eps),
            unit="x",
            period_label="Dated price / Annual EPS",
            formula="price / diluted_eps",
            explanation=_bi("Price paid per unit of diluted earnings.", "السعر مقابل كل وحدة ربح مخفف."),
            limitation=_bi("Meaningless for loss-making firms.", "غير ذي معنى للشركات الخاسرة."),
            not_meaningful_reason=(
                _bi("Not meaningful: issuer is loss-making (EPS <= 0).", "غير ذي معنى: الشركة خاسرة.")
                if is_loss
                else None
            ),
        ),
        FundamentalMetric(
            metric_key="pb_ratio",
            label=_bi("P/B Ratio", "السعر إلى القيمة الدفترية (P/B)"),
            value=(None if has_neg_eq or bvps is None or bvps <= Decimal("0") else _safe_div(price, bvps)),
            unit="x",
            period_label="Dated price / Book Value per Share",
            formula="price / (stockholders_equity / diluted_shares)",
            explanation=_bi(
                "Price relative to accounting book equity.", "السعر مقارنة بحقوق المساهمين الدفترية."
            ),
            limitation=_bi(
                "Distorted by buybacks and intangible-heavy models.",
                "يتأثر بإعادة شراء الأسهم والأصول غير الملموسة.",
            ),
            not_meaningful_reason=(
                _bi(
                    "Not meaningful: negative or zero book equity.", "غير ذي معنى: حقوق ملكية سالبة أو صفرية."
                )
                if has_neg_eq
                else None
            ),
        ),
        FundamentalMetric(
            metric_key="ps_ratio",
            label=_bi("P/S Ratio", "السعر إلى المبيعات (P/S)"),
            value=None if is_pre_rev else _safe_div(mcap, revenue),
            unit="x",
            period_label="Dated Market Cap / Revenue",
            formula="market_cap / revenue",
            explanation=_bi("Market value per unit of revenue.", "القيمة السوقية لكل وحدة إيراد."),
            limitation=_bi("Ignores margins and debt.", "يتجاهل هوامش الربح والديون."),
            not_meaningful_reason=(
                _bi("Not meaningful: pre-revenue issuer (revenue <= 0).", "غير ذي معنى: شركة بلا إيرادات.")
                if is_pre_rev
                else None
            ),
        ),
        FundamentalMetric(
            metric_key="ev_ebitda",
            label=_bi("EV / EBITDA", "قيمة المنشأة / EBITDA"),
            value=(None if ebitda is None or ebitda <= Decimal("0") else _safe_div(ev, ebitda)),
            unit="x",
            period_label="Enterprise Value / Annual EBITDA",
            formula="(market_cap + total_debt - cash) / ebitda",
            explanation=_bi(
                "Capital-structure-neutral valuation multiple.", "مضاعف تقييم محايد لهيكل رأس المال."
            ),
            limitation=_bi("Not meaningful if EBITDA <= 0.", "غير ذي معنى إذا كانت EBITDA سالبة أو صفرية."),
            not_meaningful_reason=(
                _bi("Not meaningful: EBITDA <= 0.", "غير ذي معنى: EBITDA غير موجبة.")
                if ebitda is not None and ebitda <= Decimal("0")
                else None
            ),
        ),
        FundamentalMetric(
            metric_key="operating_margin",
            label=_bi("Operating Margin", "هامش الربح التشغيلي"),
            value=None if is_pre_rev else _safe_div(operating_income, revenue),
            unit="ratio",
            period_label="Annual/TTM",
            formula="operating_income / revenue",
            explanation=_bi(
                "Core operating profitability per unit of sales.", "الربحية التشغيلية لكل وحدة مبيعات."
            ),
            limitation=_bi("Varies structurally by industry.", "يختلف هيكلياً حسب القطاع."),
            not_meaningful_reason=(
                _bi("Not meaningful: pre-revenue issuer.", "غير ذي معنى: شركة بلا إيرادات.")
                if is_pre_rev
                else None
            ),
        ),
        FundamentalMetric(
            metric_key="roe",
            label=_bi("Return on Equity (ROE)", "العائد على حقوق الملكية"),
            value=None if has_neg_eq else _safe_div(net_income, stockholders_equity),
            unit="ratio",
            period_label="Annual/TTM",
            formula="net_income / stockholders_equity",
            explanation=_bi("Net profit generated per unit of equity.", "صافي الربح لكل وحدة حقوق ملكية."),
            limitation=_bi(
                "Can be inflated by high financial leverage.", "قد يتضخم بسبب الرافعة المالية العالية."
            ),
            not_meaningful_reason=(
                _bi("Not meaningful: negative book equity.", "غير ذي معنى: حقوق ملكية سالبة.")
                if has_neg_eq
                else None
            ),
        ),
        FundamentalMetric(
            metric_key="fcf_yield",
            label=_bi("FCF Yield", "عائد التدفق النقدي الحر"),
            value=_safe_div(fcf, mcap) if mcap and mcap > Decimal("0") else None,
            unit="ratio",
            period_label="FCF / Market Cap",
            formula="free_cash_flow / market_cap",
            explanation=_bi(
                "Cash yield relative to equity market value.", "عائد النقد الحر نسبة إلى القيمة السوقية."
            ),
            limitation=_bi("Requires dated share price.", "يتطلب سعراً مؤرَّخاً للسهم."),
        ),
        FundamentalMetric(
            metric_key="debt_to_equity",
            label=_bi("Debt / Equity", "الدين / حقوق الملكية"),
            value=None if has_neg_eq else _safe_div(total_debt, stockholders_equity),
            unit="x",
            period_label="Latest Balance Sheet",
            formula="total_debt / stockholders_equity",
            explanation=_bi("Book financial leverage.", "الرافعة المالية الدفترية."),
            limitation=_bi("Not meaningful with negative equity.", "غير ذي معنى مع حقوق ملكية سالبة."),
            not_meaningful_reason=(
                _bi("Not meaningful: negative equity.", "غير ذي معنى: حقوق ملكية سالبة.")
                if has_neg_eq
                else None
            ),
        ),
        FundamentalMetric(
            metric_key="net_debt_to_ebitda",
            label=_bi("Net Debt / EBITDA", "صافي الدين / EBITDA"),
            value=(None if ebitda is None or ebitda <= Decimal("0") else _safe_div(net_debt, ebitda)),
            unit="x",
            period_label="Latest Balance Sheet / Annual EBITDA",
            formula="(total_debt - cash) / ebitda",
            explanation=_bi("Years of EBITDA to pay net debt.", "عدد سنوات EBITDA لتسديد صافي الدين."),
            limitation=_bi("Not meaningful if EBITDA <= 0.", "غير ذي معنى عند EBITDA غير موجبة."),
        ),
        FundamentalMetric(
            metric_key="current_ratio",
            label=_bi("Current Ratio", "نسبة التداول"),
            value=_safe_div(current_assets, current_liabilities),
            unit="x",
            period_label="Latest Balance Sheet",
            formula="current_assets / current_liabilities",
            explanation=_bi("Short-term balance-sheet liquidity.", "السيولة قصيرة الأجل."),
            limitation=_bi("Includes potentially slow-moving inventory.", "تشمل المخزون بطيء الحركة."),
        ),
        FundamentalMetric(
            metric_key="revenue_yoy_growth",
            label=_bi("Revenue YoY Growth", "نمو الإيرادات السنوي"),
            value=(
                _safe_div(revenue - prior_revenue, abs(prior_revenue))
                if revenue is not None and prior_revenue is not None and prior_revenue != Decimal("0")
                else None
            ),
            unit="ratio",
            period_label="YoY",
            formula="(revenue - prior_revenue) / abs(prior_revenue)",
            explanation=_bi("Year-over-year revenue change.", "التغير السنوي في الإيرادات."),
            limitation=_bi("Distorted by M&A or FX swings.", "يتأثر بالاستحواذات وتقلبات الصرف."),
        ),
        FundamentalMetric(
            metric_key="net_income_yoy_growth",
            label=_bi("Net Income YoY Growth", "نمو صافي الربح السنوي"),
            value=(
                _safe_div(net_income - prior_net_income, abs(prior_net_income))
                if net_income is not None
                and prior_net_income is not None
                and prior_net_income != Decimal("0")
                else None
            ),
            unit="ratio",
            period_label="YoY",
            formula="(net_income - prior_net_income) / abs(prior_net_income)",
            explanation=_bi("Year-over-year bottom-line change.", "التغير السنوي في صافي الربح."),
            limitation=_bi("Base effect distorts near-zero prior earnings.", "يتأثر بتأثير الأساس."),
        ),
        FundamentalMetric(
            metric_key="fcf_yoy_growth",
            label=_bi("FCF YoY Growth", "نمو التدفق النقدي الحر السنوي"),
            value=(
                _safe_div(fcf - prior_fcf, abs(prior_fcf))
                if fcf is not None and prior_fcf is not None and prior_fcf != Decimal("0")
                else None
            ),
            unit="ratio",
            period_label="YoY",
            formula="(fcf - prior_fcf) / abs(prior_fcf)",
            explanation=_bi("Year-over-year FCF change.", "التغير السنوي في التدفق الحر."),
            limitation=_bi("Volatile across CapEx cycles.", "متقلب مع دورات الإنفاق الرأسمالي."),
        ),
    ]

    reit_metrics: ReitMetrics | None = None
    if identity.instrument_family == InstrumentFamily.REIT:
        ffo = (
            net_income + (depreciation_amortization or Decimal("0")) - (reit_gains_on_sales or Decimal("0"))
            if net_income is not None
            else None
        )
        affo = (
            ffo - abs(reit_maintenance_capex)
            if ffo is not None and reit_maintenance_capex is not None
            else None
        )
        ffo_ps = _safe_div(ffo, diluted_shares)
        p_ffo = _safe_div(price, ffo_ps) if ffo_ps and ffo_ps > Decimal("0") else None
        reit_metrics = ReitMetrics(
            ffo=ffo,
            affo=affo,
            p_ffo=p_ffo,
            note=_bi(
                "REIT FFO/AFFO used instead of corporate P/E where reconciled.",
                "تُستخدم مقاييس FFO وAFFO لصناديق العقارات بدلاً من مضاعف الربحية التقليدي.",
            ),
        )

    fund_metrics: FundMetrics | None = None
    if identity.instrument_family in (
        InstrumentFamily.ETF,
        InstrumentFamily.MUTUAL_FUND,
        InstrumentFamily.CLOSED_END_FUND,
    ):
        prem = (
            ((price - fund_nav_per_share) / fund_nav_per_share) * Decimal("100")
            if price is not None and fund_nav_per_share is not None and fund_nav_per_share > Decimal("0")
            else None
        )
        fund_metrics = FundMetrics(
            nav_per_share=fund_nav_per_share,
            market_price=price,
            premium_discount_pct=prem,
            expense_ratio_pct=fund_expense_ratio_pct,
            note=_bi(
                "Funds report NAV premium/discount and expense ratio; corporate DCF is never applied.",
                "تعرض الصناديق علاوة/خصم صافي الأصول ونسبة المصروفات؛ ولا يُطبق DCF الشركات عليها.",
            ),
        )

    return FundamentalAnalysis(
        instrument_id=identity.instrument_id,
        currency=ccy,
        as_of=as_of,
        is_loss_making=is_loss,
        is_pre_revenue=is_pre_rev,
        has_negative_equity=has_neg_eq,
        has_high_dilution=high_dilution,
        metrics=tuple(metrics),
        reit_metrics=reit_metrics,
        fund_metrics=fund_metrics,
        disclaimer=_bi(
            "Preliminary economic analysis ONLY. Zero effect on Shariah screening or "
            "personal preferences; not buy/sell advice.",
            "تحليل اقتصادي أولي فقط. لا يؤثر على الفحص الشرعي أو التفضيلات الشخصية؛ وليس توصية بيع أو شراء.",
        ),
    )
