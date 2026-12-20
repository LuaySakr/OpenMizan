# OpenMizan Persistent Backlog

Machine-readable source of truth: [`BACKLOG.json`](BACKLOG.json). Issues are mirrored in `LuaySakr/OpenMizan` and closed automatically via `Closes #N` on squash merge.

| ID | Title | Deps | Risk | Recommended Tier | Observed Usage | Status | Issue | PR |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| T01 | Repo Bootstrap, Persistent Backlog, ADRs, Source Rights Matrix, No-AI Guard & Baseline CI | none | low | standard | Antigravity Plan+Execute native routing | done | #1 | #15 |
| T02 | Core Domain Engine, Declarative Rule Schema & AAOIFI SS 21 Clause Matrix | T01 | high | reasoning | Antigravity Plan+Execute native routing | done | #2 | #16 |
| T03 | SEC EDGAR Adapter, Safe Snapshot Cache, Accounting Normalizer & AAPL Vertical Slice | T02 | high | reasoning | Antigravity Plan+Execute native routing | done | #3 | #17 |
| T04 | Bilingual React/TS Web App (EN LTR / AR RTL), Demo Bundle & AWS CDK Skeleton | T03 | medium | standard | Antigravity Plan+Execute native routing | done | #4 | #18 |
| T05 | Contrasting Real US Equity (JPM) & Real ETF Form N-PORT Evaluator | T04 | high | reasoning | Antigravity Plan+Execute native routing | done | #5 | #19 |
| T06 | US Universe Reconciliation (All Venues + OTC) & Public-Domain FX Adapters | T03 | medium | standard | Antigravity Plan+Execute native routing | done | #6 | #20 |
| T07 | Complete Instrument Coverage Matrix & Family Evaluators | T05, T06 | high | reasoning | Antigravity Plan+Execute native routing | done | #7 | #21 |
| T08 | Auditable Evidence Corrections, Historical As-Of Reproducibility & Permanent Reports | T05, T07 | high | reasoning | Antigravity Plan+Execute native routing | done | #8 | #22 |
| T09 | Personal Exclusion Preferences Engine & UI (Strict Isolation from Base Verdict) | T04, T08 | medium | standard | Antigravity Plan+Execute native routing | done | #9 | #23 |
| T10 | Independent Fundamental Analysis & Transparent Valuation Engine (FCFF DCF + Comps) | T03, T07 | high | reasoning | Antigravity Plan+Execute native routing | done | #10 | #24 |
| T11 | Complete Bilingual UI, Market List, Fund Breakdown & Playwright E2E + Axe Suite | T09, T10 | medium | standard | Antigravity Plan+Execute native routing | done | #11 | #25 |
| T12 | Full AWS Serverless CDK Stack, API/Worker Lambdas, Ops Runbook & Cost Estimate | T04, T08, T10 | high | reasoning | Antigravity Plan+Execute native routing | done | #12 | #26 |
| T13 | International Non-US Adapter Proof (UK LSE / IFRS / GBP) & Acceptance Matrix | T11, T12 | medium | standard | Antigravity Plan+Execute native routing | done | #13 | #27 |
| T14 | Clean-Checkout Verification, Demo Bundle Refresh, v0.1.0 Release & Final Report | T13 | low | cheap | Antigravity Plan+Execute native routing | done | #14 | #28 |
| T15 | Live US SEC EDGAR Universe Search, On-Demand Stock Evaluation API & Full CLI/API Tests | T14 | high | reasoning | Antigravity Plan+Execute native routing | done | #30 | #34 |
| T16 | Full-Stack Bilingual Web UI (Live Stock Search/Lookup, URL Routing, DCF Matrix & Expanded E2E) | T15 | medium | standard | Antigravity Plan+Execute native routing | done | #31 | #35 |
| T17 | Real AWS CDK Lambda Packaging, Full /v1/* API Gateway Routes & OIDC Deploy Wiring | T15 | high | reasoning | Antigravity Plan+Execute native routing | done | #32 | #36 |
| T18 | Live Multi-Stock Verification (MSFT/NVDA), Live-Source Workflow Check & v0.2.0 Release | T16, T17 | low | standard | Antigravity Plan+Execute native routing | done | #33 | #37 |
| T19 | Fix XBRL Freshest-Period Selection, Clause 3/4/3 Upper-Bound Proof, 3/19 Context, SIC Cues & Audited Corrections Wiring | T18 | high | reasoning | Antigravity Plan+Execute native routing | done | #38 | #40 |
| T20 | Bilingual Check Breakdown UI, AAPL/MSFT/NVDA/JNJ/COST/JPM Live Re-Validation & v0.2.1 Release | T19 | low | standard | Antigravity Plan+Execute native routing | done | #39 | #41 |
| T21 | Add DebtSecuritiesCurrent/Noncurrent Mapping (NVDA 3/4/3) & Restrict SIC Cue Provenance to Periodic Filings | T20 | low | standard | Antigravity Plan+Execute native routing | done | #42 | #43 |
| T22 | Add Clearly Badged 6/6 Passing Demonstration Equity Fixture (DEMO-PASS), PASS Market Filter & Audited Correction Display | T21 | low | standard | Antigravity Plan+Execute native routing | done | #44 | #45 |
| T23 | Remove DEMO-PASS, Commit Real NVDA Snapshot + 4 LuaySakr-Reviewed Corrections & Independent SEC Quantitative-Only Ruleset | T22 | high | reasoning | Antigravity Plan+Execute native routing | done | #46 | #48 |
| T24 | Bilingual Methodology/Ruleset Selector UI, Clean Metric Formatting, E2E + Axe & v0.2.3 Release | T23 | low | standard | Antigravity Plan+Execute native routing | done | #47 | #49 |
| T25 | Surface Stock-Specific Evidence Details & Matching Primary References Across All Checks | T24 | medium | reasoning | Antigravity Plan+Execute native routing | done | #50 | #51 |
| T26 | Bilingual Stock Data & Matching Primary Reference UI, E2E + Axe & v0.2.4 Release | T25 | low | standard | Antigravity Plan+Execute native routing | done | #52 | pending |

## Model Routing Note

Antigravity uses Plan+Execute native routing; per-task model switching outside that workflow is not manually exposed in CLI calls. Recommended tiers are tracked separately from observed usage and no token counts or savings are invented.
