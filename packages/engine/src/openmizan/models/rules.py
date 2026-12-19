"""Typed declarative rule schema with safe operators and zero arbitrary code eval."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class SafeOperator(StrEnum):
    LTE = "LTE"
    LT = "LT"
    GTE = "GTE"
    GT = "GT"
    EQ = "EQ"
    NEQ = "NEQ"
    IN = "IN"
    NOT_IN = "NOT_IN"
    RATIO_LTE = "RATIO_LTE"
    RATIO_LT = "RATIO_LT"
    IS_TRUE = "IS_TRUE"
    IS_FALSE = "IS_FALSE"


class CheckStatus(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    PENDING_REVIEW = "PENDING_REVIEW"
    STALE = "STALE"
    UNSUPPORTED = "UNSUPPORTED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class VerdictStatus(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    PENDING_REVIEW = "PENDING_REVIEW"
    STALE = "STALE"
    UNSUPPORTED = "UNSUPPORTED"


class ImplementationStatus(StrEnum):
    IMPLEMENTED = "IMPLEMENTED"
    PARTIAL = "PARTIAL"
    UNIMPLEMENTED = "UNIMPLEMENTED"


class MissingDataPolicy(StrEnum):
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    PENDING_REVIEW = "PENDING_REVIEW"
    UNSUPPORTED = "UNSUPPORTED"


class BilingualText(BaseModel):
    model_config = ConfigDict(frozen=True)

    en: str
    ar: str


class RuleCheckDefinition(BaseModel):
    model_config = ConfigDict(frozen=True)

    check_id: str
    clause_id: str
    title: BilingualText
    source_url: str
    mandatory: bool = True
    applies_to_families: tuple[str, ...]
    required_facts: tuple[str, ...]
    fact_key: str | None = None
    numerator_fact: str | None = None
    denominator_fact: str | None = None
    operator: SafeOperator
    threshold: Decimal | str | bool | tuple[str, ...] | None = None
    symbolic_formula: str
    missing_data_policy: MissingDataPolicy = MissingDataPolicy.INSUFFICIENT_DATA
    stale_after_days: int = Field(default=450, ge=1)
    implementation_status: ImplementationStatus = ImplementationStatus.IMPLEMENTED
    requires_verified_fact: bool = True
    source_requirement_note: BilingualText
    implementation_choice_note: BilingualText
    pass_template: BilingualText
    fail_template: BilingualText
    unknown_template: BilingualText
    stale_template: BilingualText


class RuleSet(BaseModel):
    model_config = ConfigDict(frozen=True)

    ruleset_id: str
    standard_name: BilingualText
    rule_version: str
    edition: str
    effective_from: date
    effective_to: date | None = None
    source_url: str
    disclaimer: BilingualText
    purification_enabled: bool = True
    purification_prohibited_income_fact: str = "prohibited_income"
    purification_shares_fact: str = "total_shares_outstanding"
    checks: tuple[RuleCheckDefinition, ...] = ()
