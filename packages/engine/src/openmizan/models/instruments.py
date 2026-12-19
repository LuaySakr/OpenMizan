"""Typed models for Form N-PORT filings, fund structural checks, holdings breakdown, and coverage registry."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from openmizan.models.identity import InstrumentFamily
from openmizan.models.rules import BilingualText, CheckStatus


class NportBorrower(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    lei: str | None = None
    aggregate_value: Decimal


class NportHolding(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    title: str
    cusip: str | None = None
    isin: str | None = None
    lei: str | None = None
    val_usd: Decimal
    pct_val: Decimal
    payoff_profile: str | None = None
    asset_cat: str | None = None
    issuer_cat: str | None = None
    is_restricted: bool = False
    is_derivative: bool = False
    is_short: bool = False
    is_loan_by_fund: bool = False
    has_cash_collateral: bool = False
    referenced_fund_id: str | None = None


class NportFilingSummary(BaseModel):
    model_config = ConfigDict(frozen=True)

    fund_id: str
    reg_name: str
    reg_cik: str
    series_name: str
    series_id: str
    class_ids: tuple[str, ...]
    report_period_date: date
    total_assets: Decimal
    total_liabilities: Decimal
    net_assets: Decimal
    total_borrowings: Decimal
    cash_not_reported_in_c_or_d: Decimal
    borrowers: tuple[NportBorrower, ...]
    aggregate_lent_value: Decimal
    holdings: tuple[NportHolding, ...]
    source_url: str
    accession: str | None = None
    snapshot_sha256: str
    is_truncated_fixture: bool = False


class FundHoldingsBreakdown(BaseModel):
    """Exact un-normalized exposure weights (never hides unknown/residual weight)."""

    model_config = ConfigDict(frozen=True)

    fund_id: str
    as_of_date: date
    denominator: str
    denominator_value: Decimal
    pass_weight: Decimal
    fail_weight: Decimal
    unknown_weight: Decimal
    unreported_residual_weight: Decimal
    short_exposure_weight: Decimal
    gross_leverage_ratio: Decimal
    securities_lending_ratio: Decimal
    derivatives_weight: Decimal
    circular_references_detected: tuple[str, ...] = ()
    holding_count_evaluated: int = 0


class InstrumentCoverageEntry(BaseModel):
    model_config = ConfigDict(frozen=True)

    family: InstrumentFamily
    evaluator_status: str  # IMPLEMENTED | PARTIAL | UNSUPPORTED
    authoritative_standard: str
    summary: BilingualText
    missing_evidence_or_methodology: BilingualText | None = None
    structural_check_id: str | None = None
    default_status: CheckStatus | None = None
