# AAOIFI Shariah Standard No. 21 — Clause-to-Code-to-Test Matrix

- **Primary Reference**: [AAOIFI Shariah Standard No. 21 — Financial Papers (Shares and Bonds)](https://estandards.aaoifi.com/aaoifi-standards/ss-21-financial-paper-shares-and-bonds)
- **Ruleset Version**: `aaoifi-ss21-2026.1` (`data/rules/aaoifi_ss21_v1.json`)
- **Publication Rights Notice**: This matrix contains original engineering summaries, clause references, and formulas only. Copyrighted verbatim text from AAOIFI publications is intentionally **not** reproduced.
- **Disclaimer**: OpenMizan provides **no fatwa, Shariah certification, or institutional endorsement**. It surfaces reproducible checks derived from dated primary evidence and highlights every unverified mandatory condition.

## Source Requirements vs. Implementation Choices

| Aspect | Source Requirement (SS 21) | OpenMizan Implementation Choice |
| --- | --- | --- |
| Debt ratio denominator | Market capitalization (Clause `3/4/2`) | Dated price × filing diluted/common share count (NO 24-month or 36-month rolling average substitution). Missing price -> `INSUFFICIENT_DATA`. |
| Deposits ratio denominator | Market capitalization (Clause `3/4/3`) | Same dated market capitalization; total cash is **never** silently equated with interest-bearing deposits. When observable securities are missing or partial, OpenMizan may prove `PASS` **only** via the conservative verified upper bound (`(cash + non-overlapping marketable securities) / market_cap <= 30%`, reason `within_threshold_upper_bound`); if the upper bound exceeds `30%`, the check stays `INSUFFICIENT_DATA` (`unverified_partial_numerator`). |
| Ratio threshold precision | Exact caps: `< / <= 30%`, `<= 5%` | Unrounded exact `Decimal` comparison **before** display rounding. Configured in declarative rule JSON as `RATIO_LTE` (`0.30` and `0.05` — documented as an explicit boundary choice). |
| Reference period | Latest financial statements / budget (Clause `3/4/5`) | Latest filed audited annual or reviewed interim report `<= effective_time`; stale threshold default `450` days (annual) / `180` days (interim). |
| Charter condition | Memorandum/articles of association check (Clause `3/4/1`) | Requires verified human-reviewed charter evidence; SIC code or 10-K text alone **cannot** pass this check (`PENDING_REVIEW`). |
| Missing prohibited income | Must not assume compliance without evidence | Missing prohibited income stays `None` -> `INSUFFICIENT_DATA`, **never** treated as `0`. |
| Empty ruleset / partial checks | Cannot certify pass with incomplete mandatory conditions | Empty ruleset -> `UNSUPPORTED`. Any applicable mandatory check with `implementation_status != IMPLEMENTED` prevents overall `PASS` **unless** verified by a peer-reviewed PR `EvidenceCorrection` (`is_verified=True`, `correction_id`, and `correction_reviewer` distinct from `submitted_by`). |

## Clause Matrix

| Clause | Summary Obligation | Rule ID / Module | Status | Tests |
| --- | --- | --- | --- | --- |
| `2/6` | Preference shares with financial privileges (guaranteed dividends / priority claims) are prohibited | `preferred.py` (scheduled `T07`) / `ss21_2_6_share_class` | `IMPLEMENTED` (structural rule model ready; family evaluator in `T07`) | `test_rule_engine.py`, `test_instrument_evaluators.py` (`T07`) |
| `3/4/1a` | Primary corporate business activity must be permissible | `data/rules/aaoifi_ss21_v1.json` (`ss21_3_4_1a_primary_activity`) | `IMPLEMENTED` (requires verified evidence; SIC alone is cue only) | `test_aaoifi_boundaries.py` |
| `3/4/1b` | Corporate memorandum/articles of association must not state prohibited primary objectives | `ss21_3_4_1b_charter_condition` | `PARTIAL` (manual verified charter fact supported; automated charter text ingestion not claimed) | `test_aaoifi_boundaries.py` |
| `3/4/2` | Interest-bearing borrowing / market capitalization capped at 30% (separate from deposits) | `ss21_3_4_2_interest_bearing_debt` | `IMPLEMENTED` | `test_aaoifi_boundaries.py` (exact +/-1 unit before rounding) |
| `3/4/3` | Interest-bearing deposits & securities / market capitalization capped at 30% (separate from debt) | `ss21_3_4_3_interest_bearing_deposits` | `IMPLEMENTED` | `test_aaoifi_boundaries.py` (exact +/-1 unit before rounding) |
| `3/4/4` | Prohibited income / total income capped at 5% | `ss21_3_4_4_prohibited_income` | `IMPLEMENTED` | `test_aaoifi_boundaries.py` (exact +/-1 unit before rounding) |
| `3/4/5` | Calculations rely on latest financial statements (`filed_date <= effective_time`) | `evaluator.py` look-ahead & staleness guard | `IMPLEMENTED` | `test_rule_engine.py` |
| `3/4/6` (`3/4/6/1`–`3/4/6/4`) | Mandatory purification disclosure per share (`total_prohibited_income / total_shares_outstanding`) for period-end holders | `evaluator.py` (`compute_purification`) | `IMPLEMENTED` | `test_aaoifi_boundaries.py` |
| `3/19` | Share tradability asset composition (tangible assets, benefits, rights vs predominantly cash & debts) | `ss21_3_19_tradability_assets` | `PARTIAL` (computes observable tangible share when facts present; unresolved items prevent overall `PASS`) | `test_aaoifi_boundaries.py` |
| `4` (`4/1`) | Conventional interest-bearing bonds are prohibited | `bond.py` (scheduled `T07`) | `IMPLEMENTED` in `T07` | `test_instrument_evaluators.py` (`T07`) |

## Independent Methodologies Path

Each methodology resides in its own versioned JSON file under `data/rules/` (with distinct `ruleset_id`, `rule_version`, and `source_url`) and produces independent `EvaluationReport` records. Methodologies are **never** blended into a single score.

Currently registered rulesets (`GET /v1/rulesets`):
1. **`aaoifi-ss21`** (`data/rules/aaoifi_ss21_v1.json`, **default**) — Strict AAOIFI Shariah Standard No. 21 (`6` mandatory checks: `3/4/1a`, `3/4/1b`, `3/4/2`, `3/4/3`, `3/4/4`, `3/19`). Missing charter, activity, footnote revenue, or tradability stays `PENDING_REVIEW` / `INSUFFICIENT_DATA` until verified by peer-reviewed `EvidenceCorrection` records in `data/corrections/`.
2. **`sec-quant-ss21`** (`data/rules/sec_quantitative_ss21_v1.json`) — Independent SEC Quantitative-Only Screen (`4` mandatory checks: `3/4/1-SIC`, `3/4/2`, `3/4/3`, `3/4/4-INT`). Evaluates only machine-readable SEC EDGAR XBRL ratios and SIC sector cues; explicitly excludes charter, non-interest footnote revenue, and legal tradability (`3/19`) from scope. Negative net interest expense numerators stay `INSUFFICIENT_DATA` (`negative_numerator_net_figure`).
