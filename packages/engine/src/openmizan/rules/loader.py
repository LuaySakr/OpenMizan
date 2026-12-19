"""Declarative ruleset loader (JSON -> strictly typed Pydantic models)."""

from __future__ import annotations

import json
from pathlib import Path

from openmizan.models.rules import RuleSet

DEFAULT_RULESET_PATH = Path(__file__).resolve().parents[5] / "data" / "rules" / "aaoifi_ss21_v1.json"


def load_ruleset(path: Path | None = None) -> RuleSet:
    target = path or DEFAULT_RULESET_PATH
    raw = json.loads(target.read_text(encoding="utf-8"))
    return RuleSet.model_validate(raw)
