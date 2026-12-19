"""Independent version axes stamped onto every OpenMizan report."""

from __future__ import annotations

APP_VERSION = "0.1.0-dev"
SCHEMA_VERSION = "1.0.0"
RULE_VERSION = "aaoifi-ss21-2026.1"
DATA_VERSION = "2026.12"
PARSER_VERSION = "1.0.0"

VERSION_INFO: dict[str, str] = {
    "app_version": APP_VERSION,
    "schema_version": SCHEMA_VERSION,
    "rule_version": RULE_VERSION,
    "data_version": DATA_VERSION,
    "parser_version": PARSER_VERSION,
}
