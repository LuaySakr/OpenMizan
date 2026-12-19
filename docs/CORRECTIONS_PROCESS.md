# Auditable Evidence Corrections Process

OpenMizan **never** applies silent manual overrides to screening facts or verdicts. Every human-supplied evidence correction enters the repository through:

1. A versioned JSON file under `data/corrections/` conforming to [`data/corrections/schema.json`](../data/corrections/schema.json).
2. Verifiable primary provenance (`provenance_url`, `provenance_locator`, `effective_from`, optional `expires_at`, optional `supersedes_correction_id`).
3. Bilingual rationale (`rationale_en` and `rationale_ar`).
4. Independent PR review (`submitted_by != reviewed_by` enforced programmatically in `openmizan.adapters.corrections`).
5. Green CI checks and squash merge to `main`.

## Audit & Reproducibility Guarantees

- Self-approved corrections (`submitted_by == reviewed_by`), expired corrections, or records missing provenance are rejected deterministically.
- Supersession chains resolve deterministically as of `effective_time`.
- Every applied correction attaches `correction_id`, `correction_reviewer`, and `correction_pr_url` directly into the report's `CheckEvidenceLink`.
- Evaluating at an earlier historical time `T1` before a correction or amendment dated `T2` reproduces the exact byte-identical historical report.
