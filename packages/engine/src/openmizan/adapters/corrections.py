"""Auditable PR-reviewed evidence correction validator, supersession resolver & recompute graph."""

from __future__ import annotations

import hashlib
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

from openmizan.models.evidence import Fact, FactLocator
from openmizan.versions import PARSER_VERSION


class EvidenceCorrection(BaseModel):
    model_config = ConfigDict(frozen=True)

    correction_id: str = Field(min_length=4)
    target_instrument_id: str = Field(min_length=3)
    target_fact_key: str = Field(min_length=2)
    effective_from: date
    expires_at: date | None = None
    supersedes_correction_id: str | None = None
    provenance_url: str = Field(min_length=8)
    provenance_locator: str = Field(min_length=2)
    rationale_en: str = Field(min_length=10)
    rationale_ar: str = Field(min_length=5)
    submitted_by: str = Field(min_length=2)
    reviewed_by: str = Field(min_length=2)
    reviewed_at: date
    pr_url: str = Field(min_length=8)
    verified_value: Decimal | bool | str
    currency: str | None = None

    @model_validator(mode="after")
    def _validate_governance(self) -> EvidenceCorrection:
        if self.submitted_by.strip().lower() == self.reviewed_by.strip().lower():
            raise ValueError("Self-approved correction rejected: submitted_by must differ from reviewed_by.")
        if not self.provenance_url.startswith(("https://", "http://")):
            raise ValueError("Correction provenance_url must be a verifiable HTTP(S) URL.")
        if not self.pr_url.startswith(("https://", "http://")):
            raise ValueError("Correction pr_url must link to a reviewed PR.")
        if self.expires_at is not None and self.expires_at < self.effective_from:
            raise ValueError("expires_at cannot precede effective_from.")
        return self


def load_corrections_dir(corrections_dir: Path) -> list[EvidenceCorrection]:
    """Load validated PR-reviewed correction JSON files directly inside `corrections_dir`.

    Ignores `schema.json` and subdirectories (such as `examples/`).
    """
    if not corrections_dir.exists() or not corrections_dir.is_dir():
        return []
    loaded: list[EvidenceCorrection] = []
    for path in sorted(corrections_dir.glob("*.json")):
        if path.name == "schema.json" or not path.is_file():
            continue
        loaded.append(EvidenceCorrection.model_validate_json(path.read_text(encoding="utf-8")))
    return loaded


def resolve_active_corrections(
    corrections: list[EvidenceCorrection],
    instrument_id: str,
    as_of: date,
) -> list[EvidenceCorrection]:
    """Filter eligible corrections as of `as_of`, resolving supersession chains deterministically."""
    eligible = [
        c
        for c in corrections
        if c.target_instrument_id == instrument_id
        and c.effective_from <= as_of
        and c.reviewed_at <= as_of
        and (c.expires_at is None or as_of <= c.expires_at)
    ]
    superseded = {c.supersedes_correction_id for c in eligible if c.supersedes_correction_id}
    active = [c for c in eligible if c.correction_id not in superseded]
    active.sort(key=lambda c: (c.target_fact_key, c.effective_from, c.reviewed_at, c.correction_id))
    return active


def apply_corrections_to_facts(
    base_facts: list[Fact],
    corrections: list[EvidenceCorrection],
    instrument_id: str,
    effective_time: datetime,
) -> list[Fact]:
    """Return a NEW fact list with active audited corrections appended (never mutates base_facts)."""
    active = resolve_active_corrections(corrections, instrument_id, effective_time.date())
    result = list(base_facts)
    for c in active:
        digest = hashlib.sha256(c.model_dump_json().encode("utf-8")).hexdigest()
        val: Decimal | str | bool | None = c.verified_value
        result.append(
            Fact(
                fact_key=c.target_fact_key,
                value=val,
                original_value=str(c.verified_value),
                currency=c.currency,
                period_end=c.effective_from,
                filed_date=c.reviewed_at,
                known_at=datetime(
                    c.reviewed_at.year, c.reviewed_at.month, c.reviewed_at.day, 23, 0, tzinfo=UTC
                ),
                normalization_note=c.rationale_en,
                normalization_note_ar=c.rationale_ar,
                parser_version=PARSER_VERSION,
                locator=FactLocator(
                    document_url=c.provenance_url,
                    filing_form="AUDITED_CORRECTION",
                    section=c.provenance_locator,
                ),
                snapshot_sha256=digest,
                is_verified=True,
                source_is_live=False,
                correction_id=c.correction_id,
                correction_reviewer=c.reviewed_by,
                correction_pr_url=c.pr_url,
            )
        )
    return result


class DependencyGraph:
    """Tracks issuer -> dependent funds for incremental recomputation without full rescans."""

    def __init__(self) -> None:
        self._issuer_to_funds: dict[str, set[str]] = {}

    def register_holding(self, issuer_id: str, fund_id: str) -> None:
        self._issuer_to_funds.setdefault(issuer_id, set()).add(fund_id)

    def impacted_targets(self, changed_issuers: set[str]) -> tuple[str, ...]:
        impacted = set(changed_issuers)
        frontier = list(changed_issuers)
        seen = set(changed_issuers)
        while frontier:
            current = frontier.pop()
            for dep_fund in self._issuer_to_funds.get(current, set()):
                if dep_fund not in seen:
                    seen.add(dep_fund)
                    impacted.add(dep_fund)
                    frontier.append(dep_fund)
        return tuple(sorted(impacted))
