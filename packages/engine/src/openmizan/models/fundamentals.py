"""Independent fundamental analysis, REIT/Fund metrics, FCFF DCF & comparable multiples models."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from openmizan.models.rules import BilingualText


class ValuationEligibilityStatus(StrEnum):
    ELIGIBLE = "ELIGIBLE"
    METRICS_ONLY = "METRICS_ONLY"


class ConditionalRangeBand(StrEnum):
    BELOW_ESTIMATED_RANGE = "BELOW_ESTIMATED_RANGE"
    WITHIN_ESTIMATED_RANGE = "WITHIN_ESTIMATED_RANGE"
    ABOVE_ESTIMATED_RANGE = "ABOVE_ESTIMATED_RANGE"
    NO_PRICE_SUPPLIED = "NO_PRICE_SUPPLIED"


class FundamentalMetric(BaseModel):
    model_config = ConfigDict(frozen=True)

    metric_key: str
    label: BilingualText
    value: Decimal | None = None
    unit: str
    period_label: str
    formula: str
    explanation: BilingualText
    limitation: BilingualText
    not_meaningful_reason: BilingualText | None = None


class ReitMetrics(BaseModel):
    model_config = ConfigDict(frozen=True)

    ffo: Decimal | None = None
    affo: Decimal | None = None
    p_ffo: Decimal | None = None
    note: BilingualText


class FundMetrics(BaseModel):
    model_config = ConfigDict(frozen=True)

    nav_per_share: Decimal | None = None
    market_price: Decimal | None = None
    premium_discount_pct: Decimal | None = None
    expense_ratio_pct: Decimal | None = None
    note: BilingualText


class FundamentalAnalysis(BaseModel):
    model_config = ConfigDict(frozen=True)

    instrument_id: str
    currency: str
    as_of: date
    is_loss_making: bool
    is_pre_revenue: bool
    has_negative_equity: bool
    has_high_dilution: bool
    metrics: tuple[FundamentalMetric, ...]
    reit_metrics: ReitMetrics | None = None
    fund_metrics: FundMetrics | None = None
    disclaimer: BilingualText


class DcfAssumptions(BaseModel):
    model_config = ConfigDict(frozen=True)

    scenario_name: str
    currency: str
    base_fcff: Decimal
    projected_growth_rates: tuple[Decimal, ...]
    wacc: Decimal
    terminal_growth: Decimal
    total_debt: Decimal = Decimal("0")
    preferred_stock: Decimal = Decimal("0")
    minority_interest: Decimal = Decimal("0")
    cash_and_equivalents: Decimal = Decimal("0")
    diluted_shares: Decimal


class DcfSensitivityCell(BaseModel):
    model_config = ConfigDict(frozen=True)

    wacc: Decimal
    terminal_growth: Decimal
    value_per_share: Decimal | None = None
    invalid_reason: str | None = None


class DcfScenarioResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    scenario_name: str
    currency: str
    projected_fcffs: tuple[Decimal, ...]
    pv_fcffs: tuple[Decimal, ...]
    terminal_value: Decimal
    pv_terminal_value: Decimal
    enterprise_value: Decimal
    equity_value: Decimal
    diluted_shares: Decimal
    value_per_share: Decimal


class PeerCompany(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    sector: str
    currency: str
    ev_ebitda: Decimal | None = None
    pe_ratio: Decimal | None = None
    ev_sales: Decimal | None = None


class ComparableMultiplesResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: str  # COMPUTED | INSUFFICIENT_PEERS
    peer_count_included: int
    excluded_peers: tuple[str, ...]
    median_ev_ebitda: Decimal | None = None
    median_pe: Decimal | None = None
    median_ev_sales: Decimal | None = None
    implied_value_per_share_ev_ebitda: Decimal | None = None
    implied_value_per_share_pe: Decimal | None = None
    implied_value_per_share_ev_sales: Decimal | None = None
    peer_rule_note: BilingualText


class ValuationReport(BaseModel):
    model_config = ConfigDict(frozen=True)

    instrument_id: str
    currency: str
    eligibility: ValuationEligibilityStatus
    ineligibility_reasons: tuple[BilingualText, ...] = ()
    scenarios: tuple[DcfScenarioResult, ...] = ()
    sensitivity_matrix: tuple[DcfSensitivityCell, ...] = ()
    comparable_multiples: ComparableMultiplesResult | None = None
    dated_price: Decimal | None = None
    conditional_band: ConditionalRangeBand = ConditionalRangeBand.NO_PRICE_SUPPLIED
    disclaimer: BilingualText
