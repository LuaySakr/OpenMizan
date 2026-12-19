# OpenMizan Architecture

## Monorepo Layout

```text
OpenMizan/
  apps/web/                 # Static bilingual React 19 + TypeScript + Vite web app (EN LTR / AR RTL)
  packages/engine/          # Portable typed Python 3.12 domain engine (Decimal math, zero AI)
    src/openmizan/
      models/               # Identity, evidence, rules, reports, instruments, preferences, fundamentals
      rules/                # Safe declarative rule loader & AAOIFI SS 21 evaluator
      adapters/             # Protocol contracts, HTTP safe client, SEC EDGAR, N-PORT, FX, universe, corrections
      instruments/          # Registry & structural-first family evaluators
      preferences/          # Isolated local-only personal exclusion evaluator
      fundamentals/         # Independent fundamental metrics, FCFF DCF & comparable multiples
      pipeline/             # Orchestrator, deterministic report builder, CLI
      api/                  # AWS Lambda HTTP API v2 & SQS worker + local HTTP dev server
  infra/cdk/                # AWS CDK v2 TypeScript serverless infrastructure (OAC, HTTP API, Lambda, DynamoDB, SQS)
  data/
    rules/                  # Versioned declarative rule definitions (JSON)
    mappings/               # Versioned deterministic accounting & activity dictionaries
    corrections/            # PR-reviewed human-verified evidence correction schema & examples
    fixtures/               # Public-domain cached SEC snapshots & clearly labeled offline fixtures
    published/              # Generated deterministic static demo bundle artifacts
  backlog/                  # Persistent dependency-ordered backlog & compact handoff state
  docs/                     # Architecture, ADRs, source rights, methodology, runbooks, costs
  scripts/                  # No-AI guard, backlog sync, secret scan, reproducibility, demo bundle generator
```

## Version Taxonomy

Every report stamps five independent version axes:

| Axis | Initial Value | Changes When |
| --- | --- | --- |
| `app_version` | `0.1.0-dev` | Application / UI / CLI release (SemVer) |
| `schema_version` | `1.0.0` | Canonical JSON report or API contract schema changes |
| `rule_version` | `aaoifi-ss21-2026.1` | Declarative methodology thresholds or clauses change |
| `data_version` | `2026.12` | Published snapshot bundle or mapping dictionary changes |
| `parser_version` | `1.0.0` | Deterministic filing/XBRL/XML normalization logic changes |

## Separation of Concerns

1. **Base Methodology Screening**: Reproducible, deterministic, read-only verdict produced strictly from dated source evidence and versioned declarative rules. Changing language, donation configuration, personal preferences, or valuation assumptions **cannot** alter the base verdict.
2. **Personal Preferences**: Evaluated separately over shared immutable facts (locally in the browser by default). Never rewrites base religious compliance statuses.
3. **Independent Financial Health & Valuation**: Separate economic analysis with no effect on screening or personal fit.
4. **US-Specific Isolation**: All SEC/US-GAAP/US-venue logic resides under `openmizan.adapters`; core rules and valuation depend only on normalized domain models and adapter protocols.
