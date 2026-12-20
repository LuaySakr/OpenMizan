# OpenMizan

OpenMizan is a public, open-source, bilingual (English LTR / Arabic RTL) service for researching exchange-traded instruments using reproducible, dated primary evidence — with **zero AI/ML/LLM** anywhere in the evaluation pipeline.

No visitor account, subscription, paid API key, or donation is required. OpenMizan provides no fatwa, Shariah certification, or investment advice.

## Status (`v0.2.0`)

All backlog tasks (`T01`–`T18`) are tracked end to end in [`backlog/BACKLOG.md`](backlog/BACKLOG.md) and [`backlog/HANDOFF.md`](backlog/HANDOFF.md).

## Quick Start — Search & Check Any US Stock Live

Stop any older server on port `8765`, then run one command:

```bash
make dev
```

This launches both the local HTTP API (`http://127.0.0.1:8765`, full SEC EDGAR `company_tickers_exchange.json` universe search & on-demand evaluation for any US ticker/CIK such as `MSFT`, `NVDA`, `TSLA`, `KO`) and the bilingual Vite web UI (EN LTR / AR RTL) with URL deep-linking, manual dated price recalculation, and an interactive 5×5 FCFF DCF sensitivity matrix.

- **Verified public-domain snapshots (committed offline)**:
  - **AAPL** (`CIK0000320193`, `10-K` filed `2026-11-03`) — `PENDING_REVIEW` (bank-cash split unresolved; debt ratio requires dated price).
  - **JPM** (`CIK0000019617`) — deterministic `FAIL` on AAOIFI SS 21 Clause `3/4/4` (`15.36% > 5%`).
  - **Vanguard Index Funds** (`CIK0000036405`, `S000002848`, Form `NPORT-P` `0000036405-26-000663`) — truncated verbatim to header + first 20 holdings; securities lending triggers structural `FAIL` and unreported residual remains visible.
- **Demonstration / hand-calculated fixtures (clearly labeled, not live coverage)**:
  - UK LSE / IFRS / GBP non-US 7-protocol adapter proof (`DEMONSTRATION_FIXTURE_ONLY`).
  - Synthetic evidence correction example and hand-calculated FCFF DCF / comparable-multiples fixtures.
- **Pending external items**:
  - **AWS deployment**: CDK v2 stack synthesizes and passes unit tests; not yet deployed because AWS credentials and `AWS_DEPLOY_ROLE_ARN` secret are unset.
  - **Redistributable EOD prices**: No free publicly redistributable US EOD price feed verified; dated local manual price preview is provided.
  - **License**: `Apache-2.0` recommended in [`docs/LICENSE_RECOMMENDATION.md`](docs/LICENSE_RECOMMENDATION.md); awaiting owner approval.

## Key Documentation

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — Monorepo layout, version axes, strict separation of screening / preferences / valuation
- [`docs/AAOIFI_SS21_MATRIX.md`](docs/AAOIFI_SS21_MATRIX.md) — Clause-to-code-to-test matrix for AAOIFI SS 21
- [`docs/INSTRUMENT_COVERAGE_MATRIX.md`](docs/INSTRUMENT_COVERAGE_MATRIX.md) — All 17 instrument families (13 implemented, 4 explicitly `UNSUPPORTED`)
- [`docs/SOURCE_RIGHTS_MATRIX.md`](docs/SOURCE_RIGHTS_MATRIX.md) — Provider rights, attribution, and redistribution rules
- [`docs/CORRECTIONS_PROCESS.md`](docs/CORRECTIONS_PROCESS.md) — PR-reviewed evidence correction governance & replay
- [`docs/COST_ESTIMATE.md`](docs/COST_ESTIMATE.md) — Monthly AWS cost estimate tiers (`us-east-1`, zero NAT gateways)
- [`docs/OPERATIONS_RUNBOOK.md`](docs/OPERATIONS_RUNBOOK.md) — Dry-run synth, DLQ replay, restore, rollback, and safe teardown
- [`docs/LICENSE_RECOMMENDATION.md`](docs/LICENSE_RECOMMENDATION.md) — License recommendation awaiting owner decision
- [`docs/ADR/`](docs/ADR/) — Architecture decision records

## Local Setup & Verification

### 1. Python 3.12 Domain Engine & Policy Checks

```bash
python3.12 -m venv .venv
.venv/bin/pip install -e "packages/engine[dev]"
make check
.venv/bin/python scripts/check_reproducibility.py
```

Run the local HTTP API without AWS:

```bash
.venv/bin/openmizan serve-local --port 8765
```

Endpoints include `/health`, `/v1/search?q=AAPL`, and `/v1/instruments/coverage`.

Refresh the static demo bundle (`data/published/` and `apps/web/public/data/`):

```bash
.venv/bin/python scripts/generate_demo_bundle.py
```

### 2. Bilingual Web App (`apps/web/`, EN LTR / AR RTL)

```bash
pnpm --dir apps/web install --frozen-lockfile
pnpm --dir apps/web run lint
pnpm --dir apps/web run typecheck
pnpm --dir apps/web run test
pnpm --dir apps/web run build
pnpm --dir apps/web exec playwright install chromium
pnpm --dir apps/web run test:e2e
```

### 3. AWS CDK v2 Serverless Infrastructure (`infra/cdk/`)

```bash
pnpm --dir infra/cdk install --frozen-lockfile
pnpm --dir infra/cdk run typecheck
pnpm --dir infra/cdk run test
pnpm --dir infra/cdk run synth
```

### 4. Self-Hosted Docker GitHub Actions Runners (3 Replicas)

Trusted same-repo pushes and PRs route directly to 3 local ephemeral Docker runners (`OpenMizan-local`, zero GitHub-hosted minutes); fork PRs always remain forced onto GitHub-hosted `ubuntu-latest`.

```bash
cp .env.runner.example .env.runner   # set GH_RUNNER_PAT (Administration: Read & Write)
docker compose -f docker-compose.runner.yml up -d --build
docker compose -f docker-compose.runner.yml ps
docker compose -f docker-compose.runner.yml logs -f
docker compose -f docker-compose.runner.yml down
```

To temporarily switch workflows back to GitHub-hosted runners (for example while your machine is offline):

```bash
gh variable set USE_GITHUB_HOSTED_RUNNERS --body true
# Re-enable local Docker runners:
gh variable set USE_GITHUB_HOSTED_RUNNERS --body false
```

## License

License pending explicit owner decision; see [`docs/LICENSE_RECOMMENDATION.md`](docs/LICENSE_RECOMMENDATION.md).
