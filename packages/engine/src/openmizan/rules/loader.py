"""Declarative ruleset loader (JSON -> strictly typed Pydantic models)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from openmizan.models.rules import RuleSet

DEFAULT_RULESET_ID = "aaoifi-ss21"
RULESET_FILES: dict[str, str] = {
    "aaoifi-ss21": "aaoifi_ss21_v1.json",
    "sec-quant-ss21": "sec_quantitative_ss21_v1.json",
}


def _rules_dir() -> Path:
    repo_candidate = Path(__file__).resolve().parents[5] / "data" / "rules"
    if repo_candidate.exists():
        return repo_candidate
    return Path("data/rules")


DEFAULT_RULESET_PATH = _rules_dir() / RULESET_FILES[DEFAULT_RULESET_ID]


def load_ruleset(path: Path | None = None) -> RuleSet:
    target = path or DEFAULT_RULESET_PATH
    raw = json.loads(target.read_text(encoding="utf-8"))
    return RuleSet.model_validate(raw)


def load_ruleset_by_id(ruleset_id: str | None = None) -> RuleSet:
    key = (ruleset_id or DEFAULT_RULESET_ID).strip() or DEFAULT_RULESET_ID
    filename = RULESET_FILES.get(key)
    if filename is None:
        valid = ", ".join(sorted(RULESET_FILES))
        raise ValueError(f"Unknown ruleset_id '{key}'. Supported rulesets: {valid}.")
    return load_ruleset(_rules_dir() / filename)


def list_available_rulesets() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for rid, filename in RULESET_FILES.items():
        rs = load_ruleset(_rules_dir() / filename)
        out.append(
            {
                "ruleset_id": rid,
                "rule_version": rs.rule_version,
                "standard_name": rs.standard_name.model_dump(mode="json"),
                "disclaimer": rs.disclaimer.model_dump(mode="json"),
                "mandatory_check_count": sum(1 for c in rs.checks if c.mandatory),
                "is_default": rid == DEFAULT_RULESET_ID,
            }
        )
    return out
