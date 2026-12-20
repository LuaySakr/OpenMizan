# OpenMizan Handoff

- **Release**: `v0.2.2` — all planned backlog tasks `T01`–`T22` completed (`#15`–`#28`, `#29` Docker runners, `#34`–`#37`, `#40`–`#41`, `#43`, `#45`; Issues `#1`–`#14`, `#30`–`#33`, `#38`–`#39`, `#42`, `#44`).
- **Run Any US Stock Locally**: Stop any old server on port `8765`, then run `make dev` — launches the live `/v1/*` API (full SEC EDGAR universe search & on-demand evaluation) + Vite EN LTR / AR RTL UI together.
- **Verified Evidence Separation**:
  - **Real public-domain SEC EDGAR snapshots (offline)**: AAPL (`CIK0000320193`, `10-K` filed `2026-11-03`, passes both `3/4/2` `2.49%` & `3/4/3` `4.19%` upper bound at `$225`), JPM (`CIK0000019617`, deterministic `FAIL` on Clause `3/4/4` at `15.36%`), Vanguard Form `NPORT-P` (`0000036405-26-000663`, truncated verbatim to first 20 holdings with residual preserved).
  - **On-demand live SEC EDGAR fetch (`OPENMIZAN_LIVE_SEC=1`)**: Verified against `MSFT`, `NVDA` (freshest FY2026 `Revenues = $215.9B`, no longer `STALE`), `JNJ`, and `COST` (with optional dated manual price); clearly badged `LIVE_SEC_EDGAR_FETCH`.
  - **Audited PR corrections path**: `data/corrections/` wired into `evaluate_sec_snapshot`, `LiveSecLookupService`, and demo bundle generator (`OPENMIZAN_CORRECTIONS_DIR`). Peer-reviewed corrections unlock `VerdictStatus.PASS` + Clause `3/4/6` purification; zero unreviewed real-issuer overrides are committed.
  - **Offline demonstration / hand-calculated fixtures**: Fictional `DEMO-PASS` equity (`DEMONSTRATION_FIXTURE_ONLY`, `6/6` `PASS` via 4 peer-reviewed fixture corrections, purification `0.125000 USD`), UK LSE / IFRS / GBP adapter proof (`DEMONSTRATION_FIXTURE_ONLY`), synthetic correction example, hand-calculated DCF/comps fixtures.
- **Pending Owner Decisions / External Gaps**:
  1. **AWS Deployment**: Packaged Python 3.12 Lambda assets (`scripts/build_lambda_bundle.py`), all 9 `/v1/*` API Gateway routes with CORS, and pinned OIDC deploy workflow are synthesized & tested locally; **not deployed** because no AWS credentials or `AWS_DEPLOY_ROLE_ARN` secret exist.
  2. **Repository License**: Recommendation (`Apache-2.0`) in [`docs/LICENSE_RECOMMENDATION.md`](../docs/LICENSE_RECOMMENDATION.md); awaiting explicit owner approval before adding `LICENSE`.
  3. **Live EOD Market Data**: No free publicly redistributable US EOD price feed verified; local dated manual price input (`ManualPriceAdapter`) is used by default.
