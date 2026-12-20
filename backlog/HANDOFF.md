# OpenMizan Handoff

- **Release**: `v0.2.4` — all planned backlog tasks `T01`–`T26` completed (`#15`–`#28`, `#29` Docker runners, `#34`–`#37`, `#40`–`#41`, `#43`, `#45`, `#48`–`#49`, `#51`, `T26` PR; Issues `#1`–`#14`, `#30`–`#33`, `#38`–`#39`, `#42`, `#44`, `#46`–`#47`, `#50`, `#52`).
- **Run Any US Stock Locally**: Restart `make dev` after pulling updates so the Python API picks up the latest version (check `GET /health` -> `app_version`).
- **Verified Evidence Separation**:
  - **Real public-domain SEC EDGAR snapshots (offline)**:
    - `NVDA` (`CIK0001045810`): **Strict `aaoifi-ss21` `PASS` (`6/6`)** with a dated price (e.g. `$135`, `2026-12-18`) using 4 `LuaySakr`-reviewed `EvidenceCorrection` JSON files in `data/corrections/` (`3/4/1a`, `3/4/1b` EX-3.1 Article III, `3/4/4` `$2.3B` gross interest income, `3/19` Q3 `63.85%` non-monetary assets; expires `2027-04-30`).
    - `AAPL` (`CIK0000320193`, `10-K` filed `2026-11-03`, passes `3/4/2` `2.49%` & `3/4/3` `4.19%` upper bound at `$225`), `JPM` (`CIK0000019617`, deterministic `FAIL` on Clause `3/4/4` at `15.36%`), Vanguard Form `NPORT-P` (`0000036405-26-000663`, truncated verbatim to first 20 holdings with residual preserved).
  - **Independent rulesets (`GET /v1/rulesets`)**: `aaoifi-ss21` (default strict 6 checks) and `sec-quant-ss21` (4 quantitative SEC XBRL + SIC checks; charter, footnote non-interest revenue, and `3/19` explicitly out of scope).
  - **On-demand live SEC EDGAR fetch (`OPENMIZAN_LIVE_SEC=1`)**: Verified across `MSFT`, `NVDA`, `JNJ`, `COST` (with optional dated manual price); clearly badged `LIVE_SEC_EDGAR_FETCH`.
  - **Offline demonstration / hand-calculated fixtures**: UK LSE / IFRS / GBP adapter proof (`DEMONSTRATION_FIXTURE_ONLY`), synthetic correction example, hand-calculated DCF/comps fixtures (`DEMO-PASS` removed in `v0.2.3`).
- **Pending Owner Decisions / External Gaps**:
  1. **AWS Deployment**: Packaged Python 3.12 Lambda assets (`scripts/build_lambda_bundle.py`), all 9 `/v1/*` API Gateway routes with CORS, and pinned OIDC deploy workflow are synthesized & tested locally; **not deployed** because no AWS credentials or `AWS_DEPLOY_ROLE_ARN` secret exist.
  2. **Repository License**: Recommendation (`Apache-2.0`) in [`docs/LICENSE_RECOMMENDATION.md`](../docs/LICENSE_RECOMMENDATION.md); awaiting explicit owner approval before adding `LICENSE`.
  3. **Live EOD Market Data**: No free publicly redistributable US EOD price feed verified; local dated manual price input (`ManualPriceAdapter`) is used by default.
