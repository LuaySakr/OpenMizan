.PHONY: check lint typecheck test policy demo dev web-check cdk-check

PYTHON ?= .venv/bin/python
RUFF ?= .venv/bin/ruff
MYPY ?= .venv/bin/mypy
PYTEST ?= .venv/bin/pytest

policy:
	$(PYTHON) scripts/check_no_ai.py
	$(PYTHON) scripts/check_backlog_sync.py
	$(PYTHON) scripts/check_secrets.py

lint:
	$(RUFF) format --check packages/engine scripts
	$(RUFF) check packages/engine scripts

typecheck:
	$(MYPY) --strict packages/engine/src

test:
	$(PYTEST) packages/engine/tests

demo:
	$(PYTHON) scripts/generate_demo_bundle.py

dev:
	$(PYTHON) scripts/dev_fullstack.py

web-check:
	pnpm --dir apps/web run lint
	pnpm --dir apps/web run typecheck
	pnpm --dir apps/web run test
	pnpm --dir apps/web run build

cdk-check:
	pnpm --dir infra/cdk run typecheck
	pnpm --dir infra/cdk run test
	pnpm --dir infra/cdk run synth

check: policy lint typecheck test
