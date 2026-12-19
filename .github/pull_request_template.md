## Summary

- Task ID: `TXX`
- Issue: Closes #
- Conventional Commit type: `feat|fix|chore|docs|test(scope): summary`

## Verification Evidence

Paste exact commands run and concise results:

```text
# e.g. pytest / ruff / mypy / web build / cdk synth
```

## Impact

- Screening/verdict semantics changed: No / Yes (explain)
- Schema / Rule / Data / Parser versions bumped: None / specify
- Data rights verified: Yes (per `docs/SOURCE_RIGHTS_MATRIX.md`)

## Deployment & Rollback Notes

- Deployment impact:
- Rollback strategy: Revert squash commit on `main` (immutable previous artifact remains intact).

## Checklist

- [ ] No AI/ML dependencies, model credentials, or model-derived evidence added (`scripts/check_no_ai.py`)
- [ ] No secrets committed (`scripts/check_secrets.py`)
- [ ] All checks pass on latest head commit
- [ ] Untracked local notes (`OpenMizan-Antigravity.md`) NOT included
