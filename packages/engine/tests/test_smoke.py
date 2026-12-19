"""Baseline smoke tests for OpenMizan engine bootstrap."""

from __future__ import annotations

from openmizan import (
    APP_VERSION,
    DATA_VERSION,
    PARSER_VERSION,
    RULE_VERSION,
    SCHEMA_VERSION,
    VERSION_INFO,
)


def test_version_axes_present() -> None:
    assert VERSION_INFO == {
        "app_version": APP_VERSION,
        "schema_version": SCHEMA_VERSION,
        "rule_version": RULE_VERSION,
        "data_version": DATA_VERSION,
        "parser_version": PARSER_VERSION,
    }
    assert all(isinstance(v, str) and len(v) > 0 for v in VERSION_INFO.values())
