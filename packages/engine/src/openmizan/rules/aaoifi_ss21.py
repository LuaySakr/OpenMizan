"""AAOIFI Shariah Standard 21 convenience entrypoints."""

from __future__ import annotations

from datetime import datetime

from openmizan.models.evidence import Fact
from openmizan.models.identity import SecurityIdentity
from openmizan.models.report import CheckExplanation, EvaluationReport
from openmizan.rules.evaluator import evaluate_ruleset
from openmizan.rules.loader import load_ruleset


def evaluate_aaoifi_ss21(
    identity: SecurityIdentity,
    facts: list[Fact],
    effective_time: datetime,
    data_origin: str = "FIXTURE",
    extra_checks: tuple[CheckExplanation, ...] = (),
) -> EvaluationReport:
    ruleset = load_ruleset()
    return evaluate_ruleset(
        identity=identity,
        facts=facts,
        ruleset=ruleset,
        effective_time=effective_time,
        data_origin=data_origin,
        extra_checks=extra_checks,
    )
