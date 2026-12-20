#!/usr/bin/env python3
"""Deterministic guard verifying zero AI/ML libraries or model credentials in product code."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCAN_DIRS = ("packages", "apps", "infra", "data")
SKIP_DIRS = {
    ".venv",
    "node_modules",
    "dist",
    "cdk.out",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
}
SCAN_EXTENSIONS = {
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".json",
    ".toml",
    ".yml",
    ".yaml",
    ".txt",
}

PROHIBITED_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "prohibited-ai-package",
        re.compile(
            r"\b(openai|anthropic|google-generativeai|google-genai|langchain|llama[-_]?index|"
            r"transformers|sentence[-_]?transformers|torch|tensorflow|keras|scikit-learn|"
            r"ollama|cohere|mistralai|huggingface_hub|chromadb|pinecone|weaviate)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "prohibited-bedrock-client",
        re.compile(r"bedrock[-_]?runtime|client\(\s*['\"]bedrock", re.IGNORECASE),
    ),
    (
        "prohibited-model-credential",
        re.compile(
            r"\b(OPENAI_API_KEY|ANTHROPIC_API_KEY|GEMINI_API_KEY|GOOGLE_AI_API_KEY|"
            r"COHERE_API_KEY|MISTRAL_API_KEY|HF_TOKEN|HUGGINGFACE_TOKEN)\b"
        ),
    ),
)

# Exact path fragments exempt from keyword scan (e.g., SEC filing fixture prose mentioning "transformers" hardware
# or cached public-domain SEC ticker directories containing company names)
EXEMPT_PATH_SUBSTRINGS = (
    "data/fixtures/",
    "data/snapshots/",
    "package-lock.json",
    "pnpm-lock.yaml",
)


def should_scan(path: Path) -> bool:
    rel = path.relative_to(ROOT).as_posix()
    if any(part in SKIP_DIRS for part in path.parts):
        return False
    if any(exempt in rel for exempt in EXEMPT_PATH_SUBSTRINGS):
        return False
    return path.suffix.lower() in SCAN_EXTENSIONS


def scan_file(path: Path) -> list[str]:
    violations: list[str] = []
    rel = path.relative_to(ROOT).as_posix()
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return violations

    for lineno, line in enumerate(text.splitlines(), start=1):
        for rule_name, pattern in PROHIBITED_PATTERNS:
            match = pattern.search(line)
            if match:
                violations.append(
                    f"{rel}:{lineno}: [{rule_name}] matched '{match.group(0)}'"
                )
    return violations


def main() -> int:
    violations: list[str] = []
    for folder in SCAN_DIRS:
        base = ROOT / folder
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if path.is_file() and should_scan(path):
                violations.extend(scan_file(path))

    if violations:
        print("NO-AI POLICY VIOLATIONS DETECTED:", file=sys.stderr)
        for v in violations:
            print(f"  - {v}", file=sys.stderr)
        return 1

    print("check_no_ai: OK (no AI/ML dependencies or model credentials detected)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
