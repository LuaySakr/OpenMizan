# ADR 0001: Monorepo and Technology Stack

- **Status**: Accepted
- **Date**: 2026-12-19

## Context

OpenMizan is a greenfield public, open-source, bilingual (English LTR / Arabic RTL) instrument research service requiring exact decimal financial arithmetic, portable offline testing, static web delivery, and low-cost serverless hosting.

## Decision

1. Single monorepo containing:
   - `packages/engine`: Python 3.12 with `pydantic` v2, `defusedxml`, `httpx`, and strict `Decimal` arithmetic (`from __future__ import annotations`, `mypy --strict`, `ruff`).
   - `apps/web`: React 19 + TypeScript (strict) + Vite static web app with `pnpm`.
   - `infra/cdk`: AWS CDK v2 (TypeScript) serverless IaC synthesizing CloudFormation without requiring AWS credentials locally.
   - `data/`: Versioned declarative rules, mappings, corrections schema, and cached public-domain snapshots/fixtures.
2. GitHub Actions CI with pinned external action SHAs, path-scoped jobs, and an aggregate gate.

## Consequences

- Business logic runs identically offline, in CI, on local machines, and inside AWS Lambda Python 3.12.
- Static web hosting keeps idle cost minimal and works locally without AWS.
- Strict separation between Python domain computation and TypeScript presentation avoids duplicating complex accounting normalization.
