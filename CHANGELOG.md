# Changelog

All notable changes to OpenMizan are documented in this file.
This project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- `T08`: Auditable PR-reviewed evidence corrections (`docs/CORRECTIONS_PROCESS.md`, `data/corrections/schema.json`, `openmizan.adapters.corrections`), self-approval/expiry/supersession validation, historical as-of byte-identical replay tests, and cascading issuer-to-fund `DependencyGraph`.
- `T07`: Explicit 17-family instrument coverage matrix (`docs/INSTRUMENT_COVERAGE_MATRIX.md`) and structural-first evaluator registry (`openmizan.instruments.registry`) covering common equity, preferred shares, conventional bonds, ADRs, REITs, ETFs, mutual funds, closed-end funds, leveraged/inverse ETFs, ETNs, options, futures, composite units, and explicitly `UNSUPPORTED` families (warrants, rights, sukuk, other).
- `T06`: US universe reconciliation across `XNAS`/`XNYS`/`XASE`/`ARCX`/`BATS`/`IEXG`/`OTCM` (OTC distinction, missing-filing non-omission, ticker reuse, multi-class CIK separation, Nasdaq Trader marked `INTERNAL_RECONCILIATION_ONLY`) and public-domain Fed H.10 + ECB `eurofxref` FX adapters (mandatory `"Source: ECB statistics"` attribution).
- `T05`: Contrasting real public-domain SEC EDGAR snapshot for JPMorgan Chase (`CIK0000019617`, deterministic `FAIL` on Clause `3/4/4` at `15.36%`), real Vanguard Form `NPORT-P` XML snapshot (`0000036405-26-000663`, truncated to first 20 holdings with residual preserved), safe `defusedxml` N-PORT parser, structural-first fund evaluator with nested cycle detection, partially disclosed & complex leveraged fund tests, and refreshed demo bundle.
- `T04`: Static demo bundle generator (`scripts/generate_demo_bundle.py`), bilingual React 19 + TypeScript + Vite web app (`apps/web/`, EN LTR & AR RTL with `<bdi>` isolation, minimal search home, expandable report cards, local dated manual price preview, donation link hidden when unset), AWS CDK v2 serverless skeleton (`infra/cdk/`, private S3 + CloudFront OAC, `RETAIN` evidence bucket, DynamoDB on-demand + PITR, HTTP API + Python 3.12 Lambda, zero NAT gateways), and activated `web-ci` / `infra-ci` GitHub Actions jobs.
- `T03`: 7-protocol adapter contracts, polite rate-limited `SafeHttpClient` with SHA-256 snapshot cache & byte cap, deterministic US-GAAP & activity mappings, period/duration normalizer, lower-bound partial-numerator guard, real public-domain SEC EDGAR snapshot for AAPL (`CIK0000320193`), CLI (`fetch-sec`, `evaluate`, `build-demo`), and offline integration tests.
- `T02`: Domain models, AAOIFI SS 21 clause-to-code-to-test matrix, declarative ruleset (`data/rules/aaoifi_ss21_v1.json`), exact unrounded `Decimal` evaluator, boundary tests, and reproducibility script.
- `T01`: Monorepo bootstrap, persistent dependency-ordered backlog mirrored to GitHub Issues (`#1`–`#14`), architecture guide, ADRs `0001`–`0005`, source rights matrix, license recommendation (`Apache-2.0` pending owner approval), deterministic No-AI/backlog/secret checks, baseline `openmizan-engine` Python 3.12 package, PR template, pinned GitHub Actions CI, and scheduled live-source check workflow.
