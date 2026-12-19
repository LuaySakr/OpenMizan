"""Personal exclusion preference models (isolated from base screening verdict)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class ExposureState(StrEnum):
    CONFIRMED_PRESENT = "CONFIRMED_PRESENT"
    CONFIRMED_ABSENT_IN_SCOPE = "CONFIRMED_ABSENT_IN_SCOPE"
    UNKNOWN = "UNKNOWN"


class ExposureScope(StrEnum):
    DIRECT = "DIRECT"
    INDIRECT = "INDIRECT"
    BOTH = "BOTH"


class CountryRelationshipType(StrEnum):
    INCORPORATION = "incorporation"
    HEADQUARTERS = "headquarters"
    OFFICES = "offices"
    FACTORIES = "factories"
    R_AND_D = "r_and_d"
    SUBSIDIARIES = "subsidiaries"
    CUSTOMERS = "customers"
    SUPPLIERS = "suppliers"
    GOVERNMENT_CONTRACTS = "government_contracts"


class ActivityCategory(StrEnum):
    MEDICAL_CANNABIS = "medical_cannabis"
    RECREATIONAL_CANNABIS = "recreational_cannabis"
    WEAPONS_DEFENSE = "weapons_defense"
    TOBACCO = "tobacco"
    ALCOHOL = "alcohol"
    GAMBLING = "gambling"
    ADULT_ENTERTAINMENT = "adult_entertainment"
    FOSSIL_FUELS = "fossil_fuels"
    CONVENTIONAL_FINANCE = "conventional_finance"
    PORK = "pork"


class CountryExposureFact(BaseModel):
    model_config = ConfigDict(frozen=True)

    country_code: str = Field(min_length=2, max_length=2)
    relationship: CountryRelationshipType
    scope: ExposureScope = ExposureScope.DIRECT
    state: ExposureState
    as_of: date
    ownership_note: str | None = None
    source_url: str | None = None


class ActivityExposureFact(BaseModel):
    model_config = ConfigDict(frozen=True)

    category: ActivityCategory
    scope: ExposureScope = ExposureScope.DIRECT
    state: ExposureState
    as_of: date
    source_url: str | None = None


class CountryExclusionRule(BaseModel):
    model_config = ConfigDict(frozen=True)

    country_code: str = Field(min_length=2, max_length=2)
    relationships: tuple[CountryRelationshipType, ...] = tuple(CountryRelationshipType)
    scope: ExposureScope = ExposureScope.BOTH


class PersonalPreferences(BaseModel):
    model_config = ConfigDict(frozen=True)

    schema_version: str = "1.0.0"
    max_debt_ratio: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("1"))
    max_deposits_ratio: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("1"))
    max_prohibited_income_ratio: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("1"))
    excluded_activities: tuple[ActivityCategory, ...] = ()
    country_rules: tuple[CountryExclusionRule, ...] = ()
    exclude_unknowns: bool = False


class PersonalFitStatus(StrEnum):
    MATCHES_PREFERENCES = "MATCHES_PREFERENCES"
    EXCLUDED_BY_PERSONAL_RULE = "EXCLUDED_BY_PERSONAL_RULE"
    EXCLUDED_BY_PERSONAL_UNKNOWN_POLICY = "EXCLUDED_BY_PERSONAL_UNKNOWN_POLICY"
    UNKNOWN_EXPOSURE = "UNKNOWN_EXPOSURE"


class PersonalFitReason(BaseModel):
    model_config = ConfigDict(frozen=True)

    code: str
    en: str
    ar: str


class PersonalFitResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: PersonalFitStatus
    reasons: tuple[PersonalFitReason, ...]
    base_verdict_unchanged: str
    is_religious_ruling: bool = False
