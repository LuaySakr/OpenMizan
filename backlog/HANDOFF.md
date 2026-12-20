# OpenMizan Handoff

- **Release**: `v0.2.0` — all planned backlog tasks `T01`–`T18` completed (`#15`–`#28`, `#29` Docker runners, `#34`–`#37`; Issues `#1`–`#14`, `#30`–`#33`).
- **Run Any US Stock Locally**: Stop any old server on port `8765`, then run `make dev` — launches the live `/v1/*` API (full SEC EDGAR universe search & on-demand evaluation) + Vite EN LTR / AR RTL UI together.
- **Verified Evidence Separation**:
  - **Real public-domain SEC EDGAR snapshots (offline)**: AAPL (`CIK0000320193`, `10-K` filed `2026-11-03`), JPM (`CIK0000019617`, deterministic `FAIL` on Clause `3/4/4` at `15.36%`), Vanguard Form `NPORT-P` (`0000036405-26-000663`, truncated verbatim to first 20 holdings with residual preserved).
  - **On-demand live SEC EDGAR fetch (`OPENMIZAN_LIVE_SEC=1`)**: Verified against `MSFT` and `NVDA` (with optional dated manual price); clearly badged `LIVE_SEC_EDGAR_FETCH`.
  - **Offline demonstration / hand-calculated fixtures**: UK LSE / IFRS / GBP adapter proof (`DEMONSTRATION_FIXTURE_ONLY`), synthetic correction example, hand-calculated DCF/comps fixtures.
- **Pending Owner Decisions / External Gaps**:
  1. **AWS Deployment**: Packaged Python 3.12 Lambda assets (`scripts/build_lambda_bundle.py`), all 9 `/v1/*` API Gateway routes with CORS, and pinned OIDC deploy workflow are synthesized & tested locally; **not deployed** because no AWS credentials or `AWS_DEPLOY_ROLE_ARN` secret exist.
  2. **Repository License**: Recommendation (`Apache-2.0`) in [`docs/LICENSE_RECOMMENDATION.md`](../docs/LICENSE_RECOMMENDATION.md); awaiting explicit owner approval before adding `LICENSE`.
  3. **Live EOD Market Data**: No free publicly redistributable US EOD price feed verified; local dated manual price input (`ManualPriceAdapter`) is used by default.
