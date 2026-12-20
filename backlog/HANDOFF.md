# OpenMizan Handoff

- **Release**: `v0.1.0` (`#15`–`#28`) + 3 local ephemeral Docker runners (`#29`) shipped. Active wave: `T15`–`T18` (`#30`–`#33`) targeting `v0.2.0` live on-demand stock lookup & complete full-stack wiring.
- **Active Task**: `T17` (`feat/t17-real-cdk-lambda-bundling-and-routes`, closes `#32`). `T15` (`#34`) & `T16` (`#35`) merged.
- **Verified Evidence Separation**:
  - **Real public-domain SEC EDGAR snapshots**: AAPL (`CIK0000320193`, `10-K` filed `2026-11-03`), JPM (`CIK0000019617`, deterministic `FAIL` on Clause `3/4/4` at `15.36%`), Vanguard Form `NPORT-P` (`0000036405-26-000663`, truncated verbatim to first 20 holdings with residual preserved).
  - **Offline demonstration / hand-calculated fixtures**: UK LSE / IFRS / GBP adapter proof (`DEMONSTRATION_FIXTURE_ONLY`), synthetic correction example, hand-calculated DCF/comps fixtures.
- **Pending Owner Decisions / External Gaps**:
  1. **AWS Deployment**: Synthesized & tested locally (`infra/cdk/`), zero NAT gateways, `~$0.81`–`$22.45/mo` estimated in `docs/COST_ESTIMATE.md`, **not deployed** because no AWS credentials or `AWS_DEPLOY_ROLE_ARN` GitHub secret exist.
  2. **Repository License**: Recommendation (`Apache-2.0`) in [`docs/LICENSE_RECOMMENDATION.md`](../docs/LICENSE_RECOMMENDATION.md); awaiting explicit owner approval before adding `LICENSE`.
  3. **Live EOD Market Data**: No free publicly redistributable US EOD price feed verified; local dated manual price input (`ManualPriceAdapter`) is used by default.
