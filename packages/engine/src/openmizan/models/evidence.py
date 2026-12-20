"""Evidence, rights metadata, source snapshot, and dated fact models."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class RightsMetadata(BaseModel):
    model_config = ConfigDict(frozen=True)

    provider: str
    license: str
    delay_seconds: int = 0
    attribution: str
    retention_permitted: bool
    public_redistribution_allowed: bool
    is_live: bool = False
    fixture_only: bool = False


class FactLocator(BaseModel):
    model_config = ConfigDict(frozen=True)

    document_url: str
    accession: str | None = None
    filing_form: str | None = None
    section: str | None = None
    page: str | None = None
    table: str | None = None
    xbrl_concept: str | None = None
    xbrl_context: str | None = None
    unit: str | None = None
    scale: str | None = None


class SourceSnapshot(BaseModel):
    model_config = ConfigDict(frozen=True)

    snapshot_id: str
    url: str
    fetched_at: datetime
    sha256: str = Field(min_length=64, max_length=64)
    byte_length: int = Field(ge=0)
    rights: RightsMetadata


class Fact(BaseModel):
    model_config = ConfigDict(frozen=True)

    fact_key: str
    value: Decimal | str | bool | None
    original_value: str | None = None
    currency: str | None = None
    unit: str | None = None
    period_start: date | None = None
    period_end: date
    filed_date: date
    known_at: datetime
    consolidated: bool = True
    normalization_note: str | None = None
    normalization_note_ar: str | None = None
    parser_version: str
    locator: FactLocator
    snapshot_sha256: str
    stale_after_days: int = Field(default=450, ge=1)
    is_verified: bool = True
    source_is_live: bool = False
    correction_id: str | None = None
    correction_reviewer: str | None = None
    correction_pr_url: str | None = None
