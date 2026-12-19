# OpenMizan

OpenMizan is a public, open-source, bilingual (English LTR / Arabic RTL) service for researching exchange-traded instruments using reproducible, dated primary evidence — with **zero AI/ML/LLM** anywhere in the evaluation pipeline.

No visitor account, subscription, paid API key, or donation is required. OpenMizan provides no fatwa, Shariah certification, or investment advice.

## Status

Bootstrapping — tracked end to end in [`backlog/BACKLOG.md`](backlog/BACKLOG.md) and [`backlog/HANDOFF.md`](backlog/HANDOFF.md).

## Key Documentation

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — Monorepo layout, version axes, separation of concerns
- [`docs/SOURCE_RIGHTS_MATRIX.md`](docs/SOURCE_RIGHTS_MATRIX.md) — Provider rights, attribution, and redistribution rules
- [`docs/LICENSE_RECOMMENDATION.md`](docs/LICENSE_RECOMMENDATION.md) — License recommendation awaiting owner decision
- [`docs/ADR/`](docs/ADR/) — Architecture decision records

## Local Verification (Baseline)

```bash
python3.12 -m venv .venv
.venv/bin/pip install -e "packages/engine[dev]"
make check
```
