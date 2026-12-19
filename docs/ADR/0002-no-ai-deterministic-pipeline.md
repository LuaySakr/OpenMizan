# ADR 0002: Strict No-AI Deterministic Evaluation Pipeline

- **Status**: Accepted
- **Date**: 2026-12-19

## Context

Every screening conclusion must be reproducible from dated primary evidence, verifiable by independent reviewers, and free from probabilistic or opaque model judgements.

## Decision

- AI is permitted **only** as an external software engineering assistant during development.
- AI/ML libraries, LLMs, embeddings, model credentials, inference dependencies, model-generated classifications, AI-derived evidence, AI translations of financial evidence, and AI judgements are **prohibited** anywhere in the evaluation pipeline, ingestion pipeline, enrichment, review decisions, scoring, explanations, or web app.
- No coding agent may manually label real issuers or issue religious rulings to seed the database.
- `scripts/check_no_ai.py` enforces this policy deterministically in CI on every PR and push to `main`.

## Consequences

- Identical versioned inputs and effective time always yield byte-identical canonical outputs.
- Unresolved evidence remains honestly labeled `INSUFFICIENT_DATA`, `PENDING_REVIEW`, `STALE`, or `UNSUPPORTED` instead of being guessed.
