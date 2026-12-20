"""Canonical bilingual screening report models (zero compliance percentages)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from openmizan.models.evidence import FactLocator
from openmizan.models.identity import SecurityIdentity
from openmizan.models.rules import (
    BilingualText,
    CheckStatus,
    ImplementationStatus,
    SafeOperator,
    VerdictStatus,
)


class CheckEvidenceLink(BaseModel):
    model_config = ConfigDict(frozen=True)

    fact_key: str
    display_value: str
    original_value: str | None = None
    currency: str | None = None
    period_start: date | None = None
    period_end: date
    filed_date: date
    locator: FactLocator
    snapshot_sha256: str
    is_verified: bool = True
    source_is_live: bool = False
    detail_note: BilingualText | None = None
    correction_id: str | None = None
    correction_reviewer: str | None = None
    correction_pr_url: str | None = None


class CheckExplanation(BaseModel):
    model_config = ConfigDict(frozen=True)

    check_id: str
    clause_id: str
    title: BilingualText
    status: CheckStatus
    mandatory: bool
    implementation_status: ImplementationStatus
    plain_rationale: BilingualText
    actual_inputs: dict[str, str]
    symbolic_formula: str
    substituted_formula: str
    raw_result: Decimal | None = None
    display_result: str | None = None
    operator: SafeOperator
    threshold_display: str | None = None
    standard_name: BilingualText
    clause_url: str
    evidence_links: tuple[CheckEvidenceLink, ...] = ()
    effective_time: datetime
    data_as_of: date | None = None
    assumptions: BilingualText
    unresolved_facts: tuple[str, ...] = ()
    reason_codes: tuple[str, ...] = ()


class EvidenceCoverage(BaseModel):
    """Tracks evidence completeness strictly separate from religious compliance."""

    model_config = ConfigDict(frozen=True)

    verified_mandatory_checks: int = Field(ge=0)
    total_mandatory_checks: int = Field(ge=0)
    applicable_checks: int = Field(ge=0)
    not_applicable_checks: int = Field(ge=0)
    unresolved_checks: int = Field(ge=0)
    stale_checks: int = Field(ge=0)
    pending_review_checks: int = Field(ge=0)
    unsupported_checks: int = Field(ge=0)
    price_dependent_checks_resolved: bool


class PurificationDisclosure(BaseModel):
    model_config = ConfigDict(frozen=True)

    clause_id: str = "3/4/6"
    applicable: bool
    prohibited_income: Decimal | None = None
    total_shares_outstanding: Decimal | None = None
    currency: str | None = None
    per_share_amount: Decimal | None = None
    per_share_display: str | None = None
    formula: str = "prohibited_income / total_shares_outstanding"
    note: BilingualText


class EvaluationReport(BaseModel):
    model_config = ConfigDict(frozen=True)

    permanent_report_id: str
    permanent_url_path: str
    data_origin: str
    schema_version: str
    rule_version: str
    data_version: str
    parser_version: str
    app_version: str
    ruleset_id: str
    standard_name: BilingualText
    standard_source_url: str
    disclaimer: BilingualText
    effective_time: datetime
    identity: SecurityIdentity
    verdict: VerdictStatus
    verdict_reasons: tuple[str, ...]
    coverage: EvidenceCoverage
    checks: tuple[CheckExplanation, ...]
    purification: PurificationDisclosure | None = None
    snapshot_hashes: tuple[str, ...] = ()
