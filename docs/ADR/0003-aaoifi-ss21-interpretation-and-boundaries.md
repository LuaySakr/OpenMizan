# ADR 0003: AAOIFI Shariah Standard 21 Interpretation & Boundaries

- **Status**: Accepted
- **Date**: 2026-12-19

## Context

AAOIFI Shariah Standard No. 21 (*Financial Paper: Shares and Bonds*) provides the initial methodology for OpenMizan. The standard specifies qualitative, structural, financial-ratio, tradability, and purification conditions, while some operational details (e.g., market-cap timing, cash split verification) require explicit implementation choices.

## Decision

1. Distinguish **source requirements** from **implementation choices** in both `docs/AAOIFI_SS21_MATRIX.md` and `data/rules/aaoifi_ss21_v1.json`.
2. Enforce exact unrounded `Decimal` comparisons before formatting:
   - Clause `3/4/2`: Interest-bearing borrowing / market cap `<= 0.30` (separate cap from deposits).
   - Clause `3/4/3`: Interest-bearing deposits & securities / market cap `<= 0.30` (separate cap; total cash is NOT assumed wholly interest-bearing).
   - Clause `3/4/4`: Prohibited income / total income `<= 0.05` (missing prohibited income is NOT assumed `0`).
3. Do NOT substitute rolling 24-month or 36-month average market-cap formulas from other index providers. Use a documented dated price × filing share count policy and label price-dependent gaps when no licensed or manual dated price is supplied.
4. Model non-ratio mandatory obligations explicitly (Clause `3/4/1` corporate charter/memorandum condition, Clause `3/19` asset composition/tradability, Clause `2/6` preferred shares, Section `4` bonds, Clause `3/4/6` purification). Partial or unverified mandatory checks prevent an overall `PASS`.
5. Never display a percentage of religious compliance/permissibility. Report Evidence Coverage separately from Verdict.
6. Never claim fatwa, certification, or endorsement.

## Consequences

- Fewer false positives and complete transparency over unresolved gaps.
- Independent methodologies can be added as versioned rulesets without blending them.
