.PHONY: check lint typecheck test policy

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

check: policy lint typecheck test
