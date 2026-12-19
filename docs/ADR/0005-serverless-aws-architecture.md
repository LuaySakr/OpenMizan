# ADR 0005: Serverless AWS Architecture

- **Status**: Accepted
- **Date**: 2026-12-19

## Context

OpenMizan is a free public service where hosting cost must stay tightly bounded with zero idle servers, strong security boundaries, immutable evidence retention, and reproducible deployments.

## Decision

- Use AWS CDK v2 (TypeScript) to define:
  - Private S3 bucket for static bilingual web UI & permitted precomputed reports, served via CloudFront with Origin Access Control (OAC) and strict security response headers.
  - Private, versioned, encrypted S3 bucket for immutable source evidence snapshots (`RemovalPolicy.RETAIN`).
  - API Gateway HTTP API v2 with throttling + Python 3.12 Lambda (bounded reserved concurrency) for dynamic reads/calculations.
  - DynamoDB On-Demand (`PAY_PER_REQUEST`) table with PITR for indexed metadata and idempotency keys.
  - EventBridge Scheduler + SQS + DLQ + Python 3.12 worker Lambda for incremental, bounded, idempotent ingestion and dependent-fund recomputation.
  - CloudWatch Logs with finite retention, alarms (DLQ depth, Lambda errors, stale data), AWS Budgets notifications, and least-privilege GitHub OIDC deploy roles per environment (`dev`, `prod`).
  - Zero NAT gateways and zero idle EC2/ECS/RDS instances.
- Local development and CI tests require zero AWS credentials.

## Consequences

- Predictable pay-per-request cost profile.
- Preserves retained evidence even across stack teardown.
- Safe dry-run verification in CI via `cdk synth` and template assertions before owner supplies AWS credentials.
